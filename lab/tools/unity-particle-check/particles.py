"""Inspect particle systems in Unity text prefabs without opening the Editor."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys
from threading import Timer

from unity_assets import Project
from unity_yaml import (UnityYamlError, Value, boolean, integer, load_objects, local_id, number,
                        reference, scalar, string)


RENDER_MODE = ["Billboard", "Stretch", "HorizontalBillboard", "VerticalBillboard", "Mesh", "None"]
SORT_MODE = ["None", "Distance", "OldestInFront", "YoungestInFront", "Depth", "DistanceReverse", "DepthReverse"]
MESH_FIELDS = ("m_Mesh", "m_Mesh1", "m_Mesh2", "m_Mesh3")
DEFAULT_LIMIT = 10000
INDEX_PROGRESS_DELAY = 3


def fields(obj, name):
    return obj.get(name, Value("")).fields()


def items(obj, name):
    value = obj.get(name)
    return value.items() if value is not None else None


def enum_name(value, labels):
    return labels[value] if value is not None and 0 <= value < len(labels) else None


def linked(obj):
    return obj.stripped or any((target := reference(obj.fields.get(key))) and not target.null
                               for key in ("m_CorrespondingSourceObject", "m_PrefabParentObject", "m_PrefabInstance"))


class Hierarchy:
    def __init__(self, objects):
        self.objects = objects
        self.components = defaultdict(list)
        self.transforms = {}
        for obj in objects.values():
            owner = local_id(obj.fields.get("m_GameObject"))
            if owner:
                self.components[owner].append(obj)
                if obj.kind in ("Transform", "RectTransform"):
                    self.transforms[owner] = obj

    def object_chain(self, owner):
        chain, visited = [], set()
        while owner:
            obj = self.objects.get(owner)
            if obj is None or obj.kind != "GameObject" or linked(obj):
                return chain, False
            if owner in visited:
                raise UnityYamlError(f"cycle in local Transform hierarchy of GameObject {owner}")
            visited.add(owner)
            chain.append(obj)
            transform = self.transforms.get(owner)
            if transform is None or linked(transform):
                return chain, False
            parent = local_id(transform.fields.get("m_Father"))
            if parent == 0:
                return chain, True
            parent_obj = self.objects.get(parent)
            if parent_obj is None or parent_obj.kind not in ("Transform", "RectTransform") or linked(parent_obj):
                return chain, False
            owner = local_id(parent_obj.fields.get("m_GameObject"))
        return chain, False

    @staticmethod
    def path(owner, chain, complete):
        names = [string(scalar(obj.fields, "m_Name")) or f"GameObject &{obj.file_id}" for obj in reversed(chain)]
        if not names:
            return [f"GameObject &{owner}" if owner else "(unresolved GameObject)"]
        return names if complete else ["(unresolved parent)", *names]


def emission_report(particle):
    emission = fields(particle, "EmissionModule")
    enabled = boolean(emission, "enabled")

    def constant(key):
        curve = fields(emission, key)
        return number(curve, "scalar") if integer(curve, "minMaxState") == 0 else None

    time_rate, distance_rate = constant("rateOverTime"), constant("rateOverDistance")
    bursts = items(emission, "m_Bursts")
    count = len(bursts) if bursts is not None else None
    saved_count = integer(emission, "m_BurstCount")
    if count is not None and saved_count is not None and saved_count != count:
        # Some versions retain cached counts. Only use consistent evidence for advice.
        count = None
    mode = "unknown"
    single = False
    if enabled is False:
        mode = "disabled"
    elif enabled is True and count is not None:
        if time_rate == 0 and distance_rate == 0:
            mode = "burst" if count else "zero constant rates"
            if count == 1:
                burst = bursts[0].fields()
                single = integer(burst, "cycleCount") == 1
        elif any(rate is not None and rate > 0 for rate in (time_rate, distance_rate)):
            mode = "rate and burst" if count else "rate"
        else:
            mode = "burst or curve/rate" if count else "curve/rate"
    return {"enabled": enabled, "mode": mode, "burst_count": count, "rate_over_time": time_rate,
            "rate_over_distance": distance_rate}, single


class Audit:
    def __init__(self, path, objects, project, particle_limit, one_shot):
        self.path = path
        self.hierarchy = Hierarchy(objects)
        self.project = project
        self.limit = particle_limit
        self.one_shot = one_shot
        self.findings = []
        self.limits = []
        self.renderers = defaultdict(list)
        self.systems = []
        self.sub_emitters = set()
        for obj in objects.values():
            if obj.kind == "ParticleSystemRenderer":
                self.renderers[local_id(obj.fields.get("m_GameObject"))].append(obj)
            elif obj.kind == "ParticleSystem" and not linked(obj):
                module = fields(obj.fields, "SubModule")
                if boolean(module, "enabled") is True:
                    for entry in items(module, "subEmitters") or []:
                        emitter = local_id(entry.fields().get("emitter"))
                        if emitter and emitter != obj.file_id:
                            self.sub_emitters.add(emitter)

    def finding(self, severity, code, path, obj, message, **details):
        self.findings.append({"severity": severity, "code": code, "path": path, "file_id": obj.file_id,
                              "message": message, **details})

    def ref_report(self, target, kind, location, obj, label, check=True):
        if target is None:
            return None, None
        data = {"file_id": target.file_id, "guid": target.guid, "status": "null" if target.null else "local"}
        asset = None
        if target.guid:
            status = "not checked"
            if self.project is not None:
                status, asset = self.project.resolve(target.guid)
                if status == "unresolved" and check:
                    action = {"material": "Restore its asset and .meta file or reassign the material.",
                              "texture": "Restore its asset and .meta file or clear or replace the texture slot.",
                              "sprite": "Restore its asset and .meta file or reassign the sprite.",
                              "script": "Restore its asset and .meta file or reassign the script."}[kind]
                    self.finding("warn", f"unresolved-{kind}-guid", location, obj,
                                 f"{label} refers to {target.guid}, which has no matching asset in the project index. "
                                 + action, guid=target.guid)
            data["status"] = status
            if asset:
                data["asset"] = asset.relative_to(self.project.root).as_posix()
        return data, asset

    def inspect_scripts(self, obj):
        owner = local_id(obj.fields.get("m_GameObject"))
        chain, complete = self.hierarchy.object_chain(owner)
        path = self.hierarchy.path(owner, chain, complete)
        if linked(obj) or not complete:
            return
        script = reference(obj.fields.get("m_Script"))
        if script is None:
            self.limits.append({"file_id": obj.file_id, "path": path, "scope": "MonoBehaviour script field unavailable"})
        elif script.null:
            self.finding("error", "missing-script", path, obj, "The local MonoBehaviour has an explicit null m_Script. "
                         "Reassign its script or remove the empty component in Unity.")
        else:
            self.ref_report(script, "script", path, obj, "m_Script")

    def inspect_instance(self, obj):
        if obj.kind == "Prefab" and not any(key in obj.fields for key in ("m_ParentPrefab", "m_SourcePrefab")):
            return
        source = reference(obj.fields.get("m_SourcePrefab", obj.fields.get("m_ParentPrefab")))
        if obj.kind == "Prefab" and (source is None or source.null):
            return
        modification = fields(obj.fields, "m_Modification")
        parent = local_id(modification.get("m_TransformParent"))
        parent_obj = self.hierarchy.objects.get(parent)
        owner = local_id(parent_obj.fields.get("m_GameObject")) if parent_obj else None
        chain, complete = self.hierarchy.object_chain(owner)
        origin = self.hierarchy.path(owner, chain, complete) if owner else []
        category = "Prefab variant root" if parent == 0 else "Nested prefab" if parent else "Prefab instance"
        self.limits.append({"file_id": obj.file_id, "path": origin, "source_guid": source.guid if source else None,
                            "scope": f"{category}: source objects and overrides were not applied"})

    def inspect_components(self, game_object):
        if linked(game_object):
            return
        owner = game_object.file_id
        chain, complete = self.hierarchy.object_chain(owner)
        if not complete:
            return
        empty = []
        for index, item in enumerate(items(game_object.fields, "m_Component") or []):
            props = item.fields()
            target = props.get("component")
            if target is None and len(props) == 1:
                key = next(iter(props))
                if key.isdigit():
                    target = props[key]
            if local_id(target) == 0:
                empty.append(index)
        if empty:
            self.finding("warn", "empty-component-slot", self.hierarchy.path(owner, chain, complete), game_object,
                         f"Component slots {empty} have no target. In Unity, check whether a missing script should "
                         "be restored or its slot removed.")

    def inspect_renderer(self, obj, system, path, check):
        values = obj.fields
        enabled = boolean(values, "m_Enabled")
        mode = integer(values, "m_RenderMode")
        sort = integer(values, "m_SortMode")
        trails, lights = system["trails"], system["lights"]
        material_list = items(values, "m_Materials")
        materials = None if material_list is None else [reference(value) for value in material_list]
        geometry = mode is not None and 0 <= mode <= 4
        report = {"file_id": obj.file_id, "enabled": enabled, "mode": enum_name(mode, RENDER_MODE), "mode_id": mode,
                  "sorting": {"mode": enum_name(sort, SORT_MODE), "mode_id": sort,
                              "layer_id": integer(values, "m_SortingLayerID"), "layer": integer(values, "m_SortingLayer"),
                              "order": integer(values, "m_SortingOrder"), "fudge": number(values, "m_SortingFudge")},
                  "materials": None if materials is None else []}
        if enabled is True and mode == 5 and trails is False:
            report["note"] = "Render Mode None intentionally disables particle geometry." if lights else (
                "Render Mode None disables particle geometry; no trails are enabled.")
        mesh = [reference(values.get(key)) for key in MESH_FIELDS]
        if (check and enabled is True and mode == 4 and trails is False
                and all(target is not None and target.null for target in mesh)):
            self.finding("warn", "renderer-no-mesh", path, obj, "The enabled renderer is in Mesh mode with all "
                         "serialized mesh slots null and trails off. Assign a mesh or choose a billboard mode "
                         "if this system should draw.")
        if materials is None:
            return report
        # Unity writes the particle material first and may keep a null trail slot when trails are off.
        if check and enabled is True and geometry and (not materials or (materials[0] and materials[0].null)):
            self.finding("warn", "empty-material", path, obj, "The enabled particle renderer has an empty particle "
                         "material slot. Assign a material in the Inspector if it is not supplied at runtime.", slot=0)
        missing_trail_material = not materials or (len(materials) >= 2 and materials[1] and materials[1].null)
        if check and enabled is True and trails is True and missing_trail_material:
            self.finding("warn", "empty-material", path, obj, "Trails are enabled and the serialized trail material "
                         "slot is null. Assign a trail material if it is not supplied at runtime.", slot=1)
        for index, target in enumerate(materials):
            used = (index == 0 and geometry) or (index == 1 and trails is True)
            label = f"m_Materials[{index}]"
            row, asset = self.ref_report(target, "material", path, obj, label, check and enabled is True and used)
            report["materials"].append(row)
            if asset and check and enabled is True and used:
                texture_refs, failure = self.project.textures(asset)
                if failure:
                    self.limits.append({"file_id": obj.file_id, "path": path,
                                        "scope": f"{label} texture slots were not read ({failure})"})
                for key, ref in texture_refs:
                    texture, _ = self.ref_report(ref, "texture", path, obj, f"{label} / {asset.name} / {key}")
                    row.setdefault("textures", []).append({"property": key, **texture})
        return report

    def inspect_system(self, obj):
        particle = obj.fields
        owner = local_id(particle.get("m_GameObject"))
        chain, complete = self.hierarchy.object_chain(owner)
        path = self.hierarchy.path(owner, chain, complete)
        if linked(obj):
            self.limits.append({"file_id": obj.file_id, "path": path, "scope": "Inherited or stripped ParticleSystem record"})
            return
        active = complete and all(boolean(member.fields, "m_IsActive") is True for member in chain)
        if not complete:
            self.limits.append({"file_id": obj.file_id, "path": path,
                                "scope": "Local values only; inherited or unresolved GameObject hierarchy"})
        emission, single = emission_report(particle)
        playback = boolean(particle, "playOnAwake")
        maximum = integer(fields(particle, "InitialModule"), "maxNumParticles")
        loop = boolean(particle, "looping")
        is_sub_emitter = obj.file_id in self.sub_emitters
        row = {"file_id": obj.file_id, "path": path, "hierarchy_complete": complete, "active_at_load": active if complete else None,
               "looping": loop, "duration": number(particle, "lengthInSec"), "max_particles": maximum,
               "play_on_awake": playback, "is_sub_emitter": is_sub_emitter, "emission": emission,
               "trails": boolean(fields(particle, "TrailModule"), "enabled"),
               "lights": boolean(fields(particle, "LightsModule"), "enabled"), "renderers": [], "sprites": []}
        self.systems.append(row)
        if active and maximum is not None and maximum >= self.limit:
            self.finding("warn", "high-particle-limit", path, obj, f"Max Particles is {maximum}, at or above the "
                         f"review threshold of {self.limit}. Check actual counts in the Profiler and lower the cap if unused.")
        if active and not is_sub_emitter and loop is True and playback is True and emission["enabled"] is True:
            ancestor = None
            for parent in chain[1:]:
                for system in self.hierarchy.components[parent.file_id]:
                    if (system.kind == "ParticleSystem" and not linked(system) and boolean(system.fields, "looping") is False
                            and boolean(system.fields, "playOnAwake") is True and emission_report(system.fields)[1]):
                        ancestor = string(scalar(parent.fields, "m_Name")) or f"GameObject &{parent.file_id}"
                        break
                if ancestor:
                    break
            if self.one_shot or ancestor:
                reason = f"under the single-burst parent {ancestor!r}" if ancestor else "in this declared one-shot prefab"
                self.finding("warn", "loop-in-one-shot", path, obj, f"This looping system starts automatically {reason}. "
                             "Verify that it is stopped explicitly, or turn off Looping for one-shot playback.")
        if active and loop is False and single:
            row["single_burst"] = True
        for renderer in self.renderers.get(owner, []) if owner else []:
            if linked(renderer):
                self.limits.append({"file_id": renderer.file_id, "path": path, "scope": "Inherited renderer settings"})
            else:
                row["renderers"].append(self.inspect_renderer(renderer, row, path, active))
        uv = fields(particle, "UVModule")
        if boolean(uv, "enabled") is True and integer(uv, "mode") == 1:
            for index, value in enumerate(items(uv, "sprites") or []):
                target = reference(value.fields().get("sprite"))
                ref, _ = self.ref_report(target, "sprite", path, obj, f"UVModule.sprites[{index}]", active)
                row["sprites"].append(ref)

    def run(self):
        for obj in self.hierarchy.objects.values():
            if obj.kind == "ParticleSystem":
                self.inspect_system(obj)
            elif obj.kind == "MonoBehaviour":
                self.inspect_scripts(obj)
            elif obj.kind == "GameObject":
                self.inspect_components(obj)
            elif obj.class_id == 1001:
                self.inspect_instance(obj)
        stripped = [obj.file_id for obj in self.hierarchy.objects.values() if obj.stripped]
        if stripped:
            self.limits.append({"scope": "Stripped references were not dereferenced", "file_ids": stripped})
        if self.project is None:
            self.limits.append({"scope": "Project GUID checks require --project"})
        elif self.project.incomplete:
            self.limits.append({"scope": "Unresolved GUIDs were not flagged because project or package coverage is incomplete",
                                "details": sorted(self.project.incomplete)})
        return {"file": str(self.path), "systems": self.systems, "findings": self.findings, "limits": self.limits}


def print_report(report):
    print(f"{report['file']}: {len(report['systems'])} locally serialized ParticleSystem(s)")
    for system in report["systems"]:
        sub_emitter = " [sub-emitter]" if system["is_sub_emitter"] else ""
        print(f"  {' / '.join(system['path'])} (&{system['file_id']}): loop={system['looping']}, "
              f"duration={system['duration']}, max={system['max_particles']}, play on awake={system['play_on_awake']}, "
              f"emission={system['emission']['mode']}{sub_emitter}")
        for renderer in system["renderers"]:
            materials = renderer["materials"]
            refs = [(row["guid"] or row["status"]) if row else "unknown" for row in materials] if materials is not None else "unknown"
            print(f"    renderer &{renderer['file_id']}: enabled={renderer['enabled']}, mode={renderer['mode'] or renderer['mode_id']}, "
                  f"materials={refs}, sorting={renderer['sorting']}")
            if "note" in renderer:
                print(f"    {renderer['note']}")
    for item in report["findings"]:
        print(f"{item['severity']} [{item['code']}] {' / '.join(item['path'])} (&{item['file_id']}): {item['message']}")
    for item in report["limits"]:
        where = f" (&{item['file_id']})" if "file_id" in item else ""
        print(f"NOT CHECKED{where}: {item['scope']}")
        for detail in item.get("details", []):
            print(f"  {detail}")


def index_project(path):
    def show_progress():
        print("Indexing Unity project GUIDs; still reading .meta files.", file=sys.stderr, flush=True)

    timer = Timer(INDEX_PROGRESS_DELAY, show_progress)
    timer.start()
    try:
        return Project(path)
    finally:
        timer.cancel()
        timer.join()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefab", type=Path)
    parser.add_argument("--project", type=Path, help="Unity project root for optional GUID checks")
    parser.add_argument("--one-shot", action="store_true", help="declare the prefab a one-shot effect")
    parser.add_argument("--particle-limit", type=int, default=DEFAULT_LIMIT, help="review particle caps at or above this value (default 10000)")
    parser.add_argument("--json", action="store_true", help="print a JSON report to stdout")
    args = parser.parse_args(argv)
    if args.particle_limit < 1:
        parser.error("--particle-limit must be positive")
    try:
        objects = load_objects(args.prefab)
        project = index_project(args.project) if args.project else None
        report = Audit(args.prefab, objects, project, args.particle_limit, args.one_shot).run()
    except (OSError, ValueError) as error:
        if args.json:
            print(json.dumps({"file": str(args.prefab), "error": str(error)}, ensure_ascii=False))
        else:
            print(f"{args.prefab}: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print_report(report)
    return int(bool(report["findings"]))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
