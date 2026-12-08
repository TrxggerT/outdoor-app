import mimetypes
import os

import requests

BASE_URL = "https://outdoor-api-eiy1.onrender.com"

TIMEOUT = 60


class ApiError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.message = message
        self.status = status


class Api:
    def __init__(self, base_url=BASE_URL):
        self.base_url = base_url.rstrip("/")
        self.token = None

    def _request(self, method, path, **kwargs):
        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            response = requests.request(
                method,
                f"{self.base_url}{path}",
                headers=headers,
                timeout=TIMEOUT,
                **kwargs,
            )
        except requests.exceptions.ConnectionError:
            raise ApiError("Can't reach the server. Check your connection.")
        except requests.exceptions.Timeout:
            raise ApiError("The server took too long to respond.")
        try:
            data = response.json()
        except ValueError:
            data = {}
        if not response.ok:
            raise ApiError(
                data.get("error", f"Request failed ({response.status_code})"),
                response.status_code,
            )
        return data

    # --- auth
    def register(self, username, email, password):
        return self._request(
            "POST", "/register",
            json={"username": username, "email": email, "password": password},
        )

    def login(self, username, password):
        return self._request(
            "POST", "/login", json={"username": username, "password": password}
        )

    # --- reading
    def me(self):
        return self._request("GET", "/me")

    def user(self, user_id):
        return self._request("GET", f"/users/{user_id}")

    def feed(self):
        return self._request("GET", "/feed")

    def explore(self):
        return self._request("GET", "/explore")

    # --- actions
    def create_post(self, content, location="", image_path=None):
        data = {"content": content, "location": location}
        if not image_path:
            return self._request("POST", "/posts", data=data)
        with open(image_path, "rb") as f:
            files = {"image": (os.path.basename(image_path), f, _mime(image_path))}
            return self._request("POST", "/posts", data=data, files=files)

    def delete_post(self, post_id):
        return self._request("DELETE", f"/posts/{post_id}")

    def toggle_like(self, post_id):
        return self._request("POST", f"/posts/{post_id}/like")

    def add_comment(self, post_id, content):
        return self._request(
            "POST", f"/posts/{post_id}/comments", json={"content": content}
        )

    def toggle_follow(self, user_id):
        return self._request("POST", f"/users/{user_id}/follow")

    def upload_avatar(self, image_path):
        with open(image_path, "rb") as f:
            files = {"image": (os.path.basename(image_path), f, _mime(image_path))}
            return self._request("POST", "/me/avatar", files=files)


def _mime(path):
    return mimetypes.guess_type(path)[0] or "application/octet-stream"