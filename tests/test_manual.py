"""The manual opens inside the application, so its files must be complete and served safely."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from services.api.main import app

ROOT = Path(__file__).resolve().parents[1]
MANUAL = ROOT / "docs" / "manual"
LANGUAGES = ("en", "ja")
CHAPTERS = re.findall(
    r"'(\d\d-[\w-]+)',", (ROOT / "apps/web/src/features/manual/chapters.ts").read_text(encoding="utf-8").split("as const")[0]
)
STEPS_3D = {"import", "components", "materials", "results", "read"}
STEPS_2D = STEPS_3D | {"mesh", "mounting", "contact", "motion"}
# The setup panel and the results page open the manual at these places.
TARGETS = {
    "03-compression": STEPS_2D,
    "14-insertion-force": STEPS_2D,
    "04-holding-force": STEPS_2D,
    "05-welt-followability": STEPS_3D | {"mesh-path", "mesh-mesh"},
    "06-otr-followability": STEPS_3D | {"mesh-path", "mesh-wall", "mesh-seat", "mesh-bond", "mesh-mesh"},
    "11-clip-followability": STEPS_3D | {"mesh-panel", "mesh-seal", "mesh-clips", "mesh-step", "mesh-mesh"},
}


def page(language, chapter):
    return (MANUAL / language / f"{chapter}.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def client():
    return TestClient(app, base_url="http://127.0.0.1")


def test_the_reader_lists_every_chapter_file():
    for language in LANGUAGES:
        assert sorted(CHAPTERS) == sorted(p.stem for p in (MANUAL / language).glob("[0-9]*.md"))


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("chapter", TARGETS)
def test_a_simulation_chapter_has_every_place_the_buttons_open(language, chapter):
    anchors = re.findall(r'^<a id="([\w-]+)"></a>\n#', page(language, chapter), re.M)
    assert len(anchors) == len(set(anchors))
    assert set(anchors) == TARGETS[chapter]


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_both_languages_have_the_same_structure(chapter):
    def outline(language):
        text = re.sub(r"```.*?```", "", page(language, chapter), flags=re.S)
        return (
            [len(marks) for marks in re.findall(r"^(#+) ", text, re.M)],
            re.findall(r"!\[[^\]]*\]\(\.\./images/\w+/([\w-]+\.jpg)\)", text),
        )

    assert outline("en") == outline("ja")


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("chapter", CHAPTERS)
def test_pictures_and_links_of_a_chapter_exist(client, language, chapter):
    for address in re.findall(r"\]\(([^)\s]+)\)", page(language, chapter)):
        if re.match(r"https?:", address):
            continue
        name, _, section = address.partition("#")
        target = (MANUAL / language / name).resolve() if name else MANUAL / language / f"{chapter}.md"
        assert target.exists(), address
        if section and target.suffix == ".md":
            # The reader opens an anchor at the heading below it.
            assert f'<a id="{section}"></a>\n#' in target.read_text(encoding="utf-8"), address
        if target.suffix == ".jpg":
            assert target.parent.name == language, address
            assert client.get(f"/api/manual/images/{language}/{target.name}").headers["content-type"] == "image/jpeg"
        if target.parent == ROOT / "examples" / "practice":
            download = client.get(f"/api/manual/examples/{target.name}")
            assert download.content == target.read_bytes()
            assert target.name in download.headers["content-disposition"]


def test_pages_are_served_as_text_and_asked_for_again_after_an_update(client):
    answer = client.get("/api/manual/ja/03-compression.md")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "text/markdown; charset=utf-8"
    assert answer.headers["cache-control"] == "no-cache"
    assert answer.text.startswith("# 3. 2D 圧縮")


@pytest.mark.parametrize(
    "path",
    [
        "internal/simulation-guide-ja.pdf",
        "README.md",
        "en/missing.md",
        "en/../../../AGENTS.md",
        "en/%2e%2e/%2e%2e/%2e%2e/AGENTS.md",
        "examples/../../AGENTS.md",
        "examples/README.md",
        "images/en/../../../../services/store.py",
        "en\\..\\README.md",
    ],
)
def test_nothing_else_is_served(client, path):
    assert client.get("/api/manual/" + path).status_code == 404
