"""Shared app state: the page, the API client and the logged-in user."""
import flet as ft

from api_client import Api, ApiError


class AppContext:
    def __init__(self, page: ft.Page, api: Api):
        self.page = page
        self.api = api
        self.user = None  # {"id", "username", "profile_image"} when logged in

    # --- session (token is kept in client_storage so login survives restarts)
    def restore_session(self):
        token = self.page.client_storage.get("token")
        if not token:
            return False
        self.api.token = token
        try:
            me = self.api.me()
        except ApiError as err:
            if err.status == 401:
                self.clear_session()
            else:
                # Server unreachable: keep the token but don't pretend we're in
                self.api.token = None
            return False
        self.user = {
            "id": me["id"],
            "username": me["username"],
            "profile_image": me["profile_image"],
        }
        return True

    def start_session(self, token, user):
        self.api.token = token
        self.user = user
        self.page.client_storage.set("token", token)

    def clear_session(self):
        self.api.token = None
        self.user = None
        self.page.client_storage.remove("token")

    def logout(self):
        self.clear_session()
        self.page.go("/login")

    # --- feedback
    def snack(self, message, error=False):
        self.page.open(
            ft.SnackBar(
                ft.Text(message),
                bgcolor=ft.Colors.RED_700 if error else None,
            )
        )

    def fail(self, err):
        """Show an API error. Expired sessions go back to the login screen."""
        if isinstance(err, ApiError) and err.status == 401 and self.user:
            self.clear_session()
            self.page.go("/login")
            self.snack("Session expired. Please log in again.", error=True)
            return
        message = err.message if isinstance(err, ApiError) else "Something went wrong."
        self.snack(message, error=True)