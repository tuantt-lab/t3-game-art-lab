"""Read the parts of UnityYAML needed by the prefab and material readers."""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
import re
import struct


HEADER = re.compile(r"--- !u!([0-9]+) &(-?[0-9]+)( stripped)?\s*(?:#.*)?$")
ROOT = re.compile(r"([A-Za-z][A-Za-z0-9_]*):\s*(?:#.*)?$")
KEY = re.compile(r"""([A-Za-z0-9_.$<>-]+|'[^']*'|"[^"]*"):(?:[ \t]+(.*)|$)""")
HEX_GUID = re.compile(r"[0-9a-fA-F]{32}$")
FILE_ID = re.compile(r"-?[0-9]{1,20}$")
NUMBER = re.compile(r"-?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
HEX_FLOAT = re.compile(r"0x([0-9a-fA-F]{8}|[0-9a-fA-F]{16})(?:\s*\(.*\))?$")
CLASSES = {1: "GameObject", 4: "Transform", 21: "Material", 114: "MonoBehaviour", 198: "ParticleSystem",
           199: "ParticleSystemRenderer", 224: "RectTransform", 1001: "PrefabInstance"}


class UnityYamlError(ValueError):
    """The file is not a readable UnityYAML asset."""


@dataclass(frozen=True)
class Line:
    indent: int
    text: str


@dataclass(frozen=True)
class Value:
    text: str
    lines: tuple[Line, ...] = ()

    def fields(self):
        result = {}
        if self.text or not self.lines:
            return result
        base = min(line.indent for line in self.lines)
        for index, line in enumerate(self.lines):
            if line.indent != base:
                continue
            match = KEY.fullmatch(line.text)
            if not match:
                continue
            end = index + 1
            while end < len(self.lines):
                following = self.lines[end]
                if following.indent < base or (following.indent == base and not is_item(following.text)):
                    break
                end += 1
            key = string(match[1])
            if key in result:
                raise UnityYamlError(f"duplicate UnityYAML field {key!r}")
            result[key] = Value(uncomment(match[2] or ""), self.lines[index + 1:end])
        return result

    def items(self):
        if self.text:
            return [] if self.text == "[]" else None
        if not self.lines:
            return None
        base = self.lines[0].indent
        if not is_item(self.lines[0].text):
            return None
        result = []
        starts = [index for index, line in enumerate(self.lines) if line.indent == base and is_item(line.text)]
        for start, end in zip(starts, [*starts[1:], len(self.lines)]):
            line = self.lines[start]
            head = uncomment(line.text[1:].lstrip())
            body = self.lines[start + 1:end]
            if KEY.fullmatch(head):
                indent = base + len(line.text) - len(line.text[1:].lstrip())
                result.append(Value("", (Line(indent, head), *body)))
            else:
                result.append(Value(head, body))
        return result


@dataclass(frozen=True)
class Object:
    class_id: int
    file_id: int
    kind: str
    stripped: bool
    fields: dict[str, Value]


@dataclass(frozen=True)
class Reference:
    file_id: int
    guid: str | None = None

    @property
    def null(self):
        return self.file_id == 0 and self.guid is None


def is_item(text):
    return text == "-" or text.startswith("- ")


def uncomment(text):
    text = text.strip()
    if not text or text.startswith(('"', "'")):
        return text
    return re.split(r"\s+#", text, maxsplit=1)[0]


def string(text):
    if not text or text[0] not in "\"'":
        return text
    if text[0] == "'":
        match = re.fullmatch(r"'((?:[^']|'')*)'(?:\s+#.*)?", text)
        return match[1].replace("''", "'") if match else text
    try:
        value, _ = json.JSONDecoder().raw_decode(text)
        return value
    except ValueError:
        # Unity can use YAML hexadecimal escapes in a quoted scalar.
        match = re.fullmatch(r'"((?:[^"\\]|\\.)*)"(?:\s+#.*)?', text)
        if not match:
            return text
        try:
            escaped = re.sub(r"\\(?:x([0-9a-fA-F]{2})|U([0-9a-fA-F]{8}))",
                             lambda item: json.dumps(chr(int(item[1] or item[2], 16)))[1:-1], match[1])
            return json.loads('"' + escaped + '"')
        except ValueError:
            return text


def scalar(fields, key):
    node = fields.get(key)
    return node.text if node is not None else ""


def integer(fields, key):
    text = scalar(fields, key)
    return int(text) if FILE_ID.fullmatch(text) else None


def boolean(fields, key):
    return {0: False, 1: True}.get(integer(fields, key))


def number(fields, key):
    text = scalar(fields, key)
    if NUMBER.fullmatch(text):
        value = float(text)
        return value if math.isfinite(value) else None
    if match := HEX_FLOAT.fullmatch(text):
        raw = bytes.fromhex(match[1])
        value = struct.unpack(">f" if len(raw) == 4 else ">d", raw)[0]
        return value if math.isfinite(value) else None
    return None


def reference(value):
    if value is None:
        return None
    if value.text:
        text = " ".join((value.text, *(uncomment(line.text) for line in value.lines))).strip()
        if text.startswith("{") and not text.endswith("}"):
            raise UnityYamlError("unclosed UnityYAML object reference")
        if not (text.startswith("{") and text.endswith("}")):
            return None
        fields = {}
        for element in text[1:-1].split(","):
            key, colon, member = element.strip().partition(":")
            if not colon or key in fields:
                return None
            fields[key] = Value(member.strip())
    else:
        fields = value.fields()
    file_id = integer(fields, "fileID")
    guid = scalar(fields, "guid")
    if file_id is None or (guid and not HEX_GUID.fullmatch(guid)):
        return None
    if guid == "0" * 32:
        guid = ""
    return Reference(file_id, guid.lower() or None)


def local_id(value):
    target = reference(value)
    return target.file_id if target is not None and target.guid is None else None


def load_objects(path):
    objects = {}
    current = None
    kind = None
    lines = []

    def finish():
        if current is None:
            return
        cls = int(current[1])
        file_id = int(current[2])
        if kind is None:
            raise UnityYamlError(f"object {file_id}: missing UnityYAML object type")
        if file_id in objects:
            raise UnityYamlError(f"object {file_id}: duplicate fileID")
        if cls in CLASSES and kind != CLASSES[cls] and (cls, kind) != (1001, "Prefab"):
            raise UnityYamlError(f"object {file_id}: class {cls} has unexpected type {kind!r}")
        if not lines and not current[3]:
            raise UnityYamlError(f"object {file_id}: empty or truncated UnityYAML object")
        fields = Value("", tuple(lines)).fields() if cls in CLASSES else {}
        if cls in CLASSES and not fields and not current[3]:
            raise UnityYamlError(f"object {file_id}: missing UnityYAML property map")
        objects[file_id] = Object(cls, file_id, kind, bool(current[3]), fields)

    try:
        with path.open(encoding="utf-8-sig") as stream:
            for i, raw in enumerate(stream, 1):
                if any(ord(char) < 32 and char not in "\t\r\n" for char in raw):
                    raise UnityYamlError("binary or invalid UnityYAML; export the prefab with Force Text")
                line = raw.rstrip()
                if not line or line.lstrip().startswith("#"):
                    continue
                if line.startswith("---"):
                    finish()
                    current = HEADER.fullmatch(line)
                    if current is None or len(current[1]) > 10 or not FILE_ID.fullmatch(current[2]):
                        raise UnityYamlError(f"line {i}: invalid or truncated UnityYAML object header")
                    kind, lines = None, []
                elif line.startswith(("%YAML ", "%TAG ")) and current is None:
                    continue
                elif current is None:
                    raise UnityYamlError("expected UnityYAML text; export the prefab with Force Text")
                elif kind is None:
                    match = ROOT.fullmatch(line)
                    if not match:
                        raise UnityYamlError(f"line {i}: expected a UnityYAML object type")
                    kind = match[1]
                else:
                    indent = len(line) - len(line.lstrip(" "))
                    if not indent or line[indent] == "\t" or line.lstrip().startswith(("<<<<<<<", "=======", ">>>>>>>")):
                        raise UnityYamlError(f"line {i}: invalid UnityYAML indentation or merge conflict")
                    if int(current[1]) in CLASSES:
                        lines.append(Line(indent, line[indent:]))
                    elif not lines:
                        # Track whether an unrelated document has a body without storing it.
                        lines.append(Line(indent, ""))
        finish()
    except UnicodeDecodeError:
        raise UnityYamlError("binary or non-UTF-8 file; export the prefab with Force Text") from None
    if not objects:
        raise UnityYamlError("no UnityYAML object documents found; export the prefab with Force Text")
    return objects
