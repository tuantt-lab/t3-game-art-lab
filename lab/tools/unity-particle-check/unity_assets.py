"""Resolve material and texture references using a Unity project's metadata."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re

from unity_yaml import UnityYamlError, Value, load_objects, reference, scalar, string


META_GUID = re.compile(rb"guid:[ \t]*([0-9a-fA-F]{32})[ \t]*(?:\r?\n)?$")
META_HEADER_LIMIT = 8192
BUILTIN = {"0000000000000000e000000000000000", "0000000000000000f000000000000000"}


def read_meta_guid(path):
    # Unity writes the GUID near the start, before importer settings.
    with path.open("rb", buffering=256) as stream:
        remaining = META_HEADER_LIMIT
        while remaining:
            data = stream.readline(remaining)
            if not data:
                break
            remaining -= len(data)
            for line in data.splitlines():
                if match := META_GUID.fullmatch(line):
                    return match[1].decode("ascii").lower()
    return None


def dependencies(path):
    if not path.is_file():
        return None
    root = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(root, dict) or not isinstance(root.get("dependencies"), dict):
        raise ValueError(f"{path.name}: expected a dependencies map")
    return root["dependencies"]


class Project:
    def __init__(self, path):
        self.root = path.resolve()
        assets = self.root / "Assets"
        if not assets.is_dir():
            raise ValueError(f"{path}: expected a Unity project folder containing Assets")
        self.assets = {}
        self.package_guids = set()
        self.incomplete = set()
        self.texture_cache = {}
        packages = self.root / "Packages"
        cache = self.root / "Library" / "PackageCache"
        for root in (assets, packages, cache):
            if root.is_dir():
                self.scan(root, root != assets)
        self.check_package_coverage(packages, cache)

    def scan(self, root, package):
        def scan_error(error):
            self.incomplete.add(f"could not read all metadata under {root.name} ({error.strerror})")

        for folder, dirs, files in os.walk(root, onerror=scan_error):
            dirs[:] = [name for name in dirs if not name.startswith(".")]
            siblings = set(files).union(dirs)
            folded_siblings = None
            directory = Path(folder)
            links = [name for name in dirs if (directory / name).is_symlink()]
            if links:
                self.incomplete.add(f"linked directories under {root.name} require the Editor for complete GUID coverage")
                dirs[:] = [name for name in dirs if name not in links]
            for name in files:
                if not name.endswith(".meta") or name.startswith("."):
                    continue
                asset_name = name[:-5]
                if asset_name not in siblings:
                    if os.name != "nt":
                        continue
                    if folded_siblings is None:
                        folded_siblings = {os.path.normcase(sibling) for sibling in siblings}
                    if os.path.normcase(asset_name) not in folded_siblings:
                        continue
                try:
                    guid = read_meta_guid(directory / name)
                    if guid is None:
                        self.incomplete.add(f"one or more .meta files under {root.name} have no readable GUID")
                    elif package:
                        self.package_guids.add(guid)
                    else:
                        self.assets.setdefault(guid, directory / asset_name)
                except OSError as error:
                    scan_error(error)

    def check_package_coverage(self, packages, cache):
        try:
            manifest = dependencies(packages / "manifest.json")
            lock = dependencies(packages / "packages-lock.json")
            if manifest is None and lock is None:
                if packages.is_dir() and any(packages.glob("*/package.json")):
                    self.incomplete.add("embedded package dependencies have no lock file")
                return
            if lock is None or manifest is None or manifest.keys() - lock.keys():
                if manifest or lock or any(packages.glob("*/package.json")):
                    self.incomplete.add("package manifest and complete lock file are required to rule out package GUIDs")
                return
            versions = set()
            for candidate in cache.glob("*/package.json"):
                data = json.loads(candidate.read_text(encoding="utf-8-sig"))
                versions.add((data.get("name"), data.get("version")))
            for name, item in lock.items():
                if not isinstance(item, dict) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", name):
                    raise ValueError("invalid package lock entry")
                source, version = item.get("source"), item.get("version")
                if (packages / name / "package.json").is_file() or (source == "builtin" and name.startswith("com.unity.modules.")):
                    continue
                if source == "registry" and (name, version) in versions:
                    continue
                self.incomplete.add(f"package {name} is not verifiably available in Packages or the local package cache")
        except (OSError, ValueError, AttributeError, TypeError) as error:
            self.incomplete.add(f"could not establish package coverage ({error})")

    def resolve(self, guid):
        if guid in BUILTIN:
            return "builtin", None
        if guid in self.package_guids:
            return "package", None
        if path := self.assets.get(guid):
            return "asset", path
        return ("unchecked" if self.incomplete else "unresolved"), None

    def textures(self, material):
        if material in self.texture_cache:
            return self.texture_cache[material]
        rows = []
        failure = None
        try:
            if material.suffix.lower() != ".mat":
                raise UnityYamlError("material is a sub-asset; its texture properties need the Editor")
            objects = load_objects(material)
            for obj in objects.values():
                if obj.kind != "Material":
                    continue
                props = obj.fields.get("m_SavedProperties", Value("")).fields()
                items = props.get("m_TexEnvs", Value("[]")).items()
                if items is None:
                    raise UnityYamlError("unrecognized serialized texture property list")
                for item in items:
                    fields = item.fields()
                    if "first" in fields and "second" in fields:
                        fields = {string(scalar(fields, "first")): fields["second"]}
                    for name, values in fields.items():
                        ref = reference(values.fields().get("m_Texture"))
                        if ref and ref.guid:
                            rows.append((name, ref))
        except (OSError, UnityYamlError) as error:
            failure = str(error)
        self.texture_cache[material] = rows, failure
        return rows, failure
