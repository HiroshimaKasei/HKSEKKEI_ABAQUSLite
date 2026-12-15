"""The desktop window, the server behind it and the Windows installer.

Everything here runs without opening a window, except the opt-in check at the end.
"""

import asyncio
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
from types import ModuleType, SimpleNamespace

import pytest

pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows desktop window")

ROOT = Path(__file__).resolve().parents[1]
INSTALL = ROOT / "scripts" / "windows" / "install.ps1"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    module = load("desktop")
    monkeypatch.setattr(module, "STATE", tmp_path / ".local")
    monkeypatch.setattr(module.serve, "ROOT", tmp_path)
    (tmp_path / ".local").mkdir()
    return module


@pytest.fixture
def serve(desktop):
    return desktop.serve


# --- the server behind the window ----------------------------------------------------


def run_watch(serve, monkeypatch, opened, jobs, seconds=0.4, last=0.0):
    """Whether the watcher stops the server within ``seconds``."""
    monkeypatch.setattr(serve, "window_open", lambda port: opened)
    monkeypatch.setattr(serve, "active_jobs", lambda port: jobs)
    server = SimpleNamespace(should_exit=False)
    activity = SimpleNamespace(last=last)
    thread = threading.Thread(
        target=serve.stop_after_window, args=(server, activity, 8899, 60, 0.02), daemon=True
    )
    thread.start()
    thread.join(seconds)
    stopped = server.should_exit
    server.should_exit = True
    thread.join(2)
    return stopped


def test_server_stops_only_when_the_window_is_closed_and_nothing_is_active(serve, monkeypatch):
    assert run_watch(serve, monkeypatch, opened=False, jobs=[], last=time.monotonic() - 61)
    old = time.monotonic() - 61
    assert not run_watch(serve, monkeypatch, opened=True, jobs=[], last=old)
    assert not run_watch(serve, monkeypatch, opened=False, jobs=[{"name": "Closing"}], last=old)
    # An unreadable job list is not evidence of an idle server.
    assert not run_watch(serve, monkeypatch, opened=False, jobs=None, last=old)
    # A browser tab still uses it.
    assert not run_watch(serve, monkeypatch, opened=False, jobs=[], last=time.monotonic())


def test_one_idle_reading_is_not_enough(serve, monkeypatch):
    readings = iter([[], [{"name": "just queued"}]])
    monkeypatch.setattr(serve, "window_open", lambda port: False)
    server = SimpleNamespace(should_exit=False)

    def active(port):
        try:
            return next(readings)
        except StopIteration:
            server.should_exit = True  # End the watch from outside.
            return [{"name": "just queued"}]

    monkeypatch.setattr(serve, "active_jobs", active)
    messages = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: messages.append(a))
    serve.stop_after_window(server, SimpleNamespace(last=time.monotonic() - 9), 8899, 0, 0.01)
    assert messages == []


def test_page_requests_count_as_activity_and_launcher_checks_do_not(serve):
    async def app(scope, receive, send):
        return None

    activity = serve.PageActivity(app)
    activity.last = 0
    call = lambda agent: asyncio.run(  # noqa: E731
        activity({"type": "http", "headers": [(b"user-agent", agent)]}, None, None)
    )
    call(b"Python-urllib/3.11")
    assert activity.last == 0
    call(b"Mozilla/5.0")
    assert activity.last > 0


def test_window_lock_is_seen_by_the_server(desktop, serve):
    assert serve.window_open(8899) is False
    lock = desktop.take_window_lock(8899)
    assert lock is not None and serve.window_open(8899) is True
    # Byte-range locks belong to the file handle, so a second window is refused too.
    assert desktop.take_window_lock(8899, seconds=0.2) is None
    assert serve.window_open(8898) is False
    lock.release()
    assert serve.window_open(8899) is False


@pytest.mark.parametrize(
    ("live", "opened", "idle", "code", "text"),
    [
        (None, False, True, 0, "nothing is serving"),
        ({"pid": 1}, True, True, 1, "window is open"),
        ({"pid": 1}, False, False, 1, "was kept"),
        ({"pid": 1}, False, True, 0, "was stopped"),
    ],
)
def test_stop_respects_the_window_and_running_jobs(serve, monkeypatch, capsys, live, opened, idle, code, text):
    monkeypatch.setattr(serve, "in_project_venv", lambda: True)
    monkeypatch.setattr(serve, "health", lambda port, timeout=1.0: live)
    monkeypatch.setattr(serve, "window_open", lambda port: opened)
    monkeypatch.setattr(serve, "quiesce_workbench", lambda port: idle)
    monkeypatch.setattr(serve, "ensure_dependencies", lambda: pytest.fail("--stop installs nothing"))
    assert serve.main(["--stop"]) == code
    assert text in capsys.readouterr().out


def test_window_start_serves_without_a_browser_and_waits_for_the_old_server(serve, monkeypatch):
    calls = []
    monkeypatch.setattr(serve, "in_project_venv", lambda: True)
    monkeypatch.setattr(serve, "ensure_dependencies", lambda: None)
    monkeypatch.setattr(serve, "ensure_web", lambda rebuild=False: None)
    monkeypatch.setattr(serve, "health", lambda port, timeout=1.0: None)
    monkeypatch.setattr(serve, "port_available", lambda port: True)
    monkeypatch.setattr(serve, "wait_for_previous_server", lambda port: calls.append("waited"))
    monkeypatch.setattr(serve, "serve", lambda port, **kwargs: calls.append((port, kwargs)))
    assert serve.main(["--port", "8899", "--window", "--window-grace", "5"]) == 0
    assert calls == ["waited", (8899, {"browser": False, "window_grace": 5.0})]
    calls.clear()
    # The ordinary browser start is unchanged.
    assert serve.main(["--port", "8899"]) == 0
    assert calls == [(8899, {"browser": True})]


# --- Python and Node.js ----------------------------------------------------------------


@pytest.fixture
def web(serve, tmp_path, monkeypatch):
    folder = tmp_path / "web"
    (folder / "src").mkdir(parents=True)
    (folder / "src" / "main.tsx").write_text("source")
    monkeypatch.setattr(serve, "WEB", folder)
    monkeypatch.setattr(serve, "LOCAL_NODE", tmp_path / ".local" / "node")
    monkeypatch.setattr(serve.shutil, "which", lambda name: None)
    return folder


def test_a_current_build_needs_no_node(serve, web):
    (web / "dist").mkdir()
    (web / "dist" / "index.html").write_text("built")
    serve.ensure_web()


def test_a_missing_build_without_node_names_the_installer(serve, web):
    with pytest.raises(SystemExit, match="install-abaqus-lite.cmd"):
        serve.ensure_web()


def test_the_private_node_is_used_first(serve, web, monkeypatch):
    serve.LOCAL_NODE.mkdir(parents=True)
    npm = serve.LOCAL_NODE / "npm.cmd"
    npm.write_text("")
    monkeypatch.setenv("PATH", "C:\\Windows")
    monkeypatch.setattr(serve.shutil, "which", lambda name: "C:\\other\\npm.cmd")
    (web / "package-lock.json").write_text("{}")
    commands = []
    monkeypatch.setattr(serve, "run", lambda command, **kwargs: commands.append(command))
    serve.ensure_web()
    assert commands == [[str(npm), "ci"], [str(npm), "run", "build"]]
    assert os.environ["PATH"].startswith(str(serve.LOCAL_NODE) + os.pathsep)


def test_an_unsupported_python_is_refused_before_a_venv_is_made(serve, monkeypatch):
    monkeypatch.delenv("ABAQUS_QOL_BOOTSTRAP", raising=False)
    monkeypatch.setattr(serve.sys, "version_info", (3, 14, 0))
    monkeypatch.setattr(serve, "run", lambda *a, **k: pytest.fail("no environment for 3.14"))
    with pytest.raises(SystemExit, match="install-abaqus-lite.cmd"):
        serve.reexec_inside_venv()


# --- the window process ------------------------------------------------------------------


class Process:
    def __init__(self, code):
        self.code = code

    def poll(self):
        return self.code


def connect(desktop, monkeypatch, codes, healths):
    """Run ``wait_ready`` against scripted exit codes and health answers."""
    server = desktop.Server(8899)
    starts = []

    def start():
        server.process = Process(codes[min(len(starts), len(codes) - 1)])
        starts.append(1)

    monkeypatch.setattr(server, "start", start)
    answers = iter(healths)
    monkeypatch.setattr(desktop.serve, "health", lambda port, timeout=1.0: next(answers, healths[-1]))
    reports = []
    stopped = SimpleNamespace(is_set=lambda: len(reports) > 20, wait=lambda seconds: None)
    ready = server.wait_ready(lambda state, lines: reports.append(state), stopped)
    return ready, reports, len(starts)


def test_window_waits_while_an_older_server_is_replaced(desktop, monkeypatch):
    old, new = {"started": time.time() - 900}, {"started": time.time() + 1}
    ready, reports, starts = connect(desktop, monkeypatch, [None], [old, old, None, new])
    assert ready and starts == 1 and reports == ["running"] * 3


def test_window_uses_the_running_server_that_serve_kept(desktop, monkeypatch):
    ready, _, starts = connect(desktop, monkeypatch, [0], [{"started": time.time() - 900}])
    assert ready and starts == 1


def test_window_shows_a_failed_start(desktop, monkeypatch):
    ready, reports, starts = connect(desktop, monkeypatch, [3], [None])
    assert not ready and reports == ["failed"] and starts == 1


def test_server_start_is_hidden_logged_and_updates_once(desktop, monkeypatch):
    calls = []
    monkeypatch.setattr(desktop.subprocess, "Popen", lambda command, **kw: calls.append((command, kw)))
    for number in range(desktop.KEEP_LOGS + 3):
        path = desktop.STATE / "logs" / f"server-old-{number}.log"
        path.parent.mkdir(exist_ok=True)
        path.write_text("old")
    server = desktop.Server(8899, update=True, environment={"SEAL_DATA": "X"})
    server.start()
    server.start()
    first, second = calls
    assert first[0][1:] == [str(ROOT / "scripts" / "serve.py"), "--window", "--port", "8899", "--update"]
    assert "--update" not in second[0]
    assert first[1]["creationflags"] & subprocess.CREATE_NO_WINDOW
    assert first[1]["env"]["SEAL_DATA"] == "X"
    assert first[1]["stdout"].name.startswith(str(desktop.STATE / "logs"))
    assert len(list((desktop.STATE / "logs").glob("server-*.log"))) <= desktop.KEEP_LOGS + 1


def test_close_question_names_jobs_in_both_languages(desktop):
    assert desktop.close_question("ja", False, []) == ""
    assert desktop.close_question("en", None, None) == ""
    jobs = [{"name": f"Run {number}"} for number in range(5)]
    text = desktop.close_question("en", True, jobs)
    assert "5 job(s)" in text and "Run 2, …" in text and "Run 3" not in text
    assert "continue" in text and "saved" in text
    assert "ウィンドウを閉じても処理は続きます" in desktop.close_question("ja", False, jobs)
    assert set(desktop.TEXT["ja"]) == set(desktop.TEXT["en"])
    for key, value in desktop.TEXT["ja"].items():
        assert set(re.findall(r"{\w+}", value)) == set(re.findall(r"{\w+}", desktop.TEXT["en"][key]))


def test_only_this_server_opens_inside_the_app(desktop):
    assert desktop.is_local("http://127.0.0.1:8765/api/jobs/1/artifacts/analysis.inp", 8765)
    assert not desktop.is_local("http://127.0.0.1:9999/", 8765)
    assert not desktop.is_local("https://example.com/", 8765)
    assert not desktop.is_local("http://127.0.0.1:bad/", 8765)


def test_a_reused_window_handle_is_not_focused(desktop):
    assert desktop.focus_open_window(8899) is False
    handle = desktop.ctypes.windll.user32.GetDesktopWindow()
    desktop.record_path(8899).write_text(json.dumps({"hwnd": handle, "pid": os.getpid()}))
    assert desktop.focus_open_window(8899) is False


class Event:
    def __init__(self):
        self.handlers = []

    def __iadd__(self, handler):
        self.handlers.append(handler)
        return self

    def wait(self, seconds=None):
        return True


class Window:
    def __init__(self):
        self.events = SimpleNamespace(shown=Event(), closing=Event(), closed=Event())
        self.native = SimpleNamespace(Handle=0)
        self.destroyed = threading.Event()
        self.page = {"dirty": False, "language": "ja"}

    def evaluate_js(self, code):
        return self.page if "beforeunload" in code else None

    def destroy(self):
        self.destroyed.set()


@pytest.fixture
def opened(desktop, monkeypatch):
    """A DesktopWindow on a recording stand-in for pywebview."""
    fake = ModuleType("webview")
    fake.settings = {"ALLOW_DOWNLOADS": False}
    fake.windows, fake.created = [], []

    def create_window(*args, **kwargs):
        fake.created.append((args, kwargs))
        fake.windows.append(Window())
        return fake.windows[-1]

    fake.create_window = create_window
    window = desktop.DesktopWindow(fake, 8899, desktop.Server(8899), "en")
    window.ready.set()
    monkeypatch.setattr(desktop.serve, "active_jobs", lambda port: [])
    return SimpleNamespace(app=window, fake=fake, desktop=desktop)


def test_the_window_is_resizable_and_not_full_screen(opened):
    (title,), options = opened.fake.created[0]
    assert title == "Abaqus-Lite (8899)" and opened.desktop.window_title(8765) == "Abaqus-Lite"
    assert options["resizable"] is True and options["fullscreen"] is False
    assert not options.get("frameless") and not options.get("maximized")
    assert options["text_select"] is True
    assert "__LANG__" not in options["html"] and 'lang="en"' in options["html"]


def test_an_idle_window_closes_without_a_question(opened):
    opened.app.ask = lambda question: pytest.fail(question)
    assert opened.app.on_closing() is False  # Decided outside the GUI thread.
    assert opened.app.window.destroyed.wait(5)
    assert opened.app.on_closing() is None


def test_a_running_job_is_named_and_cancel_keeps_the_window(opened, monkeypatch):
    monkeypatch.setattr(opened.desktop.serve, "active_jobs", lambda port: [{"name": "Closing"}])
    asked = []
    opened.app.ask = lambda question: asked.append(question) or False
    opened.app.asking.acquire()
    opened.app.confirm_close()
    assert "Closing" in asked[0] and "処理は続きます" in asked[0]  # The page's language.
    assert not opened.app.window.destroyed.is_set() and not opened.app.confirmed


def test_local_tabs_open_as_windows_and_other_links_in_the_browser(opened, monkeypatch):
    external = []
    monkeypatch.setattr(opened.desktop.webbrowser, "open", external.append)
    opened.app.open_tab("http://127.0.0.1:8899/api/jobs/1/artifacts/analysis.inp")
    assert opened.fake.created[-1][0][0] == "analysis.inp - Abaqus-Lite" and external == []
    opened.app.open_tab("https://example.com/")
    opened.app.open_tab("file:///C:/Windows/win.ini")
    assert external == ["https://example.com/"] and len(opened.fake.created) == 2


def test_downloads_are_allowed_and_the_profile_is_kept(desktop, monkeypatch):
    fake = ModuleType("webview")
    fake.settings = {"ALLOW_DOWNLOADS": False}
    fake.windows = []
    fake.create_window = lambda *a, **k: Window()
    started = []
    fake.start = lambda **kwargs: started.append(kwargs)
    monkeypatch.setitem(sys.modules, "webview", fake)
    monkeypatch.setattr(desktop, "webview2_version", lambda: "158.0")
    monkeypatch.setattr(desktop, "adapt_webview", lambda app: None)
    monkeypatch.setattr(desktop.DesktopWindow, "connect", lambda self: None)
    assert desktop.main(["--port", "8899"]) == 0
    assert fake.settings["ALLOW_DOWNLOADS"] is True
    assert started[0]["private_mode"] is False and started[0]["gui"] == "edgechromium"
    assert started[0]["storage_path"] == str(desktop.STATE / "webview-8899")
    assert Path(started[0]["icon"]).is_file()
    assert desktop.serve.window_open(8899) is False


def test_missing_webview2_names_the_installer(desktop, monkeypatch):
    monkeypatch.setitem(sys.modules, "webview", ModuleType("webview"))
    monkeypatch.setattr(desktop, "webview2_version", lambda: "")
    shown = []
    monkeypatch.setattr(desktop, "message", shown.append)
    assert desktop.main(["--port", "8899"]) == 1
    assert "WebView2" in shown[0] and "install-abaqus-lite.cmd" in shown[0]


def test_the_adapted_pywebview_hooks_exist():
    """desktop.adapt_webview replaces these methods of the pinned pywebview."""
    edge = pytest.importorskip("webview.platforms.edgechromium").EdgeChrome
    assert callable(edge.on_webview_ready) and callable(edge.on_new_window_request)


# --- installer and shortcut launcher ---------------------------------------------------------


def powershell(*arguments, **kwargs):
    return subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", *arguments],
        capture_output=True, timeout=120, **kwargs,
    )


def test_installer_is_valid_windows_powershell():
    # Without the BOM, Windows PowerShell 5.1 reads the Japanese text as cp932.
    assert INSTALL.read_bytes().startswith(b"\xef\xbb\xbf")
    command = (
        "$e=$null; [void][Management.Automation.Language.Parser]::ParseFile("
        f"'{INSTALL}',[ref]$null,[ref]$e); $e | ForEach-Object {{ \"$_\" }}; exit $e.Count"
    )
    result = powershell("-Command", command)
    assert result.returncode == 0, result.stdout


def test_installer_entry_and_pins():
    entry = (ROOT / "install-abaqus-lite.cmd").read_bytes()
    entry.decode("ascii")
    assert b"\r\n" in entry and rb"scripts\windows\install.ps1" in entry
    script = INSTALL.read_text(encoding="utf-8-sig")
    for name in ("Python", "Node"):
        version = re.search(rf"\${name}Version = '([\d.]+)'", script)[1]
        assert version in re.search(rf"\${name}Url = '(https://[^']+)'", script)[1]
        assert re.search(rf"\${name}Sha256 = '[0-9a-f]{{64}}'", script)
    locked = (ROOT / "requirements.lock.txt").read_text().splitlines()
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        if line and not line.startswith("-"):
            assert line in locked


def test_browser_start_without_python_names_the_installer():
    text = (ROOT / "start-abaqus-qol.cmd").read_text(encoding="ascii")
    assert "echo Double-click install-abaqus-lite.cmd" in text


def test_installer_stops_with_a_clear_message(tmp_path):
    """A bad -Python is refused before anything is downloaded."""
    if load("serve").health(8765):
        pytest.skip("a workbench is running on the default port")
    target = tmp_path / "scripts" / "windows"
    target.mkdir(parents=True)
    shutil.copy(INSTALL, target)
    result = powershell(
        "-File", str(target / "install.ps1"), "-NoShortcut", "-NoCheck", "-Language", "en",
        "-Python", str(tmp_path / "none.exe"),
    )
    output = result.stdout.decode("utf-8", errors="replace")
    assert result.returncode == 1, output
    assert "This Python cannot be used" in output and "run this file again" in output
    assert not (tmp_path / ".venv").exists()


def test_shortcut_launcher_builds_and_starts_the_window(tmp_path):
    """Abaqus-Lite.exe runs desktop.py with the folder's own pythonw."""
    (tmp_path / "scripts" / "windows").mkdir(parents=True)
    for name in ("create-abaqus-lite-shortcut.cmd", "scripts/windows/AbaqusLite.cs",
                 "scripts/windows/Abaqus-Lite.ico"):
        shutil.copy(ROOT / name, tmp_path / name)
    (tmp_path / "scripts" / "desktop.py").write_text(
        "import sys, pathlib\n"
        "path = pathlib.Path(__file__).parents[1] / 'started.txt'\n"
        "path.with_suffix('.tmp').write_text(' '.join(sys.argv[1:]) + '|')\n"
        "path.with_suffix('.tmp').replace(path)\n"
    )
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(tmp_path / ".venv")], check=True)
    built = subprocess.run(
        [os.environ["COMSPEC"], "/d", "/c", ".\\create-abaqus-lite-shortcut.cmd", "--build-only"],
        cwd=tmp_path, capture_output=True, timeout=60,
    )
    assert built.returncode == 0, built.stdout
    for arguments, expected in (([], "--update|"), (["--no-update"], "|")):
        subprocess.run([str(tmp_path / "Abaqus-Lite.exe"), *arguments], check=True, timeout=30)
        started = tmp_path / "started.txt"
        for _ in range(100):
            if started.is_file():
                break
            time.sleep(0.1)
        assert started.read_text() == expected
        started.unlink()


@pytest.mark.skipif(
    os.environ.get("ABAQUS_QOL_WINDOW_TEST") != "1",
    reason="set ABAQUS_QOL_WINDOW_TEST=1 to open the real window",
)
def test_real_window_opens_shows_the_page_and_closes():
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "desktop.py"), "--check"],
        capture_output=True, text=True, errors="replace", timeout=400,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "window check: OK" in result.stdout
