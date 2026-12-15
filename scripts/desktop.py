"""Abaqus-Lite in its own desktop window (pywebview on Microsoft Edge WebView2).

Started by ``Abaqus-Lite.exe`` (the desktop shortcut) with ``pythonw``. The approach
follows HKAI_AIKENSA's station window, but as a normal resizable window:

* the window opens at once with a local loading page, then shows the workbench as
  soon as ``/api/health`` answers;
* the server is a separate hidden ``serve.py --window`` process. Closing the window
  leaves it alone; it stops by itself when the window is closed and no job is active,
  so a running analysis is never ended here;
* a second start brings the open window to the front;
* downloads ask where to save, and the app's own extra tabs open as windows.

``--check`` opens the window on a temporary data directory, confirms that the page and
its 3D view start, closes it again and reports the result. The installer ends with it.
"""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import locale
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "scripts"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import serve  # noqa: E402 - scripts/ is only importable after the lines above.

TITLE = "Abaqus-Lite"
STATE = ROOT / ".local"
ICON = ROOT / "scripts" / "windows" / "Abaqus-Lite.ico"
LOADING_PAGE = ROOT / "scripts" / "windows" / "loading.html"
APP_ID = "HiroshimaKasei.AbaqusLite"
WEBVIEW2_CLIENT = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
# The first start after an update may install packages and build the UI.
CHECK_TIMEOUT = 300
KEEP_LOGS = 10

TEXT = {
    "ja": {
        "missing": "ウィンドウ表示に必要な部品が見つかりません：{detail}\n\n"
        "Abaqus-Lite フォルダーの install-abaqus-lite.cmd を実行してください。",
        "webview2": "Microsoft Edge WebView2 ランタイム",
        "webview_failed": "ウィンドウの表示部品（WebView2）を起動できませんでした。\n\n{detail}\n\n"
        "install-abaqus-lite.cmd を実行してください。"
        "start-abaqus-qol.cmd を使うとブラウザーで起動できます。",
        "already_open": "Abaqus-Lite はすでに開いています。",
        "close_dirty": "保存中の変更があります。このまま閉じると失われる可能性があります。",
        "close_jobs": "実行中または待機中のジョブが {count} 件あります（{names}）。\n"
        "ウィンドウを閉じても処理は続きます。もう一度 Abaqus-Lite を開くと状況を確認できます。",
        "close_question": "ウィンドウを閉じますか？",
    },
    "en": {
        "missing": "A part needed for the window is missing: {detail}\n\n"
        "Run install-abaqus-lite.cmd in the Abaqus-Lite folder.",
        "webview2": "Microsoft Edge WebView2 Runtime",
        "webview_failed": "The window's display component (WebView2) could not start.\n\n{detail}\n\n"
        "Run install-abaqus-lite.cmd. start-abaqus-qol.cmd still opens the workbench in a browser.",
        "already_open": "Abaqus-Lite is already open.",
        "close_dirty": "Changes are still being saved. Closing now may lose them.",
        "close_jobs": "{count} job(s) are running or waiting ({names}).\n"
        "They continue after the window is closed. Open Abaqus-Lite again to see them.",
        "close_question": "Close the window?",
    },
}


def system_language():
    """Japanese Windows gets Japanese; the page's own choice is used once it is loaded."""
    try:
        return "ja" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x11 else "en"
    except (AttributeError, OSError):
        return "ja"


def message(text):
    print(text, flush=True)
    ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10)


def webview2_version():
    """Installed WebView2 Runtime version, or an empty string."""
    import winreg

    for hive, prefix in (
        (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\WOW6432Node\\"),
        (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE\\"),
        (winreg.HKEY_CURRENT_USER, "SOFTWARE\\"),
    ):
        try:
            with winreg.OpenKey(hive, prefix + WEBVIEW2_CLIENT) as key:
                version = str(winreg.QueryValueEx(key, "pv")[0])
        except OSError:
            continue
        if version and version != "0.0.0.0":
            return version
    return ""


def window_title(port):
    return TITLE if port == serve.DEFAULT_PORT else f"{TITLE} ({port})"


def window_size():
    """1440 x 900, or 92 % of a smaller work area (logical pixels)."""
    area = wintypes.RECT()
    if not ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0):
        return 1280, 800
    return (
        min(1440, int((area.right - area.left) * 0.92)),
        min(900, int((area.bottom - area.top) * 0.92)),
    )


def record_path(port):
    return STATE / f"window-{port}.json"


def focus_open_window(port):
    """Bring the window recorded for this port to the front; False when it is not there."""
    try:
        record = json.loads(record_path(port).read_text(encoding="utf-8"))
        handle, pid = wintypes.HWND(int(record["hwnd"])), int(record["pid"])
    except (OSError, ValueError, KeyError, TypeError):
        return False
    user32 = ctypes.windll.user32
    owner = wintypes.DWORD()
    user32.GetWindowThreadProcessId(handle, ctypes.byref(owner))
    if owner.value != pid:
        return False  # The handle now belongs to another program.
    if user32.IsIconic(handle):
        user32.ShowWindow(handle, 9)
    user32.SetForegroundWindow(handle)
    return True


def take_window_lock(port, seconds=2.0):
    """The lock of the one window on this port, or ``None`` when another holds it."""
    from services import ownership

    lock = ownership.FileLock(serve.window_lock_path(port))
    deadline = time.monotonic() + seconds
    # The server probes this lock for an instant, so one refusal proves nothing.
    while not lock.acquire():
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.1)
    return lock


class Server:
    """The hidden ``serve.py --window`` process and its log."""

    def __init__(self, port, update=False, environment=None, grace=None):
        self.port = port
        self.update = update
        self.environment = environment or {}
        self.grace = grace
        self.log = None
        self.process = None

    def command(self):
        command = [str(serve.venv_python()), str(ROOT / "scripts" / "serve.py"),
                   "--window", "--port", str(self.port)]
        if self.grace is not None:
            command += ["--window-grace", str(self.grace)]
        if self.update:
            command.append("--update")
        return command

    def start(self):
        # One file per start: a start that only finds the running server must not
        # write into that server's log.
        folder = STATE / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        older = sorted(folder.glob("server-*.log"), key=lambda path: path.stat().st_mtime)
        for path in older[: 1 - KEEP_LOGS]:
            try:
                path.unlink()
            except OSError:
                pass  # A running server still writes to it.
        self.log = folder / f"server-{self.port}-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.log"
        with self.log.open("ab") as stream:
            self.process = subprocess.Popen(
                self.command(),
                cwd=ROOT,
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
                # Keep the system encoding, but never fail on a character it lacks.
                env={**os.environ, "PYTHONIOENCODING": ":replace", **self.environment},
            )
        self.update = False  # Only the first start of a session looks for updates.

    def output(self, lines=12):
        try:
            data = self.log.read_bytes()
        except (AttributeError, OSError):
            return []
        text = data.decode(locale.getpreferredencoding(False), errors="replace")
        return [line.rstrip() for line in text.splitlines() if line.strip()][-lines:]

    def wait_ready(self, report, stopped, attempts=3):
        """True once the right server answers. A start that ended without one is repeated.

        An older server may still answer while ``serve.py`` updates or replaces it, so an
        answer counts only from a server newer than this start, or after ``serve.py`` ended
        with 0 because it keeps the running one. That one may be stopping at the same
        moment, hence the repeat.
        """
        for _ in range(attempts):
            self.start()
            began, ended = time.time(), None
            while not stopped.is_set():
                code = self.process.poll()
                live = serve.health(self.port, timeout=1.0)
                if live and (code == 0 or float(live.get("started") or 0) >= began - 1):
                    return True
                if code:
                    report("failed", self.output())
                    return False
                if code == 0:
                    ended = ended or time.monotonic()
                    if time.monotonic() - ended > 5:
                        break
                report("running", self.output(1))
                stopped.wait(0.5)
            if stopped.is_set():
                return False
        report("failed", self.output())
        return False


def loading_html(language):
    return LOADING_PAGE.read_text(encoding="utf-8").replace("__LANG__", language)


def is_local(url, port):
    try:
        parts = urlsplit(url)
        return parts.hostname in {"127.0.0.1", "localhost"} and parts.port == port
    except ValueError:
        return False


def close_question(language, dirty, jobs):
    """What to ask before closing, or an empty string when nothing needs a question."""
    text = TEXT[language]
    parts = []
    if dirty:
        parts.append(text["close_dirty"])
    if jobs:
        names = ", ".join(str(job.get("name") or job.get("mode")) for job in jobs[:3])
        parts.append(text["close_jobs"].format(
            count=len(jobs), names=names + (", …" if len(jobs) > 3 else "")))
    if not parts:
        return ""
    return "\n\n".join([*parts, text["close_question"]])


# ``beforeunload`` is how the page says that an edit is not saved yet.
PAGE_STATE = """(() => {
  const event = new Event('beforeunload', { cancelable: true });
  window.dispatchEvent(event);
  return { dirty: event.defaultPrevented, language: document.documentElement.lang };
})()"""

PAGE_READY = "Boolean(document.querySelector('.app-main'))"
WEBGL = """(() => {
  const canvas = document.createElement('canvas');
  const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
  if (!gl) return '';
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.VERSION));
})()"""


class DesktopWindow:
    def __init__(self, webview, port, server, language):
        self.webview = webview
        self.port = port
        self.server = server
        self.language = language
        self.url = f"http://127.0.0.1:{port}"
        self.stopped = threading.Event()
        self.ready = threading.Event()
        self.failure = ""
        self.confirmed = False
        self.asking = threading.Lock()
        width, height = window_size()
        self.window = webview.create_window(
            window_title(port),
            html=loading_html(language),
            width=width,
            height=height,
            min_size=(800, 560),
            resizable=True,
            fullscreen=False,
            text_select=True,
            zoomable=True,
            background_color="#F4F6F8",
        )
        self.window.events.shown += self.record
        self.window.events.closing += self.on_closing
        self.window.events.closed += self.on_closed

    def record(self):
        handle = int(str(self.window.native.Handle))
        record_path(self.port).write_text(
            json.dumps({"pid": os.getpid(), "hwnd": handle}), encoding="utf-8"
        )

    # --- start -----------------------------------------------------------------
    def report(self, state, lines):
        if state == "failed":
            self.failure = "\n".join(lines) or "serve.py"
            print(self.failure, flush=True)
        self.script(
            f"window.startStatus&&window.startStatus("
            f"{json.dumps(state)},{json.dumps(lines)},{json.dumps(str(self.server.log))})"
        )

    def script(self, code, timeout=5.0):
        """Run page script without ever hanging on a page that does not answer."""
        result = []

        def call():
            try:
                result.append(self.window.evaluate_js(code))
            except Exception:  # noqa: BLE001 - the page may be loading or gone.
                pass

        thread = threading.Thread(target=call, daemon=True)
        thread.start()
        thread.join(timeout)
        return result[0] if result else None

    def connect(self):
        if not self.window.events.shown.wait(60):
            return
        while not self.stopped.is_set():
            if not self.server.wait_ready(self.report, self.stopped):
                return
            self.window.load_url(self.url)
            self.stopped.wait(3)
            if self.stopped.is_set() or serve.health(self.port, timeout=2.0):
                self.ready.set()
                return

    # --- close -----------------------------------------------------------------
    def on_closing(self):
        """Ask first when something is unsaved or running.

        The question needs the page, which answers on this (GUI) thread, so closing is
        refused once and repeated by the helper thread.
        """
        shutting_down = ctypes.windll.user32.GetSystemMetrics(0x2000)
        if self.confirmed or shutting_down or not self.ready.is_set():
            return None
        if self.asking.acquire(blocking=False):
            threading.Thread(target=self.confirm_close, daemon=True).start()
        return False

    def confirm_close(self):
        try:
            page = self.script(PAGE_STATE, timeout=3.0) or {}
            language = page.get("language") if page.get("language") in TEXT else self.language
            question = close_question(language, page.get("dirty"), serve.active_jobs(self.port))
            if question and not self.ask(question):
                return
            self.confirmed = True
            self.window.destroy()
        finally:
            self.asking.release()

    def ask(self, question):
        # Owned by the window: pywebview's own dialog can end up hidden behind it.
        owner = wintypes.HWND(int(str(self.window.native.Handle)))
        answer = ctypes.windll.user32.MessageBoxW(owner, question, TITLE, 0x1 | 0x20 | 0x10000)
        return answer == 1

    def on_closed(self):
        self.stopped.set()
        record_path(self.port).unlink(missing_ok=True)
        for window in list(self.webview.windows):
            if window is not self.window:
                window.destroy()

    # --- pages that the workbench opens in a new tab -----------------------------
    def open_tab(self, url):
        if is_local(url, self.port):
            name = Path(urlsplit(url).path).name
            self.webview.create_window(
                f"{name} - {TITLE}" if name else TITLE, url,
                width=1000, height=760, min_size=(480, 320), text_select=True, zoomable=True,
            )
        elif urlsplit(url).scheme in {"http", "https"}:
            webbrowser.open(url)


def adapt_webview(desktop):
    """Adjust pywebview 6.2.1 (pinned) where it has no setting of its own."""
    from webview.platforms import edgechromium

    original_ready = edgechromium.EdgeChrome.on_webview_ready

    def on_webview_ready(self, sender, args):
        original_ready(self, sender, args)
        if not args.IsSuccess:
            desktop.failure = str(args.InitializationException)
            message(TEXT[desktop.language]["webview_failed"].format(detail=desktop.failure))
            desktop.confirmed = True
            threading.Thread(target=desktop.window.destroy, daemon=True).start()
            return
        # As in a browser: right-click copy and paste, F5, Ctrl+F.
        settings = sender.CoreWebView2.Settings
        settings.AreDefaultContextMenusEnabled = True
        settings.AreBrowserAcceleratorKeysEnabled = True

    def on_new_window_request(self, sender, args):
        args.set_Handled(True)
        # Creating a window waits for this GUI thread, so it starts on another one.
        threading.Thread(target=desktop.open_tab, args=(str(args.get_Uri()),), daemon=True).start()

    edgechromium.EdgeChrome.on_webview_ready = on_webview_ready
    edgechromium.EdgeChrome.on_new_window_request = on_new_window_request


def run_check(desktop, result):
    """Wait for the page, test its 3D support and close the window again."""
    deadline = time.monotonic() + CHECK_TIMEOUT
    try:
        while time.monotonic() < deadline and not desktop.failure and not desktop.stopped.is_set():
            if desktop.ready.is_set() and desktop.script(PAGE_READY) is True:
                health = serve.health(desktop.port) or {}
                result["release"] = health.get("release", "")
                result["valid"] = health.get("releaseValid") is True
                result["webgl"] = desktop.script(WEBGL) or ""
                result["page"] = True
                return
            time.sleep(0.5)
    finally:
        desktop.confirmed = True
        desktop.window.destroy()


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def redirect_output(port):
    """``pythonw`` has no console; keep its messages in a log instead."""
    if sys.stdout is None or sys.stderr is None:
        STATE.mkdir(exist_ok=True)
        stream = (STATE / f"window-{port}.log").open("w", encoding="utf-8", errors="replace")
        sys.stdout = sys.stderr = stream


def main(argv=None):
    parser = argparse.ArgumentParser(description="Abaqus-Lite desktop window")
    parser.add_argument("--port", type=int, default=serve.DEFAULT_PORT)
    parser.add_argument("--update", action="store_true", help="check the Git branch for updates first")
    parser.add_argument("--check", action="store_true",
                        help="open the window on temporary data, test it and close it")
    args = parser.parse_args(argv)
    port = free_port() if args.check else args.port
    redirect_output(port)
    language = system_language()
    text = TEXT[language]

    def fail(detail):
        (print if args.check else message)(detail)
        return 1

    try:
        import webview
    except ImportError as error:
        return fail(text["missing"].format(detail=error))
    version = webview2_version()
    if not version:
        return fail(text["missing"].format(detail=text["webview2"]))

    lock = take_window_lock(port)
    if lock is None:
        if not focus_open_window(port):
            return fail(text["already_open"])
        return 0
    temporary = tempfile.mkdtemp(prefix="abaqus-lite-check-") if args.check else ""
    result = {}
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        server = Server(
            port,
            update=args.update and not args.check,
            environment={"SEAL_DATA": str(Path(temporary) / "data")} if args.check else None,
            grace=0 if args.check else None,
        )
        # Without this pywebview silently drops every download.
        webview.settings["ALLOW_DOWNLOADS"] = True
        desktop = DesktopWindow(webview, port, server, language)
        adapt_webview(desktop)
        threading.Thread(target=desktop.connect, daemon=True).start()
        if args.check:
            threading.Thread(target=run_check, args=(desktop, result), daemon=True).start()
        webview.start(
            gui="edgechromium",
            private_mode=False,
            # Holds the display language, theme and recent files of this window.
            storage_path=str(Path(temporary) / "webview" if args.check else STATE / f"webview-{port}"),
            icon=str(ICON),
        )
    finally:
        lock.release()
    if not args.check:
        return 0

    try:
        stopped = server.process is not None and server.process.wait(timeout=60) == 0
    except subprocess.TimeoutExpired:
        stopped = False
    ok = bool(result.get("page") and result.get("valid") and result.get("webgl") and stopped)
    print(
        f"window: {'opened' if result.get('page') else 'FAILED'} (WebView2 {version})\n"
        f"web release: {result.get('release') or 'none'}"
        f"{'' if result.get('valid') else ' (not valid)'}\n"
        f"3D view (WebGL): {result.get('webgl') or 'NOT AVAILABLE'}\n"
        f"server stopped after the window closed: {'yes' if stopped else 'NO'}",
        flush=True,
    )
    for path in (serve.window_lock_path(port), *([server.log] if ok else [])):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
    if ok:
        print("Abaqus-Lite window check: OK", flush=True)
    else:
        print("\n".join(server.output(40)) + f"\nlog: {server.log}", flush=True)
    for _ in range(10):  # WebView2's own processes let go of their files a moment later.
        shutil.rmtree(temporary, ignore_errors=True)
        if not os.path.isdir(temporary):
            break
        time.sleep(0.5)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
