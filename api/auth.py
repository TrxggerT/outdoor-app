"""Password hashing and JWT helpers (replaces PHP sessions)."""
import datetime
import functools
import os

import bcrypt
import jwt
from flask import g, jsonify, request

TOKEN_DAYS = 7


def _secret():
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise RuntimeError("JWT_SECRET environment variable is not set")
    return secret


def _pw_bytes(password):
    # bcrypt only uses the first 72 bytes (PHP's password_hash did the same)
    return password.encode("utf-8")[:72]


def hash_password(password):
    return bcrypt.hashpw(_pw_bytes(password), bcrypt.gensalt()).decode()


def verify_password(password, stored_hash):
    # Also verifies the $2y$ hashes created by PHP's password_hash()
    try:
        return bcrypt.checkpw(_pw_bytes(password), stored_hash.encode())
    except ValueError:
        return False


def create_token(user_id, username):
    now = datetime.datetime.now(datetime.timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "iat": now,
        "exp": now + datetime.timedelta(days=TOKEN_DAYS),
    }
    return jwt.encode(payload, _secret(), algorithm="HS256")


def login_required(view):
    """Like PHP's requireLogin(): sets g.user_id or returns 401."""

    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return jsonify({"error": "Login required."}), 401
        try:
            data = jwt.decode(header[7:], _secret(), algorithms=["HS256"])
            g.user_id = int(data["sub"])
        except (jwt.InvalidTokenError, KeyError, ValueError):
            return jsonify({"error": "Session expired. Please log in again."}), 401
        return view(*args, **kwargs)

    return wrapper