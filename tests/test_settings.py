"""Workbench settings: storage, launcher precedence and new-model defaults."""

import json

import pytest
from fastapi.testclient import TestClient

from integrations.abaqus import launcher
from services import settings
from services.api.main import app


@pytest.fixture()
def data(monkeypatch, tmp_path):
    root = tmp_path / "data"
    monkeypatch.setenv("SEAL_DATA", str(root))
    for name in ("ABAQUS_QOL_DATA", "SIMPLIFY_ABAQUS_LAUNCHER", "ABAQUS_QOL_LAUNCHER", "SEAL_ODA"):
        monkeypatch.delenv(name, raising=False)
    # Automatic discovery must not find a real installation on the test machine.
    monkeypatch.setattr(launcher.shutil, "which", lambda name: None)
    monkeypatch.setattr(launcher, "DISCOVERY_DIRS", ())
    return root


@pytest.fixture()
def client(data):
    with TestClient(app, base_url="http://127.0.0.1") as api:
        yield api


def fake_launcher(folder, name="abq2026.bat"):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text("@echo off\n", encoding="utf-8")
    return path


def test_missing_or_damaged_file_uses_defaults(data):
    assert settings.load() == settings.Settings()
    data.mkdir(parents=True, exist_ok=True)
    (data / settings.FILENAME).write_text("{not json", encoding="utf-8")
    assert settings.load() == settings.Settings()


def test_settings_round_trip_through_the_api(client, data):
    view = client.get("/api/settings").json()
    assert view["settings"]["solver"] == {"launcher": "", "cpus": 1}
    assert view["settings"]["updates"]["check_on_launch"] is True
    assert view["environment"]["data_source"] == "SEAL_DATA"

    body = view["settings"]
    body["solver"]["cpus"] = 6
    body["defaults"] = {
        "simulation": "holding_force",
        "mesh_size_2d": 0.4,
        "mesh_size_3d": 0.8,
        "axial_size_3d": 2.0,
    }
    body["updates"]["check_on_launch"] = False
    saved = client.put("/api/settings", json=body)
    assert saved.is_success, saved.text
    stored = json.loads((data / settings.FILENAME).read_text(encoding="utf-8"))
    assert stored["solver"]["cpus"] == 6
    assert stored["defaults"]["simulation"] == "holding_force"
    assert client.get("/api/settings").json()["settings"] == stored


def test_invalid_values_are_rejected(client):
    body = client.get("/api/settings").json()["settings"]
    body["solver"]["cpus"] = 64
    assert client.put("/api/settings", json=body).status_code == 422
    body["solver"]["cpus"] = 2
    body["solver"]["launcher"] = "relative\\abaqus.bat"
    assert client.put("/api/settings", json=body).status_code == 422


def test_launcher_from_settings_is_used_after_environment_overrides(client, tmp_path, monkeypatch):
    chosen = fake_launcher(tmp_path / "SIMULIA")
    check = client.post("/api/settings/launcher/check", json={"path": str(chosen)}).json()
    assert check["ok"] is True

    body = client.get("/api/settings").json()["settings"]
    body["solver"]["launcher"] = str(chosen)
    assert client.put("/api/settings", json=body).is_success
    found = launcher.resolve_launcher()
    assert found["path"] == str(chosen.resolve())
    assert found["source"] == "settings"

    # A documented environment override still wins.
    override = fake_launcher(tmp_path / "override", "abq2024.bat")
    monkeypatch.setenv("SIMPLIFY_ABAQUS_LAUNCHER", str(override))
    assert launcher.resolve_launcher()["path"] == str(override.resolve())
    env = client.get("/api/settings").json()["environment"]
    assert env["launcher_env"] == "SIMPLIFY_ABAQUS_LAUNCHER"


def test_launcher_inside_the_data_folder_is_refused(client, data):
    planted = fake_launcher(data / "drawings")
    check = client.post("/api/settings/launcher/check", json={"path": str(planted)}).json()
    assert check["ok"] is False
    assert "data folder" in check["message"]


def test_a_saved_launcher_that_disappears_is_reported(client, tmp_path):
    chosen = fake_launcher(tmp_path / "SIMULIA")
    body = client.get("/api/settings").json()["settings"]
    body["solver"]["launcher"] = str(chosen)
    assert client.put("/api/settings", json=body).is_success
    chosen.unlink()
    capabilities = client.get("/api/capabilities").json()
    assert capabilities["abaqusSource"] == "unavailable"
    assert "chosen in Settings" in capabilities["abaqusDetail"]


def test_new_model_defaults_apply_to_empty_models_only(client):
    body = client.get("/api/settings").json()["settings"]
    body["defaults"].update(mesh_size_2d=0.35, mesh_size_3d=0.75, axial_size_3d=1.5)
    assert client.put("/api/settings", json=body).is_success

    compression = client.post("/api/projects", json={"name": "A"}).json()
    assert compression["setup"]["mesh"]["size"] == 0.35
    holding = client.post("/api/projects", json={"name": "B", "simulation": "holding_force"}).json()
    assert holding["setup"]["mesh"]["size"] == 0.35
    welt = client.post("/api/projects", json={"name": "C", "simulation": "welt_followability"}).json()
    assert welt["setup"]["mesh"]["size"] == 0.75
    assert welt["setup"]["extrusion"]["axial_size"] == 1.5
    example = client.post("/api/projects", json={"name": "D", "example": True}).json()
    assert example["setup"]["mesh"]["size"] != 0.35


def test_unset_defaults_keep_the_existing_starting_values(client):
    compression = client.post("/api/projects", json={"name": "A"}).json()
    assert compression["setup"]["mesh"]["size"] == 0.5
    otr = client.post("/api/projects", json={"name": "B", "simulation": "otr_followability"}).json()
    assert otr["setup"]["mesh"]["size"] == 1.0
    assert otr["setup"]["extrusion"]["axial_size"] == 1.0


def test_desktop_shortcut_runs_the_repository_script(client, tmp_path, monkeypatch):
    from services import desktop

    monkeypatch.setattr(desktop.os, "name", "nt")
    monkeypatch.setattr(desktop, "desktop", lambda: tmp_path / "Desktop")
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs["cwd"]))
        (tmp_path / "Desktop").mkdir(exist_ok=True)
        (tmp_path / "Desktop" / desktop.SHORTCUT).write_bytes(b"lnk")
        return desktop.subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(desktop.subprocess, "run", fake_run)
    assert client.get("/api/settings/desktop-shortcut").json()["exists"] is False
    created = client.post("/api/settings/desktop-shortcut", json={})
    assert created.is_success, created.text
    assert created.json()["exists"] is True
    assert calls[0][0][-1] == desktop.SCRIPT
    assert calls[0][1] == desktop.ROOT


def test_desktop_shortcut_failure_is_reported(client, tmp_path, monkeypatch):
    from services import desktop

    monkeypatch.setattr(desktop.os, "name", "nt")
    monkeypatch.setattr(desktop, "desktop", lambda: tmp_path / "Desktop")
    monkeypatch.setattr(
        desktop.subprocess,
        "run",
        lambda command, **kwargs: desktop.subprocess.CompletedProcess(
            command, 1, "The Windows .NET Framework 4 C# compiler is required.", ""
        ),
    )
    failed = client.post("/api/settings/desktop-shortcut", json={})
    assert failed.status_code == 422
    assert "compiler is required" in failed.json()["detail"]


def test_launcher_update_check_follows_settings(data):
    import importlib.util

    spec = importlib.util.spec_from_file_location("serve_script", settings.Path(__file__).resolve().parents[1] / "scripts" / "serve.py")
    serve = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(serve)
    assert serve.updates_enabled() is True
    settings.save(settings.Settings(updates=settings.UpdateSettings(check_on_launch=False)))
    assert serve.updates_enabled() is False
    (data / settings.FILENAME).write_text("broken", encoding="utf-8")
    assert serve.updates_enabled() is True
