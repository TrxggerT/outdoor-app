"""Outdoor API: Flask replacement for the PHP pages."""
from dotenv import load_dotenv

load_dotenv()  # must run before storage/auth read their env vars

import re
from datetime import datetime

from flask import Flask, g, jsonify, request
from mysql.connector import errors as mysql_errors

import db
import storage
from auth import create_token, hash_password, login_required, verify_password

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB uploads

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# One query shared by the feed, explore and profile pages.
# Parameters: (me, me, ...where params, limit)
POST_SELECT = """
SELECT p.id, p.content, p.image, p.location, p.created_at,
       u.id AS author_id, u.username, u.profile_image,
       (SELECT COUNT(*) FROM likes WHERE post_id = p.id) AS like_count,
       (SELECT COUNT(*) FROM likes WHERE post_id = p.id AND user_id = %s) AS user_liked,
       (SELECT COUNT(*) FROM follows WHERE follower_id = %s AND following_id = u.id) AS user_follows
FROM posts p
JOIN users u ON p.user_id = u.id
"""


# ---------------------------------------------------------------- helpers

def _error(message, status):
    return jsonify({"error": message}), status


def _iso(value):
    return value.isoformat() if isinstance(value, datetime) else value


def _comments_for(post_ids):
    """Only fetch comments for the posts being returned."""
    if not post_ids:
        return {}
    marks = ",".join(["%s"] * len(post_ids))
    rows = db.fetch_all(
        "SELECT c.id, c.post_id, c.content, c.created_at, u.username "
        "FROM comments c JOIN users u ON c.user_id = u.id "
        f"WHERE c.post_id IN ({marks}) ORDER BY c.created_at ASC, c.id ASC",
        tuple(post_ids),
    )
    grouped = {}
    for r in rows:
        grouped.setdefault(r["post_id"], []).append(
            {
                "id": r["id"],
                "username": r["username"],
                "content": r["content"],
                "created_at": _iso(r["created_at"]),
            }
        )
    return grouped


def _post_json(row, comments=None):
    out = {
        "id": row["id"],
        "content": row["content"],
        "image": storage.public_url(row["image"]),
        "location": row["location"],
        "created_at": _iso(row["created_at"]),
        "author": {
            "id": row["author_id"],
            "username": row["username"],
            "profile_image": storage.public_url(row["profile_image"]),
        },
        "like_count": row["like_count"],
        "user_liked": bool(row["user_liked"]),
        "user_follows": bool(row["user_follows"]),
    }
    if comments is not None:
        out["comments"] = comments.get(row["id"], [])
    return out


def _load_posts(me, where="", params=(), limit=20, with_comments=True):
    sql = POST_SELECT + where + " ORDER BY p.created_at DESC, p.id DESC LIMIT %s"
    rows = db.fetch_all(sql, (me, me) + tuple(params) + (limit,))
    comments = _comments_for([r["id"] for r in rows]) if with_comments else None
    return [_post_json(r, comments) for r in rows]


def _profile_json(user_id, viewer_id, include_email=False):
    user = db.fetch_one(
        "SELECT id, username, email, profile_image, created_at FROM users WHERE id = %s",
        (user_id,),
    )
    if not user:
        return None
    counts = db.fetch_one(
        "SELECT (SELECT COUNT(*) FROM follows WHERE following_id = %s) AS followers, "
        "(SELECT COUNT(*) FROM follows WHERE follower_id = %s) AS following, "
        "(SELECT COUNT(*) FROM posts WHERE user_id = %s) AS posts",
        (user_id, user_id, user_id),
    )
    is_following = (
        db.fetch_one(
            "SELECT 1 AS x FROM follows WHERE follower_id = %s AND following_id = %s",
            (viewer_id, user_id),
        )
        is not None
    )
    out = {
        "id": user["id"],
        "username": user["username"],
        "profile_image": storage.public_url(user["profile_image"]),
        "created_at": _iso(user["created_at"]),
        "followers_count": counts["followers"],
        "following_count": counts["following"],
        "post_count": counts["posts"],
        "is_following": is_following,
        "posts": _load_posts(
            viewer_id, " WHERE p.user_id = %s", (user_id,), limit=100, with_comments=False
        ),
    }
    if include_email:
        out["email"] = user["email"]
    return out


# ------------------------------------------------------------------- auth

@app.get("/")
def health():
    return jsonify({"status": "ok"})


@app.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = (data.get("password") or "").strip()

    errors = []
    if not username:
        errors.append("Username is required.")
    elif len(username) > 50:
        errors.append("Username must be 50 characters or fewer.")
    if not EMAIL_RE.match(email) or len(email) > 100:
        errors.append("Valid email is required.")
    if not password:
        errors.append("Password is required.")
    elif len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if errors:
        return jsonify({"error": errors[0], "errors": errors}), 400

    try:
        user_id, _ = db.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            (username, email, hash_password(password)),
        )
    except mysql_errors.IntegrityError:
        return _error("Username or email already exists.", 409)
    return jsonify({"id": user_id, "username": username}), 201


@app.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()
    if not username or not password:
        return _error("Please enter both username and password.", 400)

    user = db.fetch_one(
        "SELECT id, username, password, profile_image FROM users WHERE username = %s",
        (username,),
    )
    # One generic message so attackers can't tell which usernames exist
    if not user or not verify_password(password, user["password"]):
        return _error("Invalid username or password.", 401)

    return jsonify(
        {
            "token": create_token(user["id"], user["username"]),
            "user": {
                "id": user["id"],
                "username": user["username"],
                "profile_image": storage.public_url(user["profile_image"]),
            },
        }
    )


# ------------------------------------------------------------------ feeds

@app.get("/feed")
@login_required
def feed():
    me = g.user_id
    following = db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM follows WHERE follower_id = %s", (me,)
    )["cnt"]
    if following == 0:
        return jsonify({"mode": "explore", "posts": _load_posts(me, limit=20)})
    where = (
        " WHERE p.user_id = %s OR p.user_id IN "
        "(SELECT following_id FROM follows WHERE follower_id = %s)"
    )
    return jsonify(
        {"mode": "following", "posts": _load_posts(me, where, (me, me), limit=20)}
    )


@app.get("/explore")
@login_required
def explore():
    return jsonify({"posts": _load_posts(g.user_id, limit=50)})


# ------------------------------------------------------------------ posts

@app.post("/posts")
@login_required
def create_post():
    content = (request.form.get("content") or "").strip()
    location = (request.form.get("location") or "").strip() or None
    if not content:
        return _error("Post content is required.", 400)
    if location and len(location) > 100:
        return _error("Location must be 100 characters or fewer.", 400)

    image_url = None
    file = request.files.get("image")
    if file and file.filename:
        try:
            image_url = storage.upload_image(file, "posts")
        except ValueError as e:
            return _error(str(e), 400)
        except Exception:
            return _error("Image upload failed. Please try again.", 502)

    post_id, _ = db.execute(
        "INSERT INTO posts (user_id, content, image, location) VALUES (%s, %s, %s, %s)",
        (g.user_id, content, image_url, location),
    )
    return jsonify({"id": post_id, "image": image_url}), 201


@app.delete("/posts/<int:post_id>")
@login_required
def delete_post(post_id):
    row = db.fetch_one(
        "SELECT image FROM posts WHERE id = %s AND user_id = %s", (post_id, g.user_id)
    )
    if not row:
        return _error("Post not found.", 404)
    db.execute("DELETE FROM posts WHERE id = %s AND user_id = %s", (post_id, g.user_id))
    storage.delete_image(row["image"])
    return jsonify({"deleted": True})


@app.post("/posts/<int:post_id>/like")
@login_required
def toggle_like(post_id):
    post = db.fetch_one("SELECT user_id FROM posts WHERE id = %s", (post_id,))
    if not post:
        return _error("Post not found.", 404)
    if post["user_id"] == g.user_id:
        return _error("You can't like your own post.", 400)

    existing = db.fetch_one(
        "SELECT id FROM likes WHERE user_id = %s AND post_id = %s", (g.user_id, post_id)
    )
    if existing:
        db.execute(
            "DELETE FROM likes WHERE user_id = %s AND post_id = %s", (g.user_id, post_id)
        )
        liked = False
    else:
        try:
            db.execute(
                "INSERT INTO likes (user_id, post_id) VALUES (%s, %s)", (g.user_id, post_id)
            )
        except mysql_errors.IntegrityError:
            pass  # double-tap race: the like already exists
        liked = True
    count = db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM likes WHERE post_id = %s", (post_id,)
    )["cnt"]
    return jsonify({"liked": liked, "like_count": count})


@app.post("/posts/<int:post_id>/comments")
@login_required
def add_comment(post_id):
    data = request.get_json(silent=True) or {}
    content = (data.get("content") or "").strip()
    if not content:
        return _error("Comment can't be empty.", 400)
    if len(content) > 500:
        return _error("Comments are limited to 500 characters.", 400)
    if not db.fetch_one("SELECT id FROM posts WHERE id = %s", (post_id,)):
        return _error("Post not found.", 404)

    comment_id, _ = db.execute(
        "INSERT INTO comments (post_id, user_id, content) VALUES (%s, %s, %s)",
        (post_id, g.user_id, content),
    )
    me = db.fetch_one("SELECT username FROM users WHERE id = %s", (g.user_id,))
    return (
        jsonify(
            {
                "id": comment_id,
                "username": me["username"],
                "content": content,
                "created_at": _iso(datetime.now()),
            }
        ),
        201,
    )


# ------------------------------------------------------------------ users

@app.post("/users/<int:user_id>/follow")
@login_required
def toggle_follow(user_id):
    if user_id == g.user_id:
        return _error("You can't follow yourself.", 400)
    if not db.fetch_one("SELECT id FROM users WHERE id = %s", (user_id,)):
        return _error("User not found.", 404)

    existing = db.fetch_one(
        "SELECT id FROM follows WHERE follower_id = %s AND following_id = %s",
        (g.user_id, user_id),
    )
    if existing:
        db.execute(
            "DELETE FROM follows WHERE follower_id = %s AND following_id = %s",
            (g.user_id, user_id),
        )
        following = False
    else:
        try:
            db.execute(
                "INSERT INTO follows (follower_id, following_id) VALUES (%s, %s)",
                (g.user_id, user_id),
            )
        except mysql_errors.IntegrityError:
            pass
        following = True
    followers = db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM follows WHERE following_id = %s", (user_id,)
    )["cnt"]
    return jsonify({"following": following, "followers_count": followers})


@app.get("/users/<int:user_id>")
@login_required
def user_profile(user_id):
    profile = _profile_json(user_id, g.user_id)
    if not profile:
        return _error("User not found.", 404)
    return jsonify(profile)


@app.get("/me")
@login_required
def me():
    profile = _profile_json(g.user_id, g.user_id, include_email=True)
    if not profile:
        return _error("User not found.", 404)
    return jsonify(profile)


@app.post("/me/avatar")
@login_required
def upload_avatar():
    file = request.files.get("image")
    if not file or not file.filename:
        return _error("Choose an image first.", 400)
    try:
        url = storage.upload_image(file, "avatars")
    except ValueError as e:
        return _error(str(e), 400)
    except Exception:
        return _error("Image upload failed. Please try again.", 502)

    old = db.fetch_one("SELECT profile_image FROM users WHERE id = %s", (g.user_id,))
    db.execute("UPDATE users SET profile_image = %s WHERE id = %s", (url, g.user_id))
    if old:
        storage.delete_image(old["profile_image"])
    return jsonify({"profile_image": url})


@app.errorhandler(413)
def too_large(_):
    return _error("Image is too large (8 MB max).", 413)


if __name__ == "__main__":
    app.run(debug=True)