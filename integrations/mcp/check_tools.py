"""Check the MCP server the way a client uses it: over stdio, against an isolated Abaqus-Lite.

Run from the repository root with the MCP environment:

    .\\.local\\mcp-venv\\Scripts\\python.exe integrations\\mcp\\check_tools.py

Abaqus is replaced by the license-free test double. Nothing touches the user's data.
"""

import asyncio
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
APP_PYTHON = os.environ.get("SEAL_TEST_PYTHON") or str(ROOT / ".venv" / "Scripts" / "python.exe")

# Functions of the app that an assistant does not need, with the reason.
NOT_OFFERED = {
    "GET /api/files/pick": "opens a file dialog; the assistant passes a path",
    "POST /api/display": "used inside other tools",
    "GET /api/manual/{path}": "the manual people read in the app; simulation_guide gives an assistant the steps",
    "GET /api/panels/{digest}": "used inside import_panel",
    "GET /api/panels/{digest}/holes": "list_panel_holes gives them with their placement",
    "GET /api/stepmesh/{part}/surface": "view_picture shows it",
    "GET /api/jobs/{jid}/display-metadata": "screen colours and camera",
    "GET /api/jobs/{jid}/results/{generation}/display-metadata": "screen colours and camera",
    "POST /api/files/model/open": "open_model_file uses the newer open-info",
    "GET /api/groups": "project folders of earlier versions", "POST /api/groups": "project folders of earlier versions",
    "POST /api/groups/{gid}/archive": "project folders of earlier versions",
    "POST /api/groups/{gid}/restore": "project folders of earlier versions",
    "GET /api/groups/{gid}/deletion-info": "project folders of earlier versions",
    "POST /api/groups/{gid}/delete": "project folders of earlier versions",
    "POST /api/project-groups": "project folders of earlier versions",
    "GET /api/projects": "list_models reads the newer document list",
    "GET /api/meshes": "check_readiness names the current mesh", "GET /api/decks": "check_readiness names the current deck",
    "GET /api/runs": "list_runs reads the paged list",
    "POST /api/test/replay-sta": "browser tests", "POST /api/test/seed": "browser tests",
}


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory(prefix="mcp-check-", ignore_cleanup_errors=True)
        cls.work = Path(cls.folder.name)
        launcher = subprocess.run(
            [APP_PYTHON, "-c", "import sys; sys.path.insert(0, 'tests'); import fake_abaqus; print(fake_abaqus.install(sys.argv[1]))",
             str(cls.work)], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
        cls.port = free_port()
        cls.log = open(cls.work / "app.log", "wb")
        cls.app = subprocess.Popen(
            [APP_PYTHON, "scripts/serve.py", "--test-data", "--port", str(cls.port), "--no-browser"], cwd=ROOT,
            env={**os.environ, "SIMPLIFY_ABAQUS_LAUNCHER": launcher, "PYTHONUTF8": "1"}, stdout=cls.log, stderr=cls.log)
        cls.routes = None
        for _ in range(90):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{cls.port}/openapi.json", timeout=5) as answer:
                    cls.routes = json.load(answer)["paths"]
                break
            except OSError:
                time.sleep(1)
        assert cls.routes, (cls.work / "app.log").read_text(errors="replace")[-2000:]

    @classmethod
    def tearDownClass(cls):
        subprocess.run([str(Path(os.environ["SystemRoot"]) / "System32" / "taskkill.exe"), "/pid", str(cls.app.pid), "/t", "/f"],
                       capture_output=True)
        cls.app.wait(timeout=20)
        cls.log.close()
        cls.folder.cleanup()

    def session(self, steps):
        async def run():
            server = StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")],
                                           env={**os.environ, "ABAQUS_QOL_MCP_PORT": str(self.port)})
            async with stdio_client(server) as (read, write), ClientSession(read, write) as client:
                self.hello = await client.initialize()

                async def call(name, /, _error=False, **arguments):
                    answer = await client.call_tool(name, arguments)
                    text = "\n".join(c.text for c in answer.content if c.type == "text")
                    if _error:
                        self.assertTrue(answer.isError, f"{name} should be refused: {text[:300]}")
                        return text
                    self.assertFalse(answer.isError, f"{name}: {text[:1500]}")
                    self.called.add(name)
                    if answer.structuredContent is not None:
                        data = answer.structuredContent
                        return data["result"] if set(data) == {"result"} else data
                    return answer.content if any(c.type == "image" for c in answer.content) else json.loads(text)

                self.called = set()
                await steps(client, call)

        asyncio.run(run())

    def drawing(self, name, build):
        path = self.work / name
        subprocess.run([APP_PYTHON, "-c", "import sys, ezdxf\nd = ezdxf.new(); d.units = 4; m = d.modelspace()\n" + build
                        + "\nd.saveas(sys.argv[1])", str(path)], check=True, cwd=ROOT)
        return str(path)

    def test_every_app_function_has_a_tool_or_a_reason(self):
        code = "\n".join(p.read_text(encoding="utf-8") for p in HERE.glob("*_tools.py")) + (HERE / "bench.py").read_text(encoding="utf-8")
        calls = re.findall(r'(?:api|raw|picture|upload|queue)\(\s*(?:"(GET|POST|PUT)",\s*)?(?:f?"([^"]+)"|(route)\b)', code)
        calls = [(m or "", r) for m, r, _ in calls if r]
        calls += [("GET", f"jobs/{{x}}/{r}") for r in re.findall(r'\("((?:profile|component-exports|welt-|otr-)[^"]+)",', code)]
        calls += [("POST", "projects/{x}/archive"), ("POST", "projects/{x}/restore"), ("POST", "materials/{x}/archive"),
                  ("POST", "materials/{x}/restore"), ("POST", "jobs/{x}/retry"), ("POST", "jobs/{x}/extract"),
                  ("POST", "stepmesh/{x}/mesh"), ("GET", "stepmesh/{x}/part.inp"), ("GET", "jobs/{x}/results/{g}/history.csv")]

        def shape(route):
            return re.sub(r"\{[^}]*\}", "*", route)

        offered = {shape("/api/" + r) for _, r in calls}

        def covered(route):
            pattern = re.escape(shape(route)).replace(r"\*", "[^/]+")
            return any(re.fullmatch(pattern, r) for r in offered)

        missing = []
        for route, methods in self.routes.items():
            for method in methods:
                name = f"{method.upper()} {route}"
                if route.startswith("/api/") and name not in NOT_OFFERED and not covered(route):
                    missing.append(name)
        self.assertEqual([], missing, "Give these app functions an MCP tool, or add them to NOT_OFFERED with a reason.")
        known = {f"{m.upper()} {r}" for r, ms in self.routes.items() for m in ms}
        self.assertEqual([], sorted(n for n in NOT_OFFERED if n not in known and "/test/" not in n))

    def test_tool_descriptions_and_safety_hints(self):
        async def steps(client, call):
            tools = {t.name: t for t in (await client.list_tools()).tools}
            self.assertIn("paid Abaqus license", self.hello.instructions)
            for name, item in tools.items():
                self.assertGreater(len(item.description or ""), 30, name)
                self.assertLess(len(item.description), 1400, name)
            for name in ("delete_model", "delete_parts", "cancel_job", "cancel_step", "delete_step_part"):
                self.assertTrue(tools[name].annotations.destructiveHint, name)
            for name in ("inspect_model", "view_picture", "check_readiness", "run_figures", "license_status", "read_log"):
                self.assertTrue(tools[name].annotations.readOnlyHint, name)
            self.assertFalse(tools["submit_run"].annotations.readOnlyHint)
            # Every tool that a text mentions must exist.
            texts = self.hello.instructions + json.dumps([t.description for t in tools.values()])
            for kind in (await call("simulation_guide")):
                texts += json.dumps(await call("simulation_guide", kind=kind))
            words = set(re.findall(r"\b[a-z]+(?:_[a-z]+)+\b", texts))
            parameters = {p for t in tools.values() for p in t.inputSchema.get("properties", {})}
            data = {"history_csv", "input_deck", "section_dwg", "parts_zip", "otr_mesh_dxf", "linear_elastic", "neo_hookean",
                    "hyperfoam_test", "test_data", "moving_panel", "vehicle_body", "holding_force", "insertion_force", "welt_followability",
                    "otr_followability", "clip_followability", "step_cad", "step_mesh", "first_contact_fraction", "quality_low", "ask_the_user",
                    "straight_ahead", "part_gaps", "sign_in", "no_git", "local_changes", "door_stroke", "mesh_size", "model_name", "seal_length", "bend_direction", "bend_radius", "end_angle"}
            self.assertEqual(set(), words - tools.keys() - parameters - data)

        self.session(steps)

    def test_compression_from_drawing_to_result(self):
        path = self.drawing("seal.dxf", "m.add_lwpolyline([(0,0),(20,0),(20,10),(0,10)], close=True)\n"
                                        "m.add_line((-5,11),(25,11),dxfattribs={'layer':'PANEL'})\nm.add_line((-5,40),(25,40),dxfattribs={'layer':'PANEL'})")

        async def steps(client, call):
            status = await call("workbench_status")
            self.assertTrue(status["running"] and status["abaqus"]["found"])
            self.assertEqual(status["version"]["commit"], (await call("check_for_updates"))["commit"])
            made = await call("import_drawing", path=path, name="Seal")
            self.assertEqual("Completed", made["status"])
            model = await call("inspect_model", revision_id=made["revision"])
            self.assertEqual("compression", model["simulation"])
            ranges = model["part_ranges_mm"]
            seal = next(f["component"] for f in model["faces"])
            door = next(c for c, r in ranges.items() if r["y"] == [11, 11])
            stray = next(c for c, r in ranges.items() if r["y"] == [40, 40])
            less = await call("delete_parts", revision_id=made["revision"], components=[stray])
            self.assertEqual(2, len(less["components"]))
            back = await call("restore_revision", revision_id=less["revision"], earlier_revision=made["revision"])
            self.assertEqual(3, len(back["components"]))
            off = await call("disable_parts", revision_id=back["revision"], components=[stray])
            self.assertEqual([stray], [c["id"] for c in off["components"] if c["disabled"]])
            self.assertNotIn(stray, str((await call("inspect_model", revision_id=off["revision"]))["part_gaps"]))
            back = await call("disable_parts", revision_id=off["revision"], components=[stray], disabled=False)
            self.assertFalse(any(c["disabled"] for c in back["components"]))
            less = await call("delete_parts", revision_id=back["revision"], components=[stray])
            roles = await call("assign_roles", revision_id=less["revision"], roles={seal: "seal", door: "moving_panel"})
            # An outdated revision is refused with the way out.
            self.assertIn("inspect_model", await call("move_parts", _error=True, revision_id=made["revision"], components=[door], dy=1))

            card = {"model": "neo_hookean", "color": "#446688", "density": 1.2e-9, "c10": 0.5, "d1": 0.02}
            made_card = await call("add_material", name="Trial rubber", card=card, source="Made up for this test")
            newer = await call("update_material", material_id=made_card["id"], card={**card, "c10": 0.6}, source="Made up again")
            self.assertEqual((2, 0.6), (newer["version"], newer["card"]["c10"]))
            self.assertEqual(0.5, (await call("read_material", material_id=made_card["id"], version=1))["card"]["c10"])
            copy = await call("copy_material", material_id=made_card["id"], name="Copy")
            self.assertTrue((await call("archive_material", material_id=copy["id"]))["archived"])
            self.assertEqual(["Trial rubber"], [m["name"] for m in await call("list_materials", search="Trial")])

            rubber = await call("assign_material_by_name", revision_id=roles["revision"],
                                faces=[model["faces"][0]["id"]], name="trial rubber")
            moved = await call("move_parts", revision_id=rubber["revision"], components=[door], dy=1, rotate=2)
            self.assertAlmostEqual(12, sum(moved["part_ranges_mm"][door]["y"]) / 2, places=3)
            level = await call("move_parts", revision_id=moved["revision"], components=[door], rotate=-2)
            self.assertEqual([(2, "apart")], [(g["gap_mm"], g["state"]) for g in level["part_gaps"]])
            self.assertIn("door_warp", await call("change_settings", _error=True, revision_id=level["revision"], changes={"door_warp": 1}))
            tuned = await call("change_settings", revision_id=level["revision"],
                               changes={"door_stroke": 4, "mesh_size": 2, "model_name": "Seal trial"})
            self.assertEqual(4, tuned["changed"]["door_stroke"]["now"])

            ready = await call("prepare_analysis", revision_id=tuned["revision"], model_path=str(self.work / "seal.aqmodel"))
            self.assertFalse(ready["ready"])
            self.assertIn("seal_edges", ready["reason"])
            edges = await call("seal_edges", revision_id=tuned["revision"])
            base = [e["id"] for e in edges if e["start"][1] == e["end"][1] == 0]
            held = await call("select_mounting_edges", revision_id=tuned["revision"], edges=base)
            ready = await call("prepare_analysis", revision_id=held["revision"], model_path=str(self.work / "seal.aqmodel"))
            self.assertTrue(ready["ready"], ready)
            self.assertAlmostEqual(2, ready["gaps"]["door"]["clearance_mm"], places=3)
            self.assertFalse([f for f in ready["findings"] if "{" in f["message"]])
            again = await call("prepare_analysis", revision_id=held["revision"], model_path=str(self.work / "seal.aqmodel"))
            self.assertEqual((ready["deck_job"], ["model file"]), (again["deck_job"], again["done"]))
            report = await call("mesh_report", mesh_job=ready["mesh_job"])
            self.assertEqual(ready["fixed_nodes"], report["fixed_nodes"])

            usage = await call("license_status", cpus=4)
            self.assertEqual((8, None), (usage["tokens_needed"], usage["enough_free"]))
            order = dict(revision_id=held["revision"], deck_job=ready["deck_job"], document=ready["document"], name="Trial")
            run = await call("submit_run", **order)
            self.assertTrue(run["submitted"])
            state = await call("wait_for_job", job=run["run_job"], seconds=90)
            self.assertEqual(("Completed", "Succeeded", "Succeeded", False),
                             tuple(state[k] for k in ("status", "solver", "extraction", "active")))
            time.sleep(6)
            repeat = await call("submit_run", **order)
            self.assertEqual((False, run["run_job"]), (repeat["submitted"], repeat["run_job"]))

            figures = await call("run_figures", run_job=run["run_job"], points=5)
            self.assertIn("MANUFACTURED", figures["notice"])
            self.assertEqual(5, len(figures["force_curve"]["rows"]))
            load = await call("final_closing_load", run_job=run["run_job"], display_multiplier=2)
            self.assertEqual(figures["forces"][0]["final_force"] * 2, load["display_load"])
            peak = await call("field_peaks", run_job=run["run_job"], field="Umag", part="WS-1", count=2)
            self.assertEqual({"WS-1"}, {p["instance"] for p in peak["largest"]})
            self.assertIn("Available", await call("field_peaks", _error=True, run_job=run["run_job"], field="Mises"))
            for of, key, extra in (("model", held["revision"], {"region": [0, 0, 10, 10]}), ("mesh", ready["mesh_job"], {}),
                                   ("result", run["run_job"], {"field": "Umag"})):
                image, caption = await call("view_picture", of=of, id=key, **extra)
                self.assertEqual(("image", "image/png"), (image.type, image.mimeType))
                self.assertGreater(len(image.data), 4000)
                self.assertTrue(caption.text)
            index = await call("result_index", run_job=run["run_job"])
            self.assertIsInstance(index["instances"][0]["nodes"], int)

            out = self.work / "curve.csv"
            await call("export_result", run_job=run["run_job"], kind="history_csv", path=str(out))
            self.assertGreater(out.stat().st_size, 100)
            self.assertIn("already exists", await call("export_result", _error=True, run_job=run["run_job"], kind="history_csv", path=str(out)))
            await call("export_result", run_job=run["run_job"], kind="input_deck", path=str(self.work / "deck.inp"))
            self.assertIn("*Heading", (self.work / "deck.inp").read_text()[:200].replace("*HEADING", "*Heading"))
            await call("save_original_drawing", revision_id=held["revision"], path=str(self.work / "copy.dxf"))
            self.assertEqual(Path(path).read_bytes(), (self.work / "copy.dxf").read_bytes())

            twin = await call("model_of_run", run_job=run["run_job"], name="Twin")
            self.assertEqual("Twin", twin["name"])
            variant = await call("copy_model", revision_id=held["revision"], name="Longer stroke")
            variant = await call("change_settings", revision_id=variant["revision"], changes={"door_stroke": 5})
            two = await call("prepare_analysis", revision_id=variant["revision"], model_path=str(self.work / "longer.aqmodel"))
            second = await call("submit_run", revision_id=variant["revision"], deck_job=two["deck_job"], document=two["document"], name="Longer")
            await call("wait_for_job", job=second["run_job"], seconds=90)
            both = await call("compare_runs", run_jobs=[run["run_job"], second["run_job"]])
            self.assertEqual({"door_stroke": [4, 5]}, both["different_settings"])
            self.assertTrue(both["forces_comparable"])
            self.assertEqual(2, (await call("list_runs"))["total"])
            self.assertEqual([], await call("list_activity"))
            found = await call("diagnose_run", run_job=run["run_job"])
            self.assertEqual([], found["errors"])
            self.assertIn("COMPLETED", (await call("read_log", job=run["run_job"], name="analysis.sta"))["text"])
            self.assertIn("finished", (await call("cancel_job", _error=True, job=run["run_job"])))

            files = await call("list_models", search="seal")
            self.assertTrue(any(i["kind"] == "model" for i in files["items"]))
            opened = await call("open_model_file", path=str(self.work / "seal.aqmodel"))
            self.assertEqual("Seal trial", opened["name"])
            shown = await call("delete_model", project=opened["project"])
            self.assertFalse(shown["deleted"])
            await call("archive_model", project=opened["project"])
            gone = await call("delete_model", project=opened["project"], confirm_name=opened["name"])
            self.assertTrue(gone["deleted"])
            self.assertGreater(len(await call("model_history", project=held["project"])), 5)
            settings = await call("change_app_settings", cpus=2)
            self.assertEqual(2, settings["settings"]["solver"]["cpus"])

        self.session(steps)

    def test_insertion_force_needs_no_walls(self):
        path = self.drawing("insertion.dxf", "m.add_lwpolyline([(0,0),(10,0),(10,10),(0,10)], close=True)\nm.add_line((-8,5),(-2,5),dxfattribs={'layer':'PANEL'})")

        async def steps(client, call):
            made = await call("import_drawing", path=path, simulation="insertion_force")
            self.assertEqual(made["simulation"], "insertion_force")
            settings = (await call("inspect_model", revision_id=made["revision"]))["settings"]
            self.assertIn("insertion_stroke", settings)
            self.assertNotIn("withdrawal_stroke", settings)

        self.session(steps)

    def test_holding_walls_and_two_material_split(self):
        path = self.drawing("holding.dxf", "m.add_lwpolyline([(0,0),(10,0),(10,10),(0,10)], close=True)\nm.add_line((-8,5),(-2,5),dxfattribs={'layer':'PANEL'})")

        async def steps(client, call):
            made = await call("import_drawing", path=path, simulation="holding_force")
            self.assertEqual("Completed", made["status"], made)
            walls = await call("set_holding_walls", revision_id=made["revision"], walls=[[[0, -1], [10, -1]], [[0, 11], [10, 11]]])
            self.assertEqual(2, sum(c["role"] == "vehicle_body" for c in walls["components"]))
            seal = walls["faces"][0]["component"]
            panel = next(c["id"] for c in walls["components"] if c["role"] != "vehicle_body" and c["id"] != seal)
            walls = await call("assign_roles", revision_id=walls["revision"], roles={seal: "seal", panel: "moving_panel"})
            cut = dict(revision_id=walls["revision"], face=walls["faces"][0]["id"], strokes=[[[5, -2], [5, 12]]])
            plan = await call("partition_region", **cut)
            self.assertFalse(plan["applied"])
            split = await call("partition_region", **cut, apply=True)
            self.assertEqual(2, len(split["faces"]))
            settings = (await call("inspect_model", revision_id=split["revision"]))["settings"]
            self.assertIn("withdrawal_stroke", settings)
            state = await call("check_readiness", revision_id=split["revision"])
            self.assertFalse(state["can_prepare"])
            self.assertTrue(all(f["message"] and f["fix_with"] for f in state["findings"]))

        self.session(steps)

    def test_clip_model_is_placed_and_matched_to_panel_holes(self):
        section = self.drawing("clip.dxf", "m.add_lwpolyline([(-5,0),(5,0),(5,6),(-5,6)], close=True)")
        panel = self.work / "panel.stp"
        subprocess.run([APP_PYTHON, "-c", "import gmsh, sys\ngmsh.initialize([]); gmsh.option.setNumber('General.Terminal', 0)\n"
                        "o = gmsh.model.occ; plate = [(3, o.addBox(-20, -6, -10, 40, 1, 180))]\n"
                        "holes = [(3, o.addCylinder(0, -7, z, 0, 3, 0, 3)) for z in (25, 75, 125)]\n"
                        "o.cut(plate, holes); o.synchronize(); gmsh.write(sys.argv[1]); gmsh.finalize()", str(panel)], check=True)

        async def steps(client, call):
            made = await call("import_drawing", path=section, simulation="clip_followability")
            roles = await call("assign_roles", revision_id=made["revision"], roles={made["components"][0]["id"]: "seal"})
            brought = await call("import_panel", revision_id=roles["revision"], path=str(panel))
            self.assertEqual(3, brought["holes"])
            clips = await call("set_clips", revision_id=brought["revision"], pitch=50, end_margin=20)
            self.assertEqual([25, 75, 125], [c["station"] for c in clips["clips"]])
            for item in clips["clips"]:
                self.assertIsNone(item["issue"])
                self.assertAlmostEqual(0, item["travel"][2], places=3)
                self.assertLess(item["travel"][1], -4)
            shifted = await call("place_part", revision_id=clips["revision"], part="panel", translate=[0, -2, 5], relative=True)
            self.assertAlmostEqual(5, shifted["clips"][0]["travel"][2], places=3)
            holes = await call("list_panel_holes", revision_id=shifted["revision"])
            one = await call("set_clips", revision_id=shifted["revision"], clips=[{"station": 30, "hole": holes[0]["id"]}])
            self.assertEqual(1, len(one["clips"]))
            image, _ = await call("view_picture", of="model", id=one["revision"], view="front")
            self.assertGreater(len(image.data), 4000)

        self.session(steps)

    def test_welt_and_otr_models_are_prepared(self):
        section = self.drawing("swept.dxf", "m.add_lwpolyline([(-5,0),(5,0),(5,6),(-5,6)], close=True)")

        async def steps(client, call):
            card = {"model": "neo_hookean", "color": "#446688", "density": 1.2e-9, "c10": 0.5, "d1": 0.02}
            await call("add_material", name="Swept rubber", card=card, source="Made up for this test")
            for kind in ("welt_followability", "otr_followability"):
                made = await call("import_drawing", path=section, simulation=kind, name=kind)
                row = await call("assign_roles", revision_id=made["revision"], roles={made["components"][0]["id"]: "seal"})
                row = await call("assign_material_by_name", revision_id=row["revision"], faces=[made["faces"][0]["id"]], name="Swept rubber")
                row = await call("change_settings", revision_id=row["revision"], changes={
                    "mesh_size": 2, "lengthwise_size": 5, "bend_radius": 60, "seal_length": 110})
                if kind == "otr_followability":
                    base = [e["id"] for e in await call("seal_edges", revision_id=row["revision"]) if e["start"][1] == e["end"][1] == 0]
                    row = await call("select_mounting_edges", revision_id=row["revision"], edges=base)
                else:
                    row = await call("change_settings", revision_id=row["revision"], changes={"bend_direction": "up", "end_angle": 60})
                    self.assertEqual("up", (await call("inspect_model", revision_id=row["revision"]))["settings"]["bend_direction"]["value"])
                ready = await call("prepare_analysis", revision_id=row["revision"], model_path=str(self.work / (kind + ".aqmodel")))
                self.assertTrue(ready["ready"], ready)
                self.assertGreater(ready["fixed_nodes"], 0)
                image, _ = await call("view_picture", of="mesh", id=ready["mesh_job"])
                self.assertGreater(len(image.data), 4000)

        self.session(steps)

    def test_step_file_is_converted(self):
        step = self.work / "block.stp"
        subprocess.run([APP_PYTHON, "-c", "import gmsh, sys\ngmsh.initialize([]); gmsh.option.setNumber('General.Terminal', 0)\n"
                        "gmsh.model.occ.addBox(0, 0, 0, 20, 10, 10); gmsh.model.occ.synchronize(); gmsh.write(sys.argv[1]); gmsh.finalize()",
                        str(step)], check=True)

        async def steps(client, call):
            out = self.work / "block.inp"
            made = await call("convert_step", path=str(step), size=4, save_as=str(out))
            self.assertEqual("completed", made["state"])
            self.assertEqual(0, made["mesh"][0]["quality_low"])
            self.assertIn("*Element, type=C3D10H", out.read_text())
            # The same request again returns the finished mesh at once.
            started = time.monotonic()
            again = await call("convert_step", part=made["part"], save_as=str(self.work / "again.inp"))
            self.assertLess(time.monotonic() - started, 4)
            self.assertEqual(made["mesh"], again["mesh"])
            other = await call("convert_step", part=made["part"], size=5, element="R3D3")
            self.assertEqual(("completed", 2.5), (other["state"], other["settings"]["shortest"]))
            for of in ("step_cad", "step_mesh"):
                image, _ = await call("view_picture", of=of, id=made["part"])
                self.assertGreater(len(image.data), 4000)
            self.assertEqual(1, len((await call("step_parts"))["parts"]))
            await call("delete_step_part", part=made["part"])
            self.assertEqual([], (await call("step_parts"))["parts"])
            self.assertTrue(step.exists() and out.exists())

        self.session(steps)


if __name__ == "__main__":
    unittest.main(verbosity=2)
