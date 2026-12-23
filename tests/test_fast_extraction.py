"""The quick ODB reader stores exactly what the value-by-value reader stores."""

import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

from integrations.abaqus import extract_odb, interchange
from packages.engineering import portable

SOURCE = Path(extract_odb.__file__).parent

# Stand-ins for the two modules that exist only in Abaqus Python.
CONSTANTS = "MISES = 'MISES'\n"
ODB = '''
import os
from types import SimpleNamespace as N
import numpy as np

SLOW = os.environ.get("NO_BLOCKS")
ODD = os.environ.get("ODD_BLOCKS")
WS, RIGID = N(name="WS-1"), N(name="PANEL-1")




class Field:
    def __init__(self, labels, kind, blocks):
        self.componentLabels, self.type, self._blocks = labels, kind, blocks

    @property
    def bulkDataBlocks(self):
        if SLOW:
            raise AttributeError("bulkDataBlocks")
        return self._blocks

    @property
    def values(self):
        found = []
        for b in self._blocks:
            for i, row in enumerate(b.data):
                pick = lambda x: None if x is None else int(x[i])
                found.append(N(instance=b.instance, position=b.position, precision="SINGLE_PRECISION",
                               data=row, nodeLabel=pick(b.nodeLabels), elementLabel=pick(b.elementLabels),
                               integrationPoint=pick(b.integrationPoints), sectionPoint=b.sectionPoint,
                               localCoordSystem=None))
        return found

    def getScalarField(self, invariant):
        blocks = []
        for b in self._blocks:
            d = b.data.astype("float64")
            m = np.sqrt(0.5 * ((d[:, 0] - d[:, 1]) ** 2 + (d[:, 1] - d[:, 2]) ** 2 + (d[:, 2] - d[:, 0]) ** 2)
                        + 3 * d[:, 3] ** 2)
            blocks.append(N(**{**vars(b), "data": m.astype("float32")[:, None]}))
        return Field([], "SCALAR", blocks)


def block(instance, position, data, nodes=None, elements=None, points=None, section=None):
    return N(instance=instance, position=position, data=np.asarray(data, "float32"), nodeLabels=nodes,
             elementLabels=elements, integrationPoints=points, sectionPoint=section, localCoordSystem=None)


def frame(n):
    r = np.random.default_rng(n)
    u = [block(RIGID, "NODAL", r.normal(size=(2, 2)), nodes=[1, 2]),
         block(WS, "NODAL", r.normal(size=(5, 2)), nodes=[1, 2, 3, 4, 5])]
    s = r.normal(size=(6, 4))
    if ODD and n == 3:
        s[2, 1] = np.nan
    stress = [block(WS, "INTEGRATION_POINT", s[:2], elements=[7, 7], points=[1, 2]),
              block(WS, "INTEGRATION_POINT", s[2:], elements=[8, 9, 10, 11], points=[1, 1, 1, 1],
                    section=N(number=1))]
    fields = {"S": Field(["S11", "S22", "S33", "S12"], "TENSOR_2D_PLANAR", stress),
              "U": Field(["U1", "U2"], "VECTOR", u),
              "CNORMF   General": Field(["CNORMF1", "CNORMF2"], "VECTOR", u[:1])}
    if n == 5:
        fields = {}  # A record without a measurement is skipped and keeps its number.
    return N(fieldOutputs=fields, incrementNumber=n, frameId=n, frameValue=n / 10)


def openOdb(path, readOnly):
    if os.environ.get("FAIL_HELPERS") and "--part" in __import__("sys").argv:
        raise RuntimeError("no second reader")
    nodes = [N(label=i, coordinates=[i * 1.5, i % 2]) for i in range(1, 6)]
    instances = {"WS-1": N(nodes=nodes, elements=[]), "PANEL-1": N(nodes=nodes[:2], elements=[])}
    steps = {"Closing": N(name="Closing", totalTime=0.0, frames=[frame(n) for n in range(9)], historyRegions={})}
    return N(rootAssembly=N(instances=instances), steps=steps, close=lambda: None)
'''
METADATA = {
    "version": 1, "dimension": "2D", "units": "N-mm-s-tonne", "placement": {}, "sets": {}, "thickness": 1,
    "force_normalization": "total", "regions": {}, "requested": ["U", "S", "CNORMF", "LE"],
    "clip": {"clips": []}, "steps": [{"name": "Closing", "id": "closing"}],
}


def extracted(folder, readers, **environment):
    folder.mkdir()
    for name in ("extract_odb.py", "interchange.py", "door_pressure.py"):
        shutil.copyfile(SOURCE / name, folder / name)
    (folder / "odbAccess.py").write_text(ODB, encoding="utf-8")
    (folder / "abaqusConstants.py").write_text(CONSTANTS, encoding="utf-8")
    (folder / "analysis.odb").write_bytes(b"x")
    (folder / "result-metadata.json").write_text(json.dumps(METADATA), encoding="utf-8")
    run = f"import extract_odb as e; e.readers_for = lambda size, frames: {readers}; e.main()"
    result = subprocess.run(
        [sys.executable, "-c", run], cwd=folder, capture_output=True, text=True, timeout=120,
        env={**os.environ, interchange.ATTEMPT_ENV: "one", **environment},
    )
    assert result.returncode == 0, result.stderr
    found = folder / "results" / "attempt-one"
    interchange.validate_published_generation(found)
    return {p.name: p.read_bytes() for p in found.iterdir()}, result.stdout


def test_blocks_and_several_processes_store_the_same_bytes(tmp_path):
    slow, _ = extracted(tmp_path / "slow", 1, NO_BLOCKS="1")
    index = json.loads(slow["results.json"])
    assert len(index["frames"]) == 8 and len(index["skipped_frames"]) == 1
    assert [f["frame_ordinal"] for f in index["frames"]] == [0, 1, 2, 3, 4, 6, 7, 8]
    assert json.loads(slow["frame-00000.json"])["fields"]["S"]["values"][2]["section_point"] == 1
    fast, _ = extracted(tmp_path / "fast", 1)
    assert fast == slow
    shared, said = extracted(tmp_path / "shared", 3)
    assert shared == slow and "failed" not in said


def test_a_failed_helper_process_costs_time_but_no_frame(tmp_path):
    plain, _ = extracted(tmp_path / "plain", 1)
    alone, said = extracted(tmp_path / "alone", 3, FAIL_HELPERS="1")
    assert alone == plain and said.count("failed") == 2


def test_a_value_that_is_not_a_number_is_left_out_by_both_readers(tmp_path):
    slow, _ = extracted(tmp_path / "slow", 1, NO_BLOCKS="1", ODD_BLOCKS="1")
    fast, _ = extracted(tmp_path / "fast", 2, ODD_BLOCKS="1")
    assert fast == slow
    assert len(json.loads(slow["frame-00003.json"])["fields"]["S"]["values"]) == 5


def test_mises_blocks_that_do_not_belong_to_the_stress_are_refused():
    numpy = pytest.importorskip("numpy")
    from types import SimpleNamespace as N

    labels = ["S11", "S22", "S33", "S12"]
    stress = [N(data=numpy.asarray([[3, 0, 0, 0], [0, 0, 0, 1]], "float32"))]
    right = [N(data=numpy.asarray([[3], [3**0.5]], "float32"))]
    wrong = [N(data=numpy.asarray([[5.1e35], [3**0.5]], "float32"))]
    assert extract_odb._mises_agrees(labels, stress, right)
    assert not extract_odb._mises_agrees(labels, stress, wrong)


def test_the_number_of_processes_follows_the_pc(monkeypatch):
    monkeypatch.setattr(extract_odb.os, "cpu_count", lambda: 16)
    monkeypatch.setattr(extract_odb, "free_memory", lambda: 20e9)
    assert extract_odb.readers_for(64e6, 160) == 16  # Every processor.
    assert extract_odb.readers_for(64e6, 22) == 11  # Two frames each; 16 would not be sooner.
    assert extract_odb.readers_for(1e6, 22) == 1  # Not worth a second process.
    assert extract_odb.readers_for(64e6, 3) == 3
    assert extract_odb.readers_for(64e6, 0) == 1
    monkeypatch.setattr(extract_odb, "free_memory", lambda: 3e9)
    assert extract_odb.readers_for(195e6, 25) == 3
    monkeypatch.setattr(extract_odb, "free_memory", lambda: 0.2e9)
    assert extract_odb.readers_for(195e6, 25) == 1
    monkeypatch.setattr(extract_odb.os, "cpu_count", lambda: 4)
    monkeypatch.setattr(extract_odb, "free_memory", lambda: None)
    assert extract_odb.readers_for(64e6, 22) == 4
    monkeypatch.setattr(extract_odb.os, "cpu_count", lambda: 32)
    assert extract_odb.readers_for(195e6, 320) == 32
    monkeypatch.setattr(extract_odb.os, "cpu_count", lambda: None)
    assert extract_odb.readers_for(195e6, 320) == 1


def test_the_packed_file_is_an_ordinary_zip(tmp_path):
    members = {"results.json": b"{}", "setup.json": b"{}", "history.csv": b"",
               **{f"frames/frame-{n:05d}.json": os.urandom(50) * 400 for n in range(20)}}
    portable.write_container(tmp_path / "a.aqresult", portable.RESULT_KIND, members, {})
    assert portable.read_container(tmp_path / "a.aqresult")["members"] == members
    with zipfile.ZipFile(tmp_path / "a.aqresult") as archive:
        assert archive.testzip() is None
        assert sorted(set(archive.namelist()) - {"manifest.json"}) == sorted(members)
        assert archive.getinfo("frames/frame-00001.json").compress_type == zipfile.ZIP_DEFLATED
