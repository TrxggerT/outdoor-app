"""Reusable UI pieces: avatar, post card, and the main page scaffold."""
from datetime import datetime

import flet as ft

from api_client import ApiError

NAV_ROUTES = ["/", "/explore", "/profile"]


def _parse(iso):
    try:
        return datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None


def fmt_date(iso):
    dt = _parse(iso)
    if not dt:
        return ""
    hour = dt.hour % 12 or 12
    suffix = "am" if dt.hour < 12 else "pm"
    return f"{dt:%b} {dt.day}, {dt.year} · {hour}:{dt:%M}{suffix}"


def month_year(iso):
    dt = _parse(iso)
    return f"{dt:%B %Y}" if dt else ""


def avatar(username, image_url, radius=20):
    return ft.CircleAvatar(
        radius=radius,
        foreground_image_src=image_url or None,
        content=ft.Text((username or "?")[:1].upper(), size=radius * 0.8),
    )


def logout_button(ctx):
    return ft.IconButton(ft.Icons.LOGOUT, tooltip="Log out", on_click=lambda e: ctx.logout())


def main_view(ctx, route, title, controls, selected, actions=None, leading=None):
    """Page with an app bar and the bottom navigation (Feed / Explore / Profile)."""
    return ft.View(
        route,
        controls=controls,
        appbar=ft.AppBar(
            title=ft.Text(title),
            center_title=False,
            leading=leading,
            actions=(actions or []) + [logout_button(ctx)],
        ),
        navigation_bar=ft.NavigationBar(
            selected_index=selected,
            destinations=[
                ft.NavigationBarDestination(
                    icon=ft.Icons.HOME_OUTLINED, selected_icon=ft.Icons.HOME, label="Feed"
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.EXPLORE_OUTLINED, selected_icon=ft.Icons.EXPLORE, label="Explore"
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.PERSON_OUTLINE, selected_icon=ft.Icons.PERSON, label="Profile"
                ),
            ],
            on_change=lambda e: ctx.page.go(NAV_ROUTES[e.control.selected_index]),
        ),
        scroll=ft.ScrollMode.AUTO,
        padding=12,
    )


def _comment_row(comment):
    return ft.Text(
        spans=[
            ft.TextSpan(comment["username"] + "  ", ft.TextStyle(weight=ft.FontWeight.BOLD)),
            ft.TextSpan(comment["content"]),
        ],
        size=13,
    )


def post_card(ctx, post, on_refresh, show_follow=False, can_delete=False):
    """One post. Likes and comments update in place; follow/delete reload the list."""
    author = post["author"]
    is_own = author["id"] == ctx.user["id"]
    has_comments = "comments" in post

    # --- header
    def open_author(e):
        ctx.page.go("/profile" if is_own else f"/user/{author['id']}")

    header_controls = [
        avatar(author["username"], author["profile_image"]),
        ft.Column(
            [
                ft.TextButton(author["username"], on_click=open_author, style=ft.ButtonStyle(padding=0)),
                ft.Text(
                    " · ".join(x for x in [post["location"], fmt_date(post["created_at"])] if x),
                    size=12,
                    color=ft.Colors.OUTLINE,
                ),
            ],
            spacing=0,
            expand=True,
        ),
    ]

    if show_follow and not is_own:

        def toggle_follow(e):
            try:
                ctx.api.toggle_follow(author["id"])
            except ApiError as err:
                ctx.fail(err)
                return
            on_refresh()

        header_controls.append(
            ft.OutlinedButton("Following", on_click=toggle_follow)
            if post["user_follows"]
            else ft.FilledTonalButton("+ Follow", on_click=toggle_follow)
        )

    if can_delete:

        def confirm_delete(e):
            def do_delete(_):
                ctx.page.close(dlg)
                try:
                    ctx.api.delete_post(post["id"])
                except ApiError as err:
                    ctx.fail(err)
                    return
                ctx.snack("Post deleted")
                on_refresh()

            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text("Delete post?"),
                content=ft.Text("This can't be undone."),
                actions=[
                    ft.TextButton("Cancel", on_click=lambda _: ctx.page.close(dlg)),
                    ft.TextButton("Delete", on_click=do_delete),
                ],
            )
            ctx.page.open(dlg)

        header_controls.append(
            ft.IconButton(ft.Icons.DELETE_OUTLINE, tooltip="Delete post", on_click=confirm_delete)
        )

    body = [ft.Row(header_controls, vertical_alignment=ft.CrossAxisAlignment.CENTER)]

    if post["image"]:
        body.append(
            ft.Image(
                src=post["image"],
                fit=ft.ImageFit.COVER,
                height=240,
                border_radius=ft.border_radius.all(8),
            )
        )
    body.append(ft.Text(post["content"], selectable=True))

    # --- likes (you can't like your own post, same as the PHP app)
    like_count = ft.Text(str(post["like_count"]))

    def heart(liked):
        return (ft.Icons.FAVORITE if liked else ft.Icons.FAVORITE_BORDER,
                ft.Colors.RED_500 if liked else None)

    icon, color = heart(post["user_liked"])
    like_btn = ft.IconButton(icon, icon_color=color, disabled=is_own)

    def toggle_like(e):
        try:
            res = ctx.api.toggle_like(post["id"])
        except ApiError as err:
            ctx.fail(err)
            return
        like_btn.icon, like_btn.icon_color = heart(res["liked"])
        like_count.value = str(res["like_count"])
        ctx.page.update()

    like_btn.on_click = toggle_like
    actions = [like_btn, like_count]

    # --- comments
    if has_comments:
        n = {"count": len(post["comments"])}
        comments_col = ft.Column(
            [_comment_row(c) for c in post["comments"]], spacing=4
        )
        comment_field = ft.TextField(
            hint_text="Add a comment...", dense=True, expand=True, max_length=500
        )
        send_btn = ft.IconButton(ft.Icons.SEND, tooltip="Send")
        comment_box = ft.Column(
            [comments_col, ft.Row([comment_field, send_btn])],
            visible=False,
        )
        comments_btn = ft.TextButton(
            f"{n['count']} comments", icon=ft.Icons.CHAT_BUBBLE_OUTLINE
        )

        def toggle_comments(e):
            comment_box.visible = not comment_box.visible
            ctx.page.update()

        def send_comment(e):
            text = (comment_field.value or "").strip()
            if not text:
                return
            try:
                c = ctx.api.add_comment(post["id"], text)
            except ApiError as err:
                ctx.fail(err)
                return
            comments_col.controls.append(_comment_row(c))
            n["count"] += 1
            comments_btn.text = f"{n['count']} comments"
            comment_field.value = ""
            ctx.page.update()

        comments_btn.on_click = toggle_comments
        comment_field.on_submit = send_comment
        send_btn.on_click = send_comment
        actions.append(comments_btn)
        body.append(ft.Row(actions))
        body.append(comment_box)
    else:
        body.append(ft.Row(actions))

    return ft.Card(
        content=ft.Container(
            ft.Column(body, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
            padding=12,
        )
    )