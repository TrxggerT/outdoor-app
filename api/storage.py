"""Image storage on Cloudinary (replaces the uploads/ folders)."""
import cloudinary
import cloudinary.uploader

# Reads CLOUDINARY_URL from the environment
cloudinary.config(secure=True)

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


def public_url(value):
    """DB values from the old PHP app were bare filenames (now gone from
    Render's disk). Only real URLs count as images."""
    return value if value and value.startswith("http") else None


def upload_image(file_storage, folder):
    if file_storage.mimetype not in ALLOWED_TYPES:
        raise ValueError("Only JPG, PNG, WEBP or GIF images are allowed.")
    file_storage.stream.seek(0)
    result = cloudinary.uploader.upload(
        file_storage.stream, folder=f"outdoor/{folder}", resource_type="image"
    )
    return result["secure_url"]


def delete_image(url):
    """Best-effort delete. Never raises."""
    if not url or "res.cloudinary.com" not in url or "/upload/" not in url:
        return
    try:
        parts = url.split("/upload/", 1)[1].split("/")
        if parts[0].startswith("v") and parts[0][1:].isdigit():
            parts = parts[1:]
        public_id = "/".join(parts).rsplit(".", 1)[0]
        cloudinary.uploader.destroy(public_id)
    except Exception:
        pass