"""Workbench settings saved beside the local database.

Settings are optional preferences for this installation. A missing or damaged
file falls back to the built-in defaults, so a clean installation behaves
exactly as before. Environment variables keep their documented precedence: a
launcher set through ``SIMPLIFY_ABAQUS_LAUNCHER`` / ``ABAQUS_QOL_LAUNCHER``
still wins over a launcher chosen here, and the data directory itself is never
configurable from this file (it would have to be read before the file exists).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

FILENAME = "settings.json"
VERSION = 1

Simulation = Literal["compression", "insertion_force", "holding_force", "welt_followability", "otr_followability", "clip_followability"]
Size = Annotated[float, Field(ge=0.01, le=10000)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SolverSettings(_Strict):
    # Empty means "find the installation automatically".
    launcher: str = Field(default="", max_length=1000)
    cpus: int = Field(default=1, ge=1, le=32)


class ModelDefaults(_Strict):
    simulation: Simulation = "compression"
    # ``None`` keeps the value the workflow has always used for that model type.
    mesh_size_2d: Size | None = None
    mesh_size_3d: Size | None = None
    axial_size_3d: Size | None = None


class ImportSettings(_Strict):
    # Curve ends of an imported drawing closer than this (mm) become one point.
    join_tolerance: float = Field(default=0.02, ge=0.000001, le=0.1)


class UpdateSettings(_Strict):
    # Read by the desktop launcher (scripts/serve.py --update) before it fetches.
    check_on_launch: bool = True


class Settings(_Strict):
    version: int = VERSION
    solver: SolverSettings = Field(default_factory=SolverSettings)
    defaults: ModelDefaults = Field(default_factory=ModelDefaults)
    updates: UpdateSettings = Field(default_factory=UpdateSettings)
    imports: ImportSettings = Field(default_factory=ImportSettings)


def path(root: Path | None = None) -> Path:
    if root is None:
        from services import store

        root = store.root()
    return Path(root) / FILENAME


def load(root: Path | None = None) -> Settings:
    """Saved settings, or defaults when the file is absent or unreadable."""
    try:
        raw = json.loads(path(root).read_text(encoding="utf-8"))
        return Settings.model_validate(raw)
    except (OSError, ValueError, ValidationError):
        return Settings()


def save(settings: Settings, root: Path | None = None) -> Settings:
    """Write atomically so a crash never leaves a half-written file."""
    target = path(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    scratch = target.with_suffix(".json.tmp")
    scratch.write_text(
        json.dumps(settings.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    os.replace(scratch, target)
    return settings


def saved_launcher(root: Path | None = None) -> str:
    """The launcher chosen in Settings, or an empty string."""
    return load(root).solver.launcher.strip()


def check_launcher(value: str, root: Path | None = None) -> Path:
    """Validate a launcher chosen in Settings with the solver's own rules.

    A file inside the data directory is refused: that folder holds drawings and
    job artifacts, and nothing that arrived there may be executed.
    """
    from integrations.abaqus import launcher

    checked = launcher._launcher(value.strip())
    if root is None:
        from services import store

        root = store.root()
    try:
        checked.relative_to(Path(root).resolve())
    except ValueError:
        return checked
    raise ValueError("Choose a launcher outside the Abaqus-Lite data folder.")
