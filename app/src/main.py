import threading

import flet as ft

from api_client import Api, BASE_URL
from context import AppContext
from views.auth import login_view, register_view
from views.feed import explore_view, feed_view
from views.profile import profile_view, user_view

PUBLIC_ROUTES = {"/login", "/register"}


def main(page: ft.Page):
    page.title = "Outdoor"
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.GREEN)
    page.window.width = 420
    page.window.height = 820
    page.padding = 0

    ctx = AppContext(page, Api(BASE_URL))
    ctx.restore_session()

    def route_change(e):
        route = page.route
        page.views.clear()
        page.overlay.clear()  # drop the previous screen's file pickers

        # Route guard, like requireLogin() in the PHP app
        if not ctx.user and route not in PUBLIC_ROUTES:
            page.go("/login")
            return
        if ctx.user and route in PUBLIC_ROUTES:
            page.go("/")
            return

        troute = ft.TemplateRoute(route)
        if route == "/login":
            built = login_view(ctx)
        elif route == "/register":
            built = register_view(ctx)
        elif route == "/":
            built = feed_view(ctx)
        elif route == "/explore":
            built = explore_view(ctx)
        elif route == "/profile":
            built = profile_view(ctx)
        elif troute.match("/user/:uid") and str(troute.uid).isdigit():
            if int(troute.uid) == ctx.user["id"]:
                page.go("/profile")
                return
            built = user_view(ctx, int(troute.uid))
        else:
            built = (
                ft.View(route, [ft.Text("Page not found"), ft.TextButton("Go home", on_click=lambda _: page.go("/"))]),
                None,
            )

        view, loader = built
        page.views.append(view)
        page.update()
        if loader:
            # Load data in the background so the screen appears immediately
            threading.Thread(target=loader, daemon=True).start()

    page.on_route_change = route_change
    page.go("/" if ctx.user else "/login")


ft.app(main)