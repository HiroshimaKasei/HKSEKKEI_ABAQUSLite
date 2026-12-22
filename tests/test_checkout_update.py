"""Exercise the desktop updater against a real upstream without network access."""

import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys

import pytest

from scripts import checkout_update
from scripts.checkout_update import check, update


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


@pytest.fixture
def checkouts(tmp_path):
    remote = tmp_path / "upstream.git"
    author, desktop = tmp_path / "author", tmp_path / "Abaqus Lite"
    subprocess.run(["git", "init", "--bare", "--initial-branch=main", str(remote)], check=True)
    git(tmp_path, "clone", str(remote), str(author))
    git(author, "config", "user.name", "Updater test")
    git(author, "config", "user.email", "test@example.invalid")
    (author / "version").write_text("one")
    git(author, "add", "version")
    git(author, "commit", "-m", "First release")
    git(author, "push", "-u", "origin", "main")
    git(tmp_path, "clone", str(remote), str(desktop))
    (author / "version").write_text("two")
    git(author, "commit", "-am", "Second release")
    git(author, "push")
    return author, desktop


def test_fast_forward_after_busy_session_keeps_local_files(checkouts):
    author, desktop = checkouts
    local = desktop / "my setup.aqmodel"
    local.write_bytes(b"local file")
    assert update(desktop, lambda: False) == []
    assert (desktop / "version").read_text() == "one"
    assert git(desktop, "rev-parse", "@{upstream}") == git(author, "rev-parse", "HEAD")
    assert update(desktop, lambda: True) == ["version"]
    assert (desktop / "version").read_text() == "two"
    assert local.read_bytes() == b"local file"
    assert update(desktop, lambda: pytest.fail("already current")) == []


def test_conflicts_and_diverged_commits_stay_local(checkouts):
    _, desktop = checkouts
    original = git(desktop, "rev-parse", "HEAD")
    (desktop / "version").write_text("local edit")
    assert update(desktop, lambda: pytest.fail("would overwrite local edits")) == []
    assert git(desktop, "rev-parse", "HEAD") == original
    assert (desktop / "version").read_text() == "local edit"
    git(desktop, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "commit", "-am", "Local branch commit")
    assert update(desktop, lambda: pytest.fail("diverged history")) == []
    assert (desktop / "version").read_text() == "local edit"


def test_unavailable_remote_keeps_local_version(checkouts, tmp_path):
    _, desktop = checkouts
    git(desktop, "remote", "set-url", "origin", str(tmp_path / "absent.git"))
    assert update(desktop, lambda: pytest.fail("offline")) == []
    assert (desktop / "version").read_text() == "one"


@pytest.mark.skipif(os.name != "nt", reason="Windows launcher entry point")
def test_windows_launcher_executes_the_fetched_version(checkouts, tmp_path):
    author, desktop = checkouts
    root = Path(__file__).resolve().parents[1]
    sources = [
        "start-abaqus-qol.cmd", "scripts/serve.py", "scripts/checkout_update.py",
        "services/store.py", "services/activity.py", "services/ownership.py",
    ]
    for name in sources:
        destination = author / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, destination)
    git(author, "add", ".")
    git(author, "commit", "-m", "Install the desktop launcher")
    git(author, "push")
    git(desktop, "pull", "--ff-only")
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(desktop / ".venv")], check=True)

    # The next upstream version records its invocation instead of starting a test API.
    (author / "scripts/serve.py").write_text(
        'import json,sys\nfrom pathlib import Path\n'
        'Path("started.json").write_text(json.dumps(sys.argv[1:]))\n'
    )
    (author / "apps/web").mkdir(parents=True)
    (author / "apps/web/package-lock.json").write_text("{}")
    (author / "requirements.lock.txt").touch()
    git(author, "add", ".")
    git(author, "commit", "-m", "Upgrade the application")
    git(author, "push")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = str(probe.getsockname()[1])
    args = ["--no-browser", "--port", port]
    result = subprocess.run(
        [os.environ["COMSPEC"], "/d", "/c", ".\\start-abaqus-qol.cmd", "--update", *args],
        cwd=desktop, env={**os.environ, "SEAL_DATA": str(tmp_path / "userdata"), "PYTHONUTF8": "1"},
        capture_output=True, timeout=30,
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert git(desktop, "rev-parse", "HEAD") == git(author, "rev-parse", "HEAD")
    assert json.loads((desktop / "started.json").read_text()) == [*args, "--rebuild"]
    assert (desktop / ".local/refresh-python-dependencies").exists()
    assert (desktop / ".local/refresh-web-dependencies").exists()


def state(desktop):
    from scripts.checkout_update import read

    return read(desktop)


def publish(author, title, **files):
    for name, text in files.items():
        path = author / name.replace("__", "/")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(author, "add", "-f", ".")
    git(author, "commit", "-m", title)
    git(author, "push")


def test_a_leftover_file_does_not_stop_the_update(checkouts):
    """Copied practice drawings were ignored by Git until a version added them itself."""
    author, desktop = checkouts
    (desktop / ".git/info/exclude").write_text("examples/\n.local/\n")
    (desktop / "examples").mkdir()
    (desktop / "examples/same").write_text("published")
    (desktop / "examples/mine").write_text("my own content")
    publish(author, "Third release", examples__same="published", examples__mine="published too")
    assert check(desktop)["state"] == "available"
    assert (desktop / "examples/mine").read_text() == "my own content"
    assert set(update(desktop, lambda: True)) == {"version", "examples/same", "examples/mine"}
    assert (desktop / "examples/mine").read_text() == "published too"
    kept = [path for path in (desktop / ".local/replaced").rglob("*") if path.is_file()]
    assert [(path.name, path.read_text()) for path in kept] == [("mine", "my own content")]
    assert git(desktop, "status", "--short") == ""


def test_an_interrupted_update_is_finished_by_the_next_start(checkouts):
    """Git can stop halfway: new files on disk, the old version checked out."""
    author, desktop = checkouts
    publish(author, "Third release", other="new file", more="x")
    git(desktop, "fetch")
    (desktop / "version").write_text("two")  # The published content of the newer version.
    (desktop / "other").write_text("new file")
    publish(author, "Fourth release", version="four")
    assert check(desktop)["state"] == "available"
    assert update(desktop, lambda: True)
    assert ((desktop / "version").read_text(), (desktop / "other").read_text()) == ("four", "new file")
    (author / "version").unlink()
    publish(author, "Fifth release", other="newer")
    (desktop / "other").unlink()  # A missing file holds nothing to protect.
    assert set(update(desktop, lambda: True)) == {"version", "other"}
    assert not (desktop / "version").exists() and (desktop / "other").read_text() == "newer"


def test_a_failed_install_is_undone_and_stays_visible(checkouts, monkeypatch):
    author, desktop = checkouts
    publish(author, "Third release", added="new", replaced="new")
    (desktop / ".git/info/exclude").write_text("replaced\n.local/\n")
    (desktop / "replaced").write_text("mine")
    before = git(desktop, "rev-parse", "HEAD")
    original = checkout_update.runner

    def breaking(root, interactive=False):
        run = original(root, interactive)

        def step(*args, **more):
            if args[0] == "merge":
                (desktop / "version").write_text("two")
                (desktop / "added").write_text("new")
                raise subprocess.CalledProcessError(1, "git", stderr="error: unable to unlink old 'version': Invalid argument")
            return run(*args, **more)

        return step

    monkeypatch.setattr(checkout_update, "runner", breaking)
    assert update(desktop, lambda: True) == []
    assert git(desktop, "rev-parse", "HEAD") == before and git(desktop, "status", "--short") == ""
    assert (desktop / "version").read_text() == "one" and not (desktop / "added").exists()
    assert (desktop / "replaced").read_text() == "mine" and not list((desktop / ".local/replaced").rglob("*/*"))
    failed = state(desktop)["install"]
    assert failed["state"] == "install_failed" and "unable to unlink" in failed["detail"]
    # A later look at GitHub finds the same version and must not hide the reason.
    assert check(desktop)["install"] == failed
    publish(author, "Fourth release", version="four")
    assert "install" not in check(desktop)


@pytest.mark.skipif(os.name != "nt", reason="Windows file sharing")
def test_a_file_in_use_is_named_before_anything_changes(checkouts, monkeypatch):
    import ctypes
    from ctypes import wintypes

    _, desktop = checkouts
    monkeypatch.setattr(checkout_update, "IN_USE_SECONDS", 0.3)
    kernel = ctypes.WinDLL("kernel32")
    kernel.CreateFileW.restype = wintypes.HANDLE
    handle = kernel.CreateFileW(str(desktop / "version"), 0x80000000, 1, None, 3, 0, None)
    try:
        assert update(desktop, lambda: True) == []
        assert state(desktop)["install"]["state"] == "in_use" and state(desktop)["install"]["files"] == ["version"]
        assert git(desktop, "status", "--short", "--", "version") == ""
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))
    assert update(desktop, lambda: True) == ["version"]


def test_a_version_that_was_already_downloaded_installs_offline(checkouts, tmp_path):
    _, desktop = checkouts
    assert check(desktop)["state"] == "available"
    git(desktop, "remote", "set-url", "origin", str(tmp_path / "absent.git"))
    assert update(desktop, lambda: True) == ["version"]
    assert update(desktop, lambda: pytest.fail("nothing downloaded")) == []
    assert state(desktop)["state"] == "failed"


def test_changed_file_times_are_not_edits(checkouts):
    _, desktop = checkouts
    os.utime(desktop / "version", (1_700_000_000, 1_700_000_000))
    assert check(desktop)["state"] == "available"
    assert update(desktop, lambda: True) == ["version"]


def test_a_server_that_could_not_be_closed_is_reported(checkouts):
    _, desktop = checkouts
    assert update(desktop, lambda: {"state": "still_running", "detail": "PID 7"}) == []
    assert state(desktop)["install"]["state"] == "still_running" and state(desktop)["install"]["detail"] == "PID 7"
    assert update(desktop, lambda: {"state": "busy", "detail": "A run"}) == []
    assert state(desktop)["state"] == "available" and "install" not in state(desktop)


def test_every_outcome_is_kept_for_the_main_page(checkouts, tmp_path, monkeypatch):
    from scripts import checkout_update

    author, desktop = checkouts
    found = checkout_update.check(desktop)
    assert found["state"] == "available" and found["latest"]["title"] == "Second release"
    assert (found["latest"]["number"], found["latest"]["commit"]) == (2, git(author, "rev-parse", "--short", "HEAD"))
    assert (desktop / "version").read_text() == "one"  # Only looked.
    update(desktop, lambda: False)
    assert state(desktop)["state"] == "available" and "install" not in state(desktop)
    (desktop / "version").write_text("edited here")
    update(desktop, lambda: True)
    assert (state(desktop)["state"], state(desktop)["files"]) == ("local_changes", ["version"])
    git(desktop, "checkout", "version")
    update(desktop, lambda: True)
    assert state(desktop)["state"] == "updated"
    assert checkout_update.check(desktop)["state"] == "current"
    git(desktop, "-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "--allow-empty", "-m", "Ahead")
    assert checkout_update.check(desktop)["state"] == "current"
    git(desktop, "branch", "--unset-upstream")
    assert checkout_update.check(desktop)["state"] == "no_upstream"
    monkeypatch.setattr(checkout_update, "find_git", lambda: None)
    assert update(desktop, lambda: True) == [] and state(desktop)["state"] == "no_git"
    (tmp_path / "copy").mkdir()
    assert checkout_update.check(tmp_path / "copy")["state"] == "not_cloned"


@pytest.mark.parametrize("message, expected", [
    ("fatal: Cannot prompt because user interactivity has been disabled.\nfatal: could not read Username for 'https://github.com'", "sign_in"),
    ("remote: Repository not found.\nfatal: repository 'https://github.com/a/b.git/' not found", "sign_in"),
    ("fatal: unable to access 'https://github.com/a/b.git/': The requested URL returned error: 403", "sign_in"),
    ("fatal: unable to access 'https://github.com/a/b.git/': Could not resolve host: github.com", "offline"),
    ("fatal: unable to access 'https://user:secret@github.com/a/b.git/': SSL certificate problem", "offline"),
    ("fatal: bad object refs/heads/main", "failed"),
])
def test_git_messages_become_reasons_without_credentials(message, expected):
    from scripts.checkout_update import reason

    found, detail = reason(subprocess.CalledProcessError(128, "git", stderr=message))
    assert found == expected and "secret" not in detail


@pytest.mark.skipif(os.name != "nt", reason="Windows folders")
def test_git_is_found_outside_path_and_inside_github_desktop(tmp_path, monkeypatch):
    from scripts import checkout_update

    for name in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        monkeypatch.setenv(name, str(tmp_path / "none"))
    monkeypatch.setenv("PATH", "")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert checkout_update.find_git() is None
    desktop = tmp_path / "GitHubDesktop/app-3.3.12/resources/app/git/cmd/git.exe"
    own = tmp_path / "Programs/Git/cmd/git.exe"
    for path in (desktop, own):
        path.parent.mkdir(parents=True)
        path.touch()
        assert Path(checkout_update.find_git()) == path


def test_the_app_reports_its_version(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("SEAL_DATA", str(tmp_path))
    monkeypatch.setenv("ABAQUS_QOL_BROWSER_SEED", "1")  # No network in tests.
    from services import version
    from services.api.main import GIT, app

    monkeypatch.setattr(version.checkout_update, "read", lambda root: {"state": "sign_in", "checked": 1.0})
    api = TestClient(app, base_url="http://127.0.0.1")
    body = api.get("/api/version").json()
    assert body["commit"] == GIT and body["update"]["state"] == "sign_in" and "@" not in body["repository"]
    assert api.post("/api/version/check", json={}).json() == body
    monkeypatch.setattr(version, "head", lambda: "fffffff")
    assert api.get("/api/version").json()["update"]["state"] == ("restart" if GIT else "sign_in")


def test_the_main_page_says_what_holds_a_newer_version_back(tmp_path, monkeypatch):
    from services import version

    monkeypatch.setenv("SEAL_DATA", str(tmp_path))
    found = {"state": "available", "checked": 1.0, "latest": {"commit": "def5678"},
             "install": {"commit": "def5678", "state": "in_use", "detail": "", "files": ["README.md"]}}
    monkeypatch.setattr(version.checkout_update, "read", lambda root: json.loads(json.dumps(found)))
    monkeypatch.setattr(version, "_facts", lambda commit: {})
    monkeypatch.setattr(version, "head", lambda: "abc1234")
    monkeypatch.setattr(version, "unfinished", lambda: [])
    update_ = version.current("abc1234")["update"]
    assert (update_["state"], update_["files"]) == ("in_use", ["README.md"]) and "install" not in update_
    monkeypatch.setattr(version, "unfinished", lambda: [{"name": "Run 1", "status": "Waiting for license"}])
    assert version.current("abc1234")["update"]["state"] == "busy"
    assert version.current("def5678")["update"]["state"] == "restart"
