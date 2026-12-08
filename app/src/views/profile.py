"""Own profile and other users' profiles (replace pages/profile.php and user.php)."""
import flet as ft

from api_client import ApiError
from views.components import avatar, main_view, month_year, post_card


def profile_view(ctx):
    return _profile(ctx, own=True, user_id=ctx.user["id"])


def user_view(ctx, user_id):
    return _profile(ctx, own=False, user_id=user_id)


def _stat(label, value):
    return ft.Column(
        [ft.Text(str(value), size=18, weight=ft.FontWeight.BOLD), ft.Text(label, size=12)],
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=0,
    )


def _profile(ctx, own, user_id):
    header = ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=6)
    posts_col = ft.Column(spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    spinner = ft.ProgressRing(width=28, height=28, visible=False)

    picker = None
    if own:

        def on_pick(e: ft.FilePickerResultEvent):
            if not e.files:
                return
            try:
                res = ctx.api.upload_avatar(e.files[0].path)
            except ApiError as err:
                ctx.fail(err)
                return
            ctx.user["profile_image"] = res["profile_image"]
            ctx.snack("Profile photo updated")
            load()

        picker = ft.FilePicker(on_result=on_pick)
        ctx.page.overlay.append(picker)

    def load():
        spinner.visible = True
        ctx.page.update()
        try:
            p = ctx.api.me() if own else ctx.api.user(user_id)
        except ApiError as err:
            spinner.visible = False
            header.controls = [ft.Text(err.message, color=ft.Colors.RED_700)]
            ctx.page.update()
            if own:
                ctx.fail(err)
            return
        if not ctx.user:  # logged out while the request was in flight
            return
        spinner.visible = False

        header.controls = [
            avatar(p["username"], p["profile_image"], radius=44),
            ft.Text(p["username"], size=22, weight=ft.FontWeight.BOLD),
        ]
        if own:
            header.controls.append(ft.Text(p["email"], size=13, color=ft.Colors.OUTLINE))
        header.controls.append(
            ft.Text(f"Joined {month_year(p['created_at'])}", size=12, color=ft.Colors.OUTLINE)
        )
        header.controls.append(
            ft.Row(
                [
                    _stat("Posts", p["post_count"]),
                    _stat("Followers", p["followers_count"]),
                    _stat("Following", p["following_count"]),
                ],
                alignment=ft.MainAxisAlignment.SPACE_EVENLY,
            )
        )

        if own:
            header.controls.append(
                ft.OutlinedButton(
                    "Change photo",
                    icon=ft.Icons.PHOTO_CAMERA_OUTLINED,
                    on_click=lambda e: picker.pick_files(
                        allow_multiple=False, file_type=ft.FilePickerFileType.IMAGE
                    ),
                )
            )
        else:

            def toggle_follow(e):
                try:
                    ctx.api.toggle_follow(user_id)
                except ApiError as err:
                    ctx.fail(err)
                    return
                load()

            header.controls.append(
                ft.OutlinedButton("Following", on_click=toggle_follow)
                if p["is_following"]
                else ft.FilledButton("+ Follow", on_click=toggle_follow)
            )

        posts_col.controls = [
            post_card(ctx, post, on_refresh=load, can_delete=own) for post in p["posts"]
        ]
        if not p["posts"]:
            posts_col.controls = [
                ft.Text(
                    "You haven't posted yet." if own else f"{p['username']} hasn't posted yet.",
                    italic=True,
                    color=ft.Colors.OUTLINE,
                )
            ]
        ctx.page.update()

    controls = [ft.Row([spinner], alignment=ft.MainAxisAlignment.CENTER), header, ft.Divider(), posts_col]
    if own:
        view = main_view(ctx, "/profile", "Profile", controls, 2)
    else:
        back = ft.IconButton(ft.Icons.ARROW_BACK, on_click=lambda e: ctx.page.go("/explore"))
        view = main_view(ctx, f"/user/{user_id}", "Profile", controls, 1, leading=back)
    return view, load