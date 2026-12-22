"""Fast-forward an installed workbench from the checked-out branch's configured upstream.

Every check leaves its outcome in ``.local/update.json``. The main page shows it, so a
PC that cannot update says why instead of quietly staying on its old version.

``python scripts/checkout_update.py`` installs the newest version of its own folder once.
A PC whose older updater is stuck can run a freshly downloaded copy of this file.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

STATUS = Path(".local") / "update.json"
# Files that stood where an update adds its own are kept here.
REPLACED = Path(".local") / "replaced"
IN_USE_SECONDS = 5.0


class Refused(Exception):
    """An expected outcome; ``state`` is translated by the browser."""

    def __init__(self, state, detail="", **more):
        super().__init__(detail)
        self.state, self.detail, self.more = state, detail, more


def find_git():
    """Git on PATH, then the usual places, then the copy inside GitHub Desktop.

    A program started from the desktop keeps the PATH of the Windows sign-in, and
    GitHub Desktop never puts its Git there.
    """
    found = shutil.which("git")
    if found or os.name != "nt":
        return found
    folders = [(name, r"Git\cmd\git.exe") for name in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)")]
    folders.append(("LOCALAPPDATA", r"Programs\Git\cmd\git.exe"))
    for variable, rest in folders:
        base = os.environ.get(variable)
        if base and (Path(base) / rest).is_file():
            return str(Path(base) / rest)
    base = os.environ.get("LOCALAPPDATA")
    desktop = sorted(Path(base).glob(r"GitHubDesktop\app-*\resources\app\git\cmd\git.exe"),
                     key=lambda path: path.stat().st_mtime) if base else []
    return str(desktop[-1]) if desktop else None


def runner(root, interactive=False):
    """A function that runs Git in this checkout and returns its output."""
    git = find_git()
    if not (Path(root) / ".git").exists():
        raise Refused("not_cloned")
    if not git:
        raise Refused("no_git")
    quiet = {} if interactive else {"GCM_INTERACTIVE": "never"}

    def run(*args, timeout=None, data=None):
        # The folder may belong to the administrator who installed it. This trusts only
        # the program's own folder, which is being executed anyway.
        result = subprocess.run(
            [git, "-c", "safe.directory=" + Path(root).resolve().as_posix(), *args],
            cwd=root, capture_output=True, text=True,
            **({"stdin": subprocess.DEVNULL} if data is None else {"input": data}),
            encoding="utf-8", errors="replace", check=True, timeout=timeout,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C", **quiet},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return result.stdout.strip()

    return run


def reason(error):
    """The outcome behind a failed Git command."""
    if isinstance(error, subprocess.TimeoutExpired):
        return "offline", "GitHub did not answer in time."
    detail = re.sub(r"//[^/@\s]+@", "//", (getattr(error, "stderr", "") or str(error)).strip())[-600:]
    for state, words in (
        ("sign_in", "authentication failed|could not read username|could not read password|repository not found"
                    "|cannot prompt|terminal prompts disabled|returned error: 40[13]|permission denied|access denied"),
        ("offline", "could not resolve|failed to connect|unable to access|timed out|connection|ssl|proxy"),
    ):
        if re.search(words, detail, re.I):
            return state, detail
    return "failed", detail


def read(root):
    try:
        found = json.loads((Path(root) / STATUS).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def record(root, state, detail="", **more):
    """Keep the outcome for the main page. Never a reason to stop a start."""
    entry = {"state": state, "detail": detail, "checked": time.time(), **more}
    try:
        path = Path(root) / STATUS
        path.parent.mkdir(exist_ok=True)
        part = path.with_suffix(f".{os.getpid()}.tmp")
        part.write_text(json.dumps(entry), encoding="utf-8")
        part.replace(path)
    except OSError:
        pass
    return entry


def describe(run, commit="HEAD"):
    """Number, short name, time and title of one commit."""
    name, when, title = run("show", "-s", "--format=%h%n%cI%n%s", commit).split("\n", 2)
    number = None if run("rev-parse", "--is-shallow-repository") == "true" else int(run("rev-list", "--count", commit))
    return {"commit": name, "number": number, "date": when, "title": title}


def _fetch(run, timeout, downloaded=False):
    """Download the upstream branch; returns branch, head and target.

    With ``downloaded`` a version that an earlier check already fetched is used when
    GitHub does not answer now.
    """
    try:
        branch = run("symbolic-ref", "--quiet", "--short", "HEAD")
        remote = run("config", "--get", f"branch.{branch}.remote")
    except subprocess.CalledProcessError:
        raise Refused("no_upstream") from None
    print(f"Abaqus-Lite: checking {remote} for updates to {branch}…", flush=True)
    failure = None
    try:
        run("fetch", "--quiet", "--no-recurse-submodules", remote, timeout=timeout)
    except subprocess.SubprocessError as error:
        if not downloaded:
            raise
        failure = error
    try:
        target = run("rev-parse", "--verify", "@{upstream}^{commit}")
    except subprocess.CalledProcessError:
        raise failure or Refused("no_upstream") from None
    head = run("rev-parse", "HEAD")
    if failure and run("rev-list", "--count", f"{head}..{target}") == "0":
        raise failure
    return branch, head, target


class Plan:
    """What an update changes and what stands in its way on this PC."""

    def __init__(self, run, root, head, target):
        self.run, self.root, self.head, self.target = run, Path(root), head, target
        self.inspect()

    def inspect(self):
        run, root = self.run, self.root
        parts = run("diff", "--name-status", "--no-renames", "-z", self.head, self.target).split("\0")
        status = dict(zip(parts[1::2], parts[::2]))
        self.files = list(status)
        changed = set(run("diff", "--name-only", "--no-renames", "-z", "HEAD").split("\0"))
        mine = [name for name in self.files if name in changed]
        # Git ignores some of these, so it would stop only in the middle of the update.
        self.leftovers = [name for name in self.files
                          if status[name] == "A" and name not in changed and os.path.lexists(root / name)]
        present = [name for name in [*mine, *self.leftovers] if (root / name).is_file()]
        found, known = {}, set()
        if present:
            found = dict(zip(present, run("hash-object", "--stdin-paths", data="\n".join(present)).split()))
            raw = run("log", "--format=", "--raw", "--no-abbrev", "--no-renames", "-m", "-z",
                      f"{self.head}..{self.target}")
            known = {(name, blob) for blob, name in
                     re.findall(r":\d+ \d+ [0-9a-f]+ ([0-9a-f]+) \w\0([^\0]+)", raw)}
        self.published = {name for name, blob in found.items() if (name, blob) in known}
        # A missing file, or one that already has a newer published content, is what an
        # interrupted update leaves behind. Everything else was changed here on purpose.
        self.restore = [name for name in mine if status[name] != "A"
                        and (name in self.published or not os.path.lexists(root / name))]
        self.edited = [name for name in mine if name not in self.restore]

    def refuse_edits(self):
        if self.edited:
            raise Refused("local_changes", files=self.edited[:20])

    def put_back(self):
        """Give interrupted files the content of the installed version again."""
        for start in range(0, len(self.restore), 100):
            self.run("--literal-pathspecs", "checkout", "--quiet", "HEAD", "--", *self.restore[start:start + 100])

    def apply(self):
        """Move the checkout to the target, or leave it exactly as it was."""
        busy = in_use(self.root, self.files)
        if busy:
            raise Refused("in_use", files=busy[:20])
        same = [name for name in self.leftovers if name in self.published]
        aside = self.root / REPLACED / f"{time.strftime('%Y%m%d-%H%M%S')}-{self.target[:7]}"
        moved = []
        try:
            self.put_back()
            for name in self.leftovers:
                (aside / name).parent.mkdir(parents=True, exist_ok=True)
                os.replace(self.root / name, aside / name)
                moved.append(name)
            self.run("merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", self.target)
        except (OSError, subprocess.SubprocessError) as error:
            self.undo(aside, moved)
            raise Refused("install_failed", (getattr(error, "stderr", "") or str(error)).strip()[-600:]) from None
        for name in same:
            (aside / name).unlink(missing_ok=True)
        kept = [name for name in moved if name not in same]
        if kept:
            print(f"Abaqus-Lite: {len(kept)} file(s) that stood in the way are kept in {aside}.", flush=True)
        elif moved:
            shutil.rmtree(aside, ignore_errors=True)

    def undo(self, aside, moved):
        """Git leaves the files it had already replaced; take them back."""
        try:
            self.inspect()
            for name in self.leftovers:
                if name in self.published:
                    (self.root / name).unlink()
            self.put_back()
        except (OSError, subprocess.SubprocessError) as error:
            print(f"Abaqus-Lite: the interrupted update could not be undone completely: {error}", flush=True)
        for name in moved:
            if not os.path.lexists(self.root / name):
                (self.root / name).parent.mkdir(parents=True, exist_ok=True)
                os.replace(aside / name, self.root / name)
        if moved and not any(path.is_file() for path in aside.rglob("*")):
            shutil.rmtree(aside, ignore_errors=True)


def in_use(root, files, wait=None):
    """Files that another program keeps open, so Windows would not let Git replace them."""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]

    def held(name):
        # Ask for the right to delete, sharing everything: only a sharing violation matters.
        handle = kernel.CreateFileW(str(Path(root) / name), 0x00010000, 7, None, 3, 0, None)
        if handle != wintypes.HANDLE(-1).value:
            kernel.CloseHandle(handle)
            return False
        return ctypes.get_last_error() == 32

    # The server that was just closed and a virus scanner let go a moment later.
    deadline = time.monotonic() + (IN_USE_SECONDS if wait is None else wait)
    busy = [name for name in files if held(name)]
    while busy and time.monotonic() < deadline:
        time.sleep(0.25)
        busy = [name for name in busy if held(name)]
    return busy


def _ancestor(run, head, target):
    try:
        run("merge-base", "--is-ancestor", head, target)
    except subprocess.CalledProcessError:
        raise Refused("diverged") from None


def check(root, interactive=False):
    """Look for a newer version without changing anything. ``interactive`` may open a GitHub sign-in."""
    try:
        run = runner(root, interactive)
        _, head, target = _fetch(run, 180 if interactive else 25)
        if run("rev-list", "--count", f"{head}..{target}") == "0":
            return record(root, "current")  # Also when this checkout is ahead of the published version.
        latest = describe(run, target)
        _ancestor(run, head, target)
        Plan(run, root, head, target).refuse_edits()
        # A start that could not install this version said why; a later look must not hide it.
        install = read(root).get("install") or {}
        return record(root, "available", latest=latest,
                      **({"install": install} if install.get("commit") == latest["commit"] else {}))
    except Refused as exc:
        return record(root, exc.state, exc.detail, **exc.more)
    except (OSError, subprocess.SubprocessError) as exc:
        return record(root, *reason(exc))


def update(root: Path, ready):
    """Return the changed filenames, or an empty list when launching the local version.

    ``ready`` closes an idle workbench and returns True. Any other answer keeps the
    installed version; a mapping with ``state`` and ``detail`` says why.
    """
    latest = None
    try:
        run = runner(root)
        branch, head, target = _fetch(run, 25, downloaded=True)
        if run("rev-list", "--count", f"{head}..{target}") == "0":
            print("Abaqus-Lite: no new upstream commits.", flush=True)
            record(root, "current")
            return []
        latest = describe(run, target)
        _ancestor(run, head, target)
        # Check for local edits that would block checkout before closing an idle workbench.
        plan = Plan(run, root, head, target)
        plan.refuse_edits()
        answer = ready()
        if answer is not True:
            print("Abaqus-Lite: update downloaded. The current session is still in use.", flush=True)
            why = answer if isinstance(answer, dict) else {}
            if why.get("state") in (None, "busy"):  # The page names the jobs itself.
                record(root, "available", latest=latest)
                return []
            raise Refused(why["state"], why.get("detail", ""))
        if run("symbolic-ref", "--short", "HEAD") != branch or run("rev-parse", "HEAD") != head:
            print("Abaqus-Lite: the checkout changed during the update. Keeping the current branch.")
            return []
        plan.apply()
        print(f"Abaqus-Lite: updated {branch} to {target[:12]}.", flush=True)
        record(root, "updated")
        return plan.files
    except Refused as exc:
        state, detail = exc.state, exc.detail or ", ".join(exc.more.get("files", []))
        if state in ("in_use", "install_failed", "still_running"):
            record(root, "available", latest=latest, install={
                "commit": latest["commit"], "state": state, "detail": exc.detail, "files": exc.more.get("files", [])})
        else:
            record(root, state, exc.detail, **exc.more)
    except (OSError, subprocess.SubprocessError) as exc:
        state, detail = reason(exc)
        record(root, state, detail)
    print(f"Abaqus-Lite: starting the local version. The update could not be applied ({state})."
          + ("\n" + detail if detail else ""), flush=True)
    return []


def refresh_after(root, files):
    """Have the next start install changed dependencies."""
    state = Path(root) / ".local"
    state.mkdir(exist_ok=True)
    if {"requirements.txt", "requirements.lock.txt"}.intersection(files):
        (state / "refresh-python-dependencies").touch()
    if {"apps/web/package.json", "apps/web/package-lock.json"}.intersection(files):
        (state / "refresh-web-dependencies").touch()


def main():
    root = Path(__file__).resolve().parents[1]
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    sys.path[:0] = [str(root), str(root / "scripts")]
    import serve

    if serve.window_open(serve.DEFAULT_PORT):
        print("Abaqus-Lite: the window is open. Close it first.")
        return 1
    files = update(root, lambda: serve.quiesce_workbench(serve.DEFAULT_PORT))
    refresh_after(root, files)
    found = read(root)
    if files or found.get("state") == "current":
        print("Abaqus-Lite: this PC has the newest version. Start it with the desktop icon.")
        return 0
    if found.get("state") == "available" and not found.get("install"):
        print("Abaqus-Lite: a job is not finished. Wait for it or restart this PC, then try again.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
