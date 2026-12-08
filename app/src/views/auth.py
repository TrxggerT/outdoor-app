"""Login and register screens (replace auth/login.php and auth/register.php)."""
import flet as ft

from api_client import ApiError


def _auth_view(route, fields, error, button, footer):
    return ft.View(
        route,
        controls=[
            ft.Container(
                ft.Column(
                    [
                        ft.Icon(ft.Icons.LANDSCAPE, size=56, color=ft.Colors.GREEN_700),
                        ft.Text("Outdoor", size=28, weight=ft.FontWeight.BOLD),
                        *fields,
                        error,
                        button,
                        footer,
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                ),
                width=340,
            )
        ],
        vertical_alignment=ft.MainAxisAlignment.CENTER,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        scroll=ft.ScrollMode.AUTO,
    )


def login_view(ctx):
    username = ft.TextField(label="Username", autofocus=True, width=340)
    password = ft.TextField(
        label="Password", password=True, can_reveal_password=True, width=340
    )
    error = ft.Text(color=ft.Colors.RED_700, visible=False)
    button = ft.FilledButton("Log in", width=340)

    def submit(e):
        error.visible = False
        name, pw = username.value.strip(), password.value.strip()
        if not name or not pw:
            error.value = "Please enter both username and password."
            error.visible = True
            ctx.page.update()
            return
        button.disabled, button.text = True, "Logging in..."
        ctx.page.update()
        try:
            data = ctx.api.login(name, pw)
        except ApiError as err:
            error.value, error.visible = err.message, True
            button.disabled, button.text = False, "Log in"
            ctx.page.update()
            return
        ctx.start_session(data["token"], data["user"])
        ctx.page.go("/")

    button.on_click = submit
    username.on_submit = lambda e: password.focus()
    password.on_submit = submit

    footer = ft.TextButton("No account? Create one", on_click=lambda e: ctx.page.go("/register"))
    return _auth_view("/login", [username, password], error, button, footer), None


def register_view(ctx):
    username = ft.TextField(label="Username", autofocus=True, width=340, max_length=50)
    email = ft.TextField(label="Email", width=340, keyboard_type=ft.KeyboardType.EMAIL)
    password = ft.TextField(
        label="Password", password=True, can_reveal_password=True, width=340
    )
    confirm = ft.TextField(
        label="Confirm password", password=True, can_reveal_password=True, width=340
    )
    error = ft.Text(color=ft.Colors.RED_700, visible=False)
    button = ft.FilledButton("Create account", width=340)

    def show_error(message):
        error.value, error.visible = message, True
        button.disabled, button.text = False, "Create account"
        ctx.page.update()

    def submit(e):
        error.visible = False
        if not username.value.strip():
            return show_error("Username is required.")
        if not email.value.strip():
            return show_error("Valid email is required.")
        if len(password.value.strip()) < 6:
            return show_error("Password must be at least 6 characters.")
        if password.value.strip() != confirm.value.strip():
            return show_error("Passwords do not match.")
        button.disabled, button.text = True, "Creating account..."
        ctx.page.update()
        try:
            ctx.api.register(
                username.value.strip(), email.value.strip(), password.value.strip()
            )
        except ApiError as err:
            return show_error(err.message)
        ctx.snack("Account created. Please log in.")
        ctx.page.go("/login")

    button.on_click = submit
    confirm.on_submit = submit

    footer = ft.TextButton("Already have an account? Log in", on_click=lambda e: ctx.page.go("/login"))
    return _auth_view("/register", [username, email, password, confirm], error, button, footer), None