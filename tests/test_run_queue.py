"""Set up, simulate, set up the next one: nothing waits for an earlier simulation."""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fake_abaqus import install
from services import store
from services.api.main import app
from services.worker import __main__ as worker
from support import create_model, legacy_fixture, post, prepared, save_fixture, start_run

ROOT = Path(__file__).resolve().parents[1]
SOLVING = {"Preparing", "Running", "Waiting for license"}


@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("SEAL_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("SIMPLIFY_ABAQUS_LAUNCHER", str(install(tmp_path / "launcher")))
    with TestClient(app, base_url="http://127.0.0.1") as client:
        yield client


@pytest.fixture
def real_worker(api, tmp_path):
    """The worker as the application starts it, in its own process."""
    stop = tmp_path / "stop"
    process = subprocess.Popen(
        [sys.executable, "-m", "services.worker", "--stop-file", str(stop)], cwd=ROOT, env=dict(os.environ)
    )
    yield process
    for hold in (store.root() / "jobs").glob("*/hold-solver"):
        hold.unlink()
    stop.touch()
    assert process.wait(timeout=60) == 0


def until(job, *states, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        row = store.job(job["id"])
        if row["status"] in states:
            return row
        assert row["status"] not in store.TERMINAL, (row["status"], row["diagnostic"])
        time.sleep(0.1)
    raise AssertionError(f"{row['name']} is still {row['status']}")


def hold(run):
    folder = store.job_dir(run["id"])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "hold-solver").touch()
    return folder / "hold-solver"


def prepare_beside(api, revision):
    """Mesh, fixed nodes and deck, made by the running worker."""
    mesh = until(post(api, "/api/meshes", {"revision": revision["id"], "token": store.new_id()}), "Completed")
    save_fixture(api, mesh["id"], legacy_fixture(api, mesh["id"])["labels"])
    return deck_beside(api, revision, mesh)


def deck_beside(api, revision, mesh):
    body = {"revision": revision["id"], "token": store.new_id(), "mesh": mesh["id"]}
    return until(post(api, "/api/decks", body), "Completed"), mesh


def test_next_simulations_are_set_up_and_started_while_the_first_one_solves(api, real_worker):
    first_model = create_model(api, "First")
    deck, mesh = prepare_beside(api, first_model)
    first = start_run(api, first_model, deck, name="First")
    held = hold(first)
    until(first, "Running")

    # Another model goes all the way to its submitted run while the first one solves.
    other_model = create_model(api, "Other")
    other_deck, _ = prepare_beside(api, other_model)
    other = start_run(api, other_model, other_deck, name="Other")
    assert other["ahead"] == 1

    # So does the first model itself, with one value changed and saved over the same file.
    setup = store.revision(first_model["id"])["setup"]
    setup["motion"]["stroke"] = setup["motion"]["stroke"] + 1
    res = api.put(f"/api/projects/{first_model['project']}", json={"base": first_model["id"], "setup": setup})
    assert res.is_success, res.text
    changed = res.json()
    changed_deck, _ = deck_beside(api, changed, mesh)
    again = start_run(api, changed, changed_deck, name="First")
    assert again["ahead"] == 2
    assert again["model_path"] == first["model_path"] and again["model_sha"] != first["model_sha"]

    page = api.get("/api/runs/page?page_size=1").json()
    assert (page["in_line"], page["total"], len(page["items"])) == (3, 3, 1)
    assert store.job(first["id"])["status"] == "Running"
    assert store.job(first["id"])["ahead"] is None

    held.unlink()
    runs = [first, other, again]
    end = time.monotonic() + 120
    while time.monotonic() < end:
        rows = [store.job(run["id"]) for run in runs]
        assert sum(row["solver"] in SOLVING for row in rows) <= 1  # One license at a time.
        if all(row["status"] == "Completed" for row in rows):
            break
        time.sleep(0.1)
    assert [row["status"] for row in rows] == ["Completed"] * 3
    assert rows[0]["started"] < rows[1]["started"] < rows[2]["started"]
    assert len({row["result_file"] for row in rows}) == 3
    assert all(Path(row["result_file"]).is_file() for row in rows)
    decks = [(store.job_dir(row["id"]) / "analysis.inp").read_bytes() for row in (rows[0], rows[2])]
    assert decks[0] != decks[1]
    assert api.get("/api/runs/page").json()["in_line"] == 0


def test_each_lane_takes_only_its_own_jobs(api):
    revision, deck, _ = prepared(api)
    run = start_run(api, revision, deck)
    mesh = post(api, "/api/meshes", {"revision": create_model(api, "Next")["id"], "token": store.new_id()})
    assert store.claim("results", "results") is None
    assert store.claim("mesher", "prepare")["id"] == mesh["id"]
    assert store.claim("mesher", "prepare") is None
    assert store.claim("solver", "solve")["id"] == run["id"]
    assert store.claim("solver", "solve") is None


def test_a_finished_solve_is_read_by_the_results_lane(api):
    revision, deck, _ = prepared(api)
    run = start_run(api, revision, deck)
    assert worker.once("solver", "solve")
    assert store.job(run["id"])["extraction"] == "Queued"
    assert not worker.once("solver", "solve")
    assert worker.once("reader", "results")
    assert store.job(run["id"])["status"] == "Completed"


def test_a_run_left_behind_by_a_stopped_pc_is_not_counted(api):
    revision, deck, _ = prepared(api)
    lost, cancelled, waiting = (start_run(api, revision, deck, name=name) for name in ("Lost", "Cancelled", "Waiting"))
    assert waiting["ahead"] == 2
    api.post(f"/api/jobs/{cancelled['id']}/cancel")
    with store.connection(True) as db:
        db.execute(
            "UPDATE jobs SET solver='Running',owner='gone',heartbeat=? WHERE id=?",
            (time.time() - store.STALE_SECONDS - 5, lost["id"]),
        )
    assert store.job(waiting["id"])["ahead"] == 0
    assert api.get("/api/runs/page").json()["in_line"] == 1


def test_an_unexpected_error_ends_every_lane(monkeypatch):
    failures = []
    monkeypatch.setattr(worker, "once", lambda owner, lane: 1 / 0)
    worker.work("owner", "solve", lambda: bool(failures), failures)
    assert isinstance(failures[0], ZeroDivisionError)
    worker.work("owner", "prepare", lambda: bool(failures), failures)
    assert len(failures) == 1

