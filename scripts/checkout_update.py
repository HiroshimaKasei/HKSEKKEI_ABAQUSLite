"""Fast-forward an installed workbench from the checked-out branch's configured upstream.

Every check leaves its outcome in ``.local/update.json``. The main page shows it, so a
PC that cannot update says why instead of quietly staying on its old version.
"""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

STATUS = Path(".local") / "update.json"
# Outcomes that leave this PC on an old version until somebody does something.
NEEDS_ACTION = {"no_git", "not_cloned", "sign_in", "local_changes", "diverged", "no_upstream", "failed"}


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

    def run(*args, timeout=None):
        # The folder may belong to the administrator who installed it. This trusts only
        # the program's own folder, which is being executed anyway.
        result = subprocess.run(
            [git, "-c", "safe.directory=" + Path(root).resolve().as_posix(), *args],
            cwd=root, capture_output=True, text=True, stdin=subprocess.DEVNULL,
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


def _fetch(run, timeout):
    """Download the upstream branch; returns branch, head and target."""
    try:
        branch = run("symbolic-ref", "--quiet", "--short", "HEAD")
        remote = run("config", "--get", f"branch.{branch}.remote")
    except subprocess.CalledProcessError:
        raise Refused("no_upstream") from None
    print(f"Abaqus-Lite: checking {remote} for updates to {branch}…", flush=True)
    run("fetch", "--quiet", "--no-recurse-submodules", remote, timeout=timeout)
    try:
        target = run("rev-parse", "--verify", "@{upstream}^{commit}")
    except subprocess.CalledProcessError:
        raise Refused("no_upstream") from None
    return branch, run("rev-parse", "HEAD"), target


def _blockers(run, head, target):
    """Refuse an update that would touch local work."""
    try:
        run("merge-base", "--is-ancestor", head, target)
    except subprocess.CalledProcessError:
        raise Refused("diverged") from None
    files = run("diff", "--name-only", head, target).splitlines()
    try:
        run("read-tree", "--dry-run", "-u", "-m", head, target)
    except subprocess.CalledProcessError as exc:
        mine = sorted(set(run("diff", "--name-only", "HEAD").splitlines()).intersection(files))
        raise Refused("local_changes", (exc.stderr or "").strip()[-600:], files=mine[:20]) from None
    return files


def check(root, interactive=False):
    """Look for a newer version without changing anything. ``interactive`` may open a GitHub sign-in."""
    try:
        run = runner(root, interactive)
        _, head, target = _fetch(run, 180 if interactive else 25)
        if head == target:
            return record(root, "current")
        if run("rev-list", "--count", f"{head}..{target}") == "0":
            return record(root, "current")  # This checkout is ahead of the published version.
        latest = describe(run, target)
        _blockers(run, head, target)
        return record(root, "available", latest=latest)
    except Refused as exc:
        return record(root, exc.state, exc.detail, **exc.more)
    except (OSError, subprocess.SubprocessError) as exc:
        return record(root, *reason(exc))


def update(root: Path, ready):
    """Return the changed filenames, or an empty list when launching the local version."""
    try:
        run = runner(root)
        branch, head, target = _fetch(run, 25)
        if head == target:
            print("Abaqus-Lite: no new upstream commits.", flush=True)
            record(root, "current")
            return []
        # Check for local edits that would block checkout before closing an idle workbench.
        files = _blockers(run, head, target)
        if not ready():
            print("Abaqus-Lite: update downloaded. The current session is still in use.", flush=True)
            record(root, "available", latest=describe(run, target))
            return []
        if run("symbolic-ref", "--short", "HEAD") != branch or run("rev-parse", "HEAD") != head:
            print("Abaqus-Lite: the checkout changed during the update. Keeping the current branch.")
            return []
        run("merge", "--ff-only", "--no-autostash", "--no-overwrite-ignore", target)
        print(f"Abaqus-Lite: updated {branch} to {target[:12]}.", flush=True)
        record(root, "updated")
        return files
    except Refused as exc:
        record(root, exc.state, exc.detail, **exc.more)
        state, detail = exc.state, exc.detail
    except (OSError, subprocess.SubprocessError) as exc:
        state, detail = reason(exc)
        record(root, state, detail)
    print(f"Abaqus-Lite: starting the local version. The update could not be applied ({state})."
          + ("\n" + detail if detail else ""), flush=True)
    return []
