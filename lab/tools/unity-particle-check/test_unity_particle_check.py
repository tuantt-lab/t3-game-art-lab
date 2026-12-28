from pathlib import Path
from contextlib import redirect_stderr
import io
import json
import subprocess
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import patch


CLI = Path(__file__).with_name("particles.py")
sys.path.insert(0, str(CLI.parent))
import particles  # noqa: E402
from unity_assets import Project  # noqa: E402

DIRECTIVES = "%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n"
NULL = "{fileID: 0}"
BUILTIN = "0000000000000000f000000000000000"
MATERIAL = "a" * 32
TEXTURE = "b" * 32
PACKAGE = "c" * 32
MISSING = "d" * 32
SCRIPT = "7" * 32


def ref(file_id=0, guid=None):
    return f"{{fileID: {file_id}, guid: {guid}, type: 2}}" if guid else f"{{fileID: {file_id}}}"


def record(cls, record_id, kind, body, stripped=False):
    marker = " stripped" if stripped else ""
    return f"--- !u!{cls} &{record_id}{marker}\n{kind}:\n{body}"


def game_object(file_id, name, parent=0, active=1, components="[]"):
    return (record(1, file_id, "GameObject", f"  m_Name: {name}\n  m_IsActive: {active}\n  m_Component: {components}\n")
            + record(4, file_id + 1, "Transform", f"  m_GameObject: {ref(file_id)}\n  m_Father: {ref(parent)}\n"))


def particle(owner, loop=0, awake=1, limit=1000, burst=False, trails=0, lights=0):
    burst_data = "1\n    m_Bursts:\n    - time: 0\n      cycleCount: 1" if burst else "0\n    m_Bursts: []"
    return record(198, owner + 2, "ParticleSystem", (
        f"  m_GameObject: {ref(owner)}\n  lengthInSec: 0x3f800000(1)\n"
        f"  looping: {loop}\n  playOnAwake: {awake}\n  InitialModule:\n    maxNumParticles: {limit}\n"
        f"  EmissionModule:\n    enabled: 1\n    rateOverTime:\n      minMaxState: 0\n      scalar: {0 if burst else 10}\n"
        "    rateOverDistance:\n      minMaxState: 0\n      scalar: 0\n"
        f"    m_BurstCount: {burst_data}\n  TrailModule:\n    enabled: {trails}\n  LightsModule:\n    enabled: {lights}\n"))


def renderer(owner, mode=0, material=None, enabled=1, mesh=None, trail=None, list_indent=2):
    material_rect = "\n".join(" " * list_indent + "- " + target for target in (material or NULL, trail or NULL))
    meshes = "".join(f"  m_Mesh{index or ''}: {mesh if not index and mesh else NULL}\n" for index in range(4))
    return record(199, owner + 3, "ParticleSystemRenderer", (
        f"  m_GameObject: {ref(owner)}\n  m_Enabled: {enabled}\n  m_RenderMode: {mode}\n"
        "  m_SortingLayerID: 14\n  m_SortingOrder: -2\n  m_SortMode: 1\n  m_SortingFudge: 0.25\n"
        f"  m_Materials:\n{material_rect}\n{meshes}"))


class PrefabTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "Assets" / "effect.prefab"
        self.path.parent.mkdir()

    def cli(self, content, *args, code=0):
        data = (DIRECTIVES + content).encode("utf-8") if isinstance(content, str) else content
        self.path.write_bytes(data)
        done = subprocess.run([sys.executable, str(CLI), str(self.path), *map(str, args), "--json"],
                              text=True, encoding="utf-8", capture_output=True, timeout=15)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return json.loads(done.stdout)

    def asset(self, name, guid, data=""):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")
        path.with_suffix(path.suffix + ".meta").write_text(f"fileFormatVersion: 2\nguid: {guid}\n", encoding="utf-8")

    def test_reads_local_fields_without_flagging_builtin_or_blank_unused_trail(self):
        result = self.cli(game_object(10, "'Root ''FX'''") + game_object(20, '"Lửa # glow"', 11)
                          + particle(20, loop=1, awake=0) + renderer(20, material=ref(100, BUILTIN), list_indent=4),
                          "--project", self.root)
        effect, = result["systems"]
        self.assertEqual(effect["path"], ["Root 'FX'", "Lửa # glow"])
        self.assertEqual((effect["looping"], effect["duration"], effect["max_particles"], effect["play_on_awake"]),
                         (True, 1, 1000, False))
        self.assertEqual(effect["emission"]["mode"], "rate")
        render, = effect["renderers"]
        self.assertEqual((render["mode"], render["materials"][0]["status"]), ("Billboard", "builtin"))
        self.assertEqual((render["sorting"]["order"], render["sorting"]["fudge"]), (-2, 0.25))

    def test_flags_only_supported_one_shot_and_visible_renderer_problems(self):
        result = self.cli(game_object(10, "Burst") + particle(10, burst=True)
                          + game_object(20, "Loop", 11) + particle(20, loop=1, limit=12000)
                          + renderer(20, mode=4) + game_object(30, "Lights", 11)
                          + particle(30, trails=0, lights=1) + renderer(30, mode=5)
                          + game_object(40, "Off", 11, active=0) + particle(40, loop=1, limit=20000)
                          + renderer(40), code=1)
        self.assertEqual({item["code"] for item in result["findings"]},
                         {"loop-in-one-shot", "high-particle-limit", "empty-material", "renderer-no-mesh"})
        self.assertTrue(all(item["path"] == ["Burst", "Loop"] for item in result["findings"]))
        self.assertEqual(result["systems"][0]["emission"]["mode"], "burst")
        top_loop = game_object(10, "Ambient") + particle(10, loop=1)
        self.cli(top_loop)
        self.assertEqual(self.cli(top_loop, "--one-shot", code=1)["findings"][0]["code"], "loop-in-one-shot")

    def test_scripts_and_legacy_component_entry(self):
        script = record(114, 18, "MonoBehaviour", "  m_GameObject: {fileID: 10}\n  m_Script: {fileID: 0}\n")
        report = self.cli(game_object(10, "Scripted", components="\n  - 4: {fileID: 11}\n  - component: {fileID: 0}")
                          + script, code=1)
        actual = {item["code"]: item["severity"] for item in report["findings"]}
        self.assertEqual(actual, {"missing-script": "error", "empty-component-slot": "warn"})

    def test_loop_check_skips_sub_emitters_of_enabled_modules(self):
        for enabled in (0, 1):
            prefab = (game_object(10, "Burst") + particle(10, burst=True)
                      + f"  SubModule:\n    enabled: {enabled}\n    subEmitters:\n    - emitter: {ref(22)}\n"
                      + game_object(20, "Sub", 11) + particle(20, loop=1)
                      + game_object(30, "Independent", 11) + particle(30, loop=1))
            for args in ((), ("--one-shot",)):
                with self.subTest(enabled=enabled, args=args):
                    result = self.cli(prefab, *args, code=1)
                    expected = [32] if enabled else [22, 32]
                    self.assertEqual([item["file_id"] for item in result["findings"]
                                      if item["code"] == "loop-in-one-shot"], expected)
                    systems = {system["file_id"]: system for system in result["systems"]}
                    self.assertEqual(systems[22]["is_sub_emitter"], bool(enabled))
                    self.assertFalse(systems[32]["is_sub_emitter"])

    def test_reports_material_texture_and_script_guids_only_with_project(self):
        self.asset("Assets/Particle.mat", MATERIAL, DIRECTIVES + record(21, 2100000, "Material", (
            "  m_SavedProperties:\n    m_TexEnvs:\n    - _MainTex:\n"
            f"        m_Texture: {ref(2800000, TEXTURE)}\n    - _Optional:\n        m_Texture: {NULL}\n")))
        self.asset("Packages/com.example.fx/package.mat", PACKAGE)
        (self.root / "Packages/manifest.json").write_text('{"dependencies":{}}', encoding="utf-8")
        (self.root / "Packages/packages-lock.json").write_text('{"dependencies":{}}', encoding="utf-8")
        script = record(114, 18, "MonoBehaviour", f"  m_GameObject: {{fileID: 10}}\n  m_Script: {ref(11500000, SCRIPT)}\n")
        prefab = (game_object(10, "Root") + particle(10) + renderer(10, material=ref(2100000, MATERIAL)) + script
                  + game_object(20, "Child", 11) + particle(20) + renderer(20, material=ref(2100000, MISSING))
                  + game_object(30, "Packaged", 11) + particle(30) + renderer(30, material=ref(2100000, PACKAGE)))
        self.cli(prefab)
        report = self.cli(prefab, "--project", self.root, code=1)
        self.assertEqual({item["code"] for item in report["findings"]},
                         {"unresolved-material-guid", "unresolved-texture-guid", "unresolved-script-guid"})
        self.assertEqual(report["systems"][2]["renderers"][0]["materials"][0]["status"], "package")
        self.asset("Assets/Texture.png", TEXTURE)
        self.asset("Assets/Controller.cs", SCRIPT)
        self.asset("Assets/Secondary.mat", MISSING, DIRECTIVES + record(21, 2100000, "Material", "  m_Name: Secondary\n"))
        report = self.cli(prefab, "--project", self.root)
        texture, = report["systems"][0]["renderers"][0]["materials"][0]["textures"]
        self.assertEqual((texture["property"], texture["status"]), ("_MainTex", "asset"))

    def test_unavailable_package_keeps_unknown_guids_informational(self):
        packages = self.root / "Packages"
        packages.mkdir()
        (packages / "manifest.json").write_text('{"dependencies":{"com.example.fx":"1.0.0"}}', encoding="utf-8")
        prefab = game_object(10, "Root") + particle(10) + renderer(10, material=ref(2100000, PACKAGE))
        result = self.cli(prefab, "--project", self.root)
        self.assertEqual(result["systems"][0]["renderers"][0]["materials"][0]["status"], "unchecked")
        self.assertIn("coverage is incomplete", result["limits"][0]["scope"])
        (packages / "packages-lock.json").write_text(
            '{"dependencies":{"com.example.fx":{"version":"1.0.0","source":"registry"}}}', encoding="utf-8")
        self.asset("Library/PackageCache/com.example.fx@cache/model.mat", PACKAGE)
        (self.root / "Library/PackageCache/com.example.fx@cache/package.json").write_text(
            '{"version":"1.0.0","name":"com.example.fx"}', encoding="utf-8")
        result = self.cli(prefab, "--project", self.root)
        self.assertEqual(result["systems"][0]["renderers"][0]["materials"][0]["status"], "package")
        self.assertEqual(result["limits"], [])

    def test_guid_index_keeps_folder_metadata_and_skips_orphan_metadata(self):
        folder = self.path.parent / "Nested"
        folder.mkdir()
        (folder.parent / "Nested.meta").write_bytes(
            b"fileFormatVersion: 2\r\n# header\r\nguid: " + MATERIAL.upper().encode("ascii")
            + b"\r\n" + b"x" * 12000)
        (folder / "Orphan.png.meta").write_text(f"guid: {MISSING}\n", encoding="utf-8")
        index = Project(self.root)
        self.assertEqual(index.resolve(MATERIAL), ("asset", folder.resolve()))
        self.assertEqual(index.resolve(MISSING), ("unresolved", None))

    def test_index_progress_goes_once_to_stderr(self):
        ready = Event()
        output = io.StringIO()

        def capture(*args, **kwargs):
            print(*args, **kwargs)
            ready.set()

        def delayed_index(path):
            self.assertTrue(ready.wait(2))
            return path

        with (redirect_stderr(output), patch.object(particles, "INDEX_PROGRESS_DELAY", 0),
              patch.object(particles, "Project", side_effect=delayed_index),
              patch.object(particles, "print", side_effect=capture, create=True)):
            self.assertEqual(particles.index_project(self.root), self.root)
        self.assertEqual(output.getvalue().splitlines(), ["Indexing Unity project GUIDs; still reading .meta files."])

    def test_nested_and_variant_overrides_are_reported_as_unchecked(self):
        def instance(parent):
            return record(1001, 100, "PrefabInstance", (
                f"  m_Modification:\n    m_TransformParent: {ref(parent)}\n"
                "    m_Modifications:\n    - target: {fileID: 12}\n      propertyPath: looping\n      value: 0\n"
                f"  m_SourcePrefab: {ref(100100000, MISSING)}\n"))

        variant = self.cli(instance(0) + record(198, 999, "ParticleSystem", "  m_PrefabInstance: {fileID: 100}\n", True))
        self.assertEqual(variant["systems"], [])
        self.assertIn("Prefab variant root", variant["limits"][0]["scope"])
        nested = self.cli(game_object(10, "Root") + instance(11)
                          + record(4, 101, "Transform", "  m_PrefabInstance: {fileID: 100}\n", True)
                          + game_object(20, "Added", 101) + particle(20, loop=1, limit=20000) + renderer(20),
                          "--one-shot")
        self.assertIn("Nested prefab", nested["limits"][0]["scope"])
        self.assertEqual(nested["limits"][0]["path"], ["Root"])
        self.assertEqual(nested["systems"][0]["path"], ["(unresolved parent)", "Added"])

    def test_binary_and_malformed_text_have_short_errors(self):
        self.assertIn("binary", self.cli(b"\0\x01\x03\xff", code=2)["error"])
        for fixture in ("--- !u!198 &2", game_object(10, "Root") + "--- !u!199 &",
                        game_object(10, "Root") * 2, game_object(10, "Root", 11) + particle(10),
                        game_object(10, "Root") + particle(10) + renderer(10, material="{fileID: 2100000")):
            with self.subTest(fixture=fixture[-50:]):
                self.assertIn("error", self.cli(fixture, code=2))
