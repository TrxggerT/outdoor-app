"""Feed and Explore (replace pages/dashboard.php and pages/explore.php)."""
import flet as ft

from api_client import ApiError
from views.components import main_view, post_card

IMAGE_TYPES = ["jpg", "jpeg", "png", "gif", "webp"]


def feed_view(ctx):
    return _timeline(ctx, "/", "Outdoor", 0, ctx.api.feed, composer=True)


def explore_view(ctx):
    return _timeline(ctx, "/explore", "Explore", 1, ctx.api.explore, composer=False)


def _composer(ctx, on_posted):
    content = ft.TextField(
        hint_text="Share your outdoor adventure...", multiline=True, min_lines=2, max_lines=5
    )
    location = ft.TextField(
        hint_text="Location (optional)", prefix_icon=ft.Icons.PLACE_OUTLINED, dense=True, max_length=100
    )
    chosen = {"path": None}
    file_label = ft.Text("", size=12, expand=True)
    remove_btn = ft.IconButton(ft.Icons.CLOSE, visible=False, tooltip="Remove photo")
    post_btn = ft.FilledButton("Post")

    def on_pick(e: ft.FilePickerResultEvent):
        if e.files:
            chosen["path"] = e.files[0].path
            file_label.value = e.files[0].name
            remove_btn.visible = True
            ctx.page.update()

    picker = ft.FilePicker(on_result=on_pick)
    ctx.page.overlay.append(picker)

    def clear_photo(e=None):
        chosen["path"] = None
        file_label.value = ""
        remove_btn.visible = False
        ctx.page.update()

    def submit(e):
        text = (content.value or "").strip()
        if not text:
            ctx.snack("Write something first.", error=True)
            return
        post_btn.disabled, post_btn.text = True, "Posting..."
        ctx.page.update()
        try:
            ctx.api.create_post(text, (location.value or "").strip(), chosen["path"])
        except ApiError as err:
            ctx.fail(err)
            post_btn.disabled, post_btn.text = False, "Post"
            ctx.page.update()
            return
        content.value = location.value = ""
        post_btn.disabled, post_btn.text = False, "Post"
        clear_photo()
        on_posted()

    remove_btn.on_click = clear_photo
    post_btn.on_click = submit

    attach = ft.TextButton(
        "Add photo",
        icon=ft.Icons.IMAGE_OUTLINED,
        on_click=lambda e: picker.pick_files(
            allow_multiple=False, file_type=ft.FilePickerFileType.IMAGE
        ),
    )
    return ft.Card(
        content=ft.Container(
            ft.Column([content, location, ft.Row([attach, file_label, remove_btn, post_btn])], spacing=8),
            padding=12,
        )
    )


def _timeline(ctx, route, title, selected, fetch, composer):
    posts_col = ft.Column(spacing=12, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
    spinner = ft.ProgressRing(width=28, height=28, visible=False)
    note = ft.Text("", italic=True, color=ft.Colors.OUTLINE, visible=False)

    def load():
        spinner.visible = True
        note.visible = False
        ctx.page.update()
        try:
            data = fetch()
        except ApiError as err:
            spinner.visible = False
            note.value, note.visible = err.message, True
            ctx.page.update()
            ctx.fail(err)
            return
        if not ctx.user:  # logged out while the request was in flight
            return
        spinner.visible = False
        posts = data["posts"]
        posts_col.controls = [
            post_card(ctx, p, on_refresh=load, show_follow=(route == "/explore"))
            for p in posts
        ]
        if not posts:
            note.value = "No posts yet. Be the first to post!"
            note.visible = True
        elif data.get("mode") == "explore":
            note.value = "You're not following anyone yet, so here's what everyone is posting."
            note.visible = True
        ctx.page.update()

    controls = []
    if composer:
        controls.append(_composer(ctx, load))
    controls += [ft.Row([spinner], alignment=ft.MainAxisAlignment.CENTER), note, posts_col]
    return main_view(ctx, route, title, controls, selected), load