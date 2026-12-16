"""Which GitHub version runs here, and whether a newer one is published."""

import functools
import os
import re
import subprocess
from pathlib import Path
from threading import Lock

from scripts import checkout_update

from . import settings

ROOT = Path(__file__).resolve().parents[1]
_checking = Lock()


def head():
    """Short name of the checked-out commit, or an empty string."""
    try:
        return checkout_update.runner(ROOT)("rev-parse", "--short", "HEAD", timeout=10)
    except (checkout_update.Refused, OSError, subprocess.SubprocessError):
        return ""


@functools.lru_cache(maxsize=2)
def _facts(commit):
    """Facts about the running commit. They cannot change while it runs."""
    if not commit:
        return {}
    try:
        run = checkout_update.runner(ROOT)
        facts = checkout_update.describe(run, commit)
        branch = run("rev-parse", "--abbrev-ref", "HEAD")
        facts["branch"] = "" if branch == "HEAD" else branch
        facts["repository"] = ""
        try:
            address = run("remote", "get-url", run("config", "--get", f"branch.{branch}.remote"))
            # Only owner/name: an address may carry an account name or a token.
            found = re.search(r"github\.com[/:]([\w.-]+/[\w.-]+?)(?:\.git)?/?$", address)
            facts["repository"] = found.group(1) if found else ""
        except subprocess.CalledProcessError:
            pass
        return facts
    except (checkout_update.Refused, OSError, ValueError, subprocess.SubprocessError):
        return {}


def current(commit):
    """The running version and the outcome of the last update check."""
    facts = {"commit": commit, "number": None, "date": None, "title": "", "branch": "", "repository": "", **_facts(commit)}
    outcome = {"state": "unknown", "detail": "", "checked": None, "files": [], "latest": None, **checkout_update.read(ROOT)}
    now = head()
    if commit and now and now != commit:
        outcome["state"] = "restart"  # Updated on disk; this server still runs the earlier version.
    elif not settings.load().updates.check_on_launch and outcome["state"] not in ("available", "current"):
        outcome["state"] = "off"
    elif outcome["state"] == "available" and (outcome["latest"] or {}).get("commit") == commit:
        outcome["state"] = "current"
    return {**facts, "update": outcome}


def check(commit, sign_in=False):
    """Ask GitHub now. Nothing is changed; the update itself happens at the next start."""
    if os.environ.get("ABAQUS_QOL_BROWSER_SEED") != "1" and _checking.acquire(blocking=False):
        try:
            checkout_update.check(ROOT, interactive=sign_in)
        finally:
            _checking.release()
    return current(commit)
