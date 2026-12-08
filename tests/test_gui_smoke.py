"""Builds the real window, opens every tab and checks the layout.  Skipped without a display."""
import time

import pytest

ctk = pytest.importorskip("customtkinter")


@pytest.fixture
def app(mt, monkeypatch):
    monkeypatch.setattr(mt, "missing_tools", lambda: [])        # no pop-up during tests
    try:
        root = ctk.CTk()
    except Exception as exc:                                    # no display available
        pytest.skip(f"no display: {exc}")
    application = mt.MediaToolApp(root)
    yield application
    root.destroy()


def pump(root, n=6):
    for _ in range(n):
        root.update()
        root.update_idletasks()
        time.sleep(0.01)          # let short "after" timers (scroll coalescing) fire


def action_button(page):
    footer = page.winfo_children()[0]
    return next(w for w in footer.winfo_children() if isinstance(w, ctk.CTkButton))


def test_all_tabs_build_and_keep_button_visible(app):
    root = app.root
    pump(root)
    assert len(app._pages) == 10
    assert "🎬 YouTube" in app._pages and "🎧 YT Music" in app._pages
    for name in app._pages:
        app._show_tab(name)
        pump(root)
        btn = action_button(app._pages[name])
        assert btn.winfo_rooty() + btn.winfo_height() <= root.winfo_rooty() + root.winfo_height(), name


def test_window_never_larger_than_screen(app):
    root = app.root
    pump(root)
    _, _, work_width, work_height = app._work_area()
    assert root.winfo_width() <= work_width
    assert root.winfo_height() <= work_height


def test_old_separate_video_audio_tabs_are_merged(app):
    names = list(app._pages)
    assert not any(n.strip().endswith(("Video", "Audio")) for n in names)


@pytest.mark.parametrize("accepted", [True, False])
def test_main_waits_for_warning_confirmation(mt, monkeypatch, accepted):
    events = []

    class Root:
        def mainloop(self):
            events.append("mainloop")

    root = Root()
    monkeypatch.setattr(
        mt,
        "show_startup_warning",
        lambda: events.append("warning") or accepted,
    )
    monkeypatch.setattr(mt.ctk, "CTk", lambda: events.append("root") or root)
    monkeypatch.setattr(mt, "MediaToolApp", lambda _root: events.append("app"))

    mt.main()

    expected = ["warning"]
    if accepted:
        expected.extend(("root", "app", "mainloop"))
    assert events == expected


def test_startup_warning_content_and_ok_button(mt, monkeypatch):
    real_ctk = mt.ctk.CTk
    displayed = {}

    def create_dialog():
        try:
            dialog = real_ctk()
        except Exception as exc:
            pytest.skip(f"no display: {exc}")

        dialog.mainloop = lambda: dialog.wait_window(dialog)

        def inspect_and_accept():
            try:
                def descendants(widget):
                    for child in widget.winfo_children():
                        yield child
                        yield from descendants(child)

                widgets = list(descendants(dialog))
                labels = [
                    widget for widget in widgets
                    if isinstance(widget, mt.ctk.CTkLabel)
                ]
                displayed["labels"] = [
                    label.cget("text").replace("\u200f", "").replace("\u200e", "")
                    for label in labels
                ]
                displayed["justifications"] = [
                    label.cget("justify") for label in labels
                ]
                buttons = [
                    widget for widget in widgets
                    if isinstance(widget, mt.ctk.CTkButton)
                ]
                displayed["buttons"] = [button.cget("text") for button in buttons]
                if buttons:
                    buttons[0].invoke()
            except Exception as exc:
                displayed["error"] = exc
            finally:
                try:
                    if dialog.winfo_exists():
                        dialog.destroy()
                except Exception:
                    pass

        dialog.after(100, inspect_and_accept)
        return dialog

    monkeypatch.setattr(mt.ctk, "CTk", create_dialog)

    assert mt.show_startup_warning() is True
    assert "error" not in displayed
    assert displayed["labels"] == [
        "⚠️ تنبيه",
        "هذا البرنامج أداة للتحميل، وأنا أتبرأ من أي إساءة لاستخدامه. "
        "استخدمه فيما يرضي الله، ولا تستخدمه في تنزيل أغانٍ أو أفلام تحتوي "
        "على ما لا يرضي الله. والمسؤولية على المستخدم وحده.",
        "⚠️ Warning",
        "This is a downloading tool, and I disclaim any responsibility for its misuse. "
        "Use it only in ways that please God, and do not use it to download songs or films "
        "containing anything that displeases Him. You alone are responsible.",
    ]
    assert displayed["justifications"] == ["center"] * 4
    assert displayed["buttons"] == ["حسنًا"]


# ── scrolling (mouse wheel + touchpad) ───────────────────────────────────────
class FakeWheel:
    """Minimal stand-in for a Tk wheel event."""
    def __init__(self, x, y, delta=0, num=0):
        self.x_root, self.y_root, self.delta, self.num = x, y, delta, num


class FakePlatform:
    def __init__(self, platform):
        self.platform = platform

    def __getattr__(self, name):
        import sys
        return getattr(sys, name)


def find_scroller(widget):
    for child in widget.winfo_children():
        sc = getattr(child, "_mt_scroller", None) or find_scroller(child)
        if sc:
            return sc
    return None


def small_window_app(app):
    app.root.geometry("760x420")
    app.root.lift()
    app.root.focus_force()
    pump(app.root, 10)
    app._show_tab("🎬 YouTube")
    pump(app.root, 10)
    sc = find_scroller(app._pages["🎬 YouTube"])
    if sc._content_h <= sc._cv.winfo_height():
        pytest.skip("content fits on this display scale; nothing to scroll")
    return sc


@pytest.mark.parametrize("platform,kwargs", [
    ("win32", dict(delta=-12)),          # touchpad: tiny Windows deltas must still scroll
    ("win32", dict(delta=-120)),         # one mouse-wheel notch
    ("linux", dict(num=5)),
])
def test_wheel_and_touchpad_scroll_the_page(mt, app, monkeypatch, platform, kwargs):
    sc = small_window_app(app)
    monkeypatch.setattr(mt, "sys", FakePlatform(platform))
    x = sc._cv.winfo_rootx() + 30
    y = sc._cv.winfo_rooty() + sc._cv.winfo_height() - 15      # pointer over the page, away from text boxes
    assert sc._cv.yview()[0] == 0.0
    for _ in range(3):
        app._on_wheel(FakeWheel(x, y, **kwargs))
    pump(app.root, 10)
    assert sc._cv.yview()[0] > 0.0


def test_scroll_events_are_coalesced(mt, app, monkeypatch):
    sc = small_window_app(app)
    monkeypatch.setattr(mt, "sys", FakePlatform("win32"))
    repaints = []
    real_apply = sc._apply
    monkeypatch.setattr(sc, "_apply", lambda: (repaints.append(1), real_apply()))
    x = sc._cv.winfo_rootx() + 30
    y = sc._cv.winfo_rooty() + sc._cv.winfo_height() - 15
    for _ in range(40):
        app._on_wheel(FakeWheel(x, y, delta=-3))
    pump(app.root, 10)
    assert len(repaints) == 1                                  # 40 events → one repaint
    assert sc._cv.yview()[0] > 0.0


def test_wheel_scrolls_active_page_when_hit_test_returns_none(mt, app, monkeypatch):
    sc = small_window_app(app)
    monkeypatch.setattr(app.root, "winfo_containing", lambda _x, _y: None)
    monkeypatch.setattr(mt, "sys", FakePlatform("win32"))
    x = sc._cv.winfo_rootx() + 30
    y = sc._cv.winfo_rooty() + sc._cv.winfo_height() - 15

    app._on_wheel(FakeWheel(x, y, delta=-120))
    pump(app.root, 10)

    assert sc._cv.yview()[0] > 0.0


def test_page_that_fits_does_not_scroll(mt, app, monkeypatch):
    app._show_tab("🔢 Rename Files")
    pump(app.root, 10)
    sc = find_scroller(app._pages["🔢 Rename Files"])
    if sc._content_h > sc._cv.winfo_height():
        pytest.skip("page does not fit on this display")
    monkeypatch.setattr(mt, "sys", FakePlatform("win32"))
    app._on_wheel(FakeWheel(sc._cv.winfo_rootx() + 30, sc._cv.winfo_rooty() + 30, delta=-120))
    pump(app.root, 10)
    assert sc._cv.yview() == (0.0, 1.0)
