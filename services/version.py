"""Which GitHub version runs here, and whether a newer one is published."""

import functools
import os
import re
import sqlite3
import subprocess
from pathlib import Path
from threading import Lock

from scripts import checkout_update

from . import activity, settings, store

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


def unfinished():
    """Jobs that keep this server, and so the installed version, in place at a restart."""
    try:
        worker = (store.read_instance() or {}).get("worker_pid")
        jobs = activity.blocking(store.jobs(store.ALL_MODES), worker if worker and store.pid_alive(worker) else None)
        return [{"name": job["name"], "status": job["status"]} for job in jobs]
    except (OSError, sqlite3.Error):
        return []


def current(commit):
    """The running version and the outcome of the last update check."""
    facts = {"commit": commit, "number": None, "date": None, "title": "", "branch": "", "repository": "", **_facts(commit)}
    outcome = {"state": "unknown", "detail": "", "checked": None, "files": [], "latest": None, "jobs": [],
               **checkout_update.read(ROOT)}
    install = outcome.pop("install", None) or {}
    now = head()
    if commit and now and now != commit:
        outcome["state"] = "restart"  # Updated on disk; this server still runs the earlier version.
    elif not settings.load().updates.check_on_launch and outcome["state"] not in ("available", "current"):
        outcome["state"] = "off"
    elif outcome["state"] == "available" and (outcome["latest"] or {}).get("commit") == commit:
        outcome["state"] = "current"
    elif outcome["state"] == "available":
        jobs = unfinished()
        if jobs:  # Says so before the restart that would not update.
            outcome.update(state="busy", jobs=jobs)
        elif install:
            outcome.update({key: install.get(key, outcome[key]) for key in ("state", "detail", "files")})
    return {**facts, "update": outcome}


def check(commit, sign_in=False):
    """Ask GitHub now. Nothing is changed; the update itself happens at the next start."""
    if os.environ.get("ABAQUS_QOL_BROWSER_SEED") != "1" and _checking.acquire(blocking=False):
        try:
            checkout_update.check(ROOT, interactive=sign_in)
        finally:
            _checking.release()
    return current(commit)
