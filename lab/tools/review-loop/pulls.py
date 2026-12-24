"""Which bones a constraint can place differently after an edit.

Nothing is solved here. A constraint gives the same result when everything it
reads is the same, so this follows what changed: from bones to the constraints
that read them, to the bones those constraints move, and on to the next
constraint in the file's order. Turn (rotation, scale, shear) and shift
(position) are followed apart, because IK reads only the position of its
target. It says what can move and why, never how far.
"""
from __future__ import annotations

import checks
import pose

KINDS = ("ik", "transform", "path", "physics")
SAME = 1e-6  # no tolerance on purpose: a nearly straight limb turns a tiny difference into a visible one
TURN = {"rotation", "scaleX", "scaleY", "shearX", "shearY", "inherit", "parent"}
SHIFT = {"x", "y", "parent"}
SIZE = {"scaleX", "scaleY", "length"}
IK = {"mix": 1.0, "softness": 0.0}
SHAPE, MOVE = ("mixRotate", "mixScaleX", "mixScaleY", "mixShearY"), ("mixX", "mixY")
# In the order of their curves.
TRANSFORM = dict.fromkeys(("mixRotate", "mixX", "mixY", "mixScaleX", "mixScaleY", "mixShearY"), 1.0)
PATH_MIX = dict.fromkeys(("mixRotate", "mixX", "mixY"), 1.0)
PHYSICS = {"inertia": 1.0, "strength": 100.0, "damping": 1.0, "mass": 1.0, "wind": 0.0, "gravity": 0.0, "mix": 1.0}
KEYS, SETUP = "its keys changed", "its setup changed"
UNSEEN = {"path", "point", "boundingbox"}


def apart(a, b) -> bool:
    return abs(a - b) > SAME


def filled(entry) -> dict:
    """mixY follows mixX, and mixScaleY follows mixScaleX, when the export leaves them out."""
    return {**{y: entry[x] for x, y in (("mixX", "mixY"), ("mixScaleX", "mixScaleY")) if x in entry}, **entry}


def tracked(keys, fields, setup, time) -> dict:
    """{name: value at `time`} for fields {name: default}, taken from the setup pose before the first key."""
    values = pose.track([filled(key) for key in keys or ()], tuple(fields.items()), time)
    return dict(zip(fields, values)) if values else {name: float(filled(setup).get(name, default)) for name, default in fields.items()}


def single(keys, name, setup, default, time) -> float:
    """The same for a timeline that stores its number as "value"."""
    return tracked([{**key, name: key.get("value", 0.0)} for key in keys or ()], {name: default}, setup, time)[name]


def settings(kind, entry, clip, time) -> dict:
    """Everything the timelines of one constraint set at `time`."""
    lines = clip.get(kind) or {}
    keys = lines.get(entry["name"]) or {}
    if kind == "ik":
        now = pose.held(keys, time) or entry
        return {**tracked(keys, IK, entry, time), "bend": now.get("bendPositive", True),
                "compress": now.get("compress", False), "stretch": now.get("stretch", False)}
    if kind == "transform":
        return tracked(keys, TRANSFORM, entry, time)
    if kind == "path":
        return {**tracked(keys.get("mix"), PATH_MIX, entry, time),
                **{name: single(keys.get(name), name, entry, 0.0, time) for name in ("position", "spacing")}}
    shared = lines.get("") or {}  # keys without a name drive every constraint that opted in
    out = {name: single(keys.get(name), name, entry, default, time) for name, default in PHYSICS.items()}
    out.update({f"{name} for all": single(shared.get(name), name, entry, default, time)
                for name, default in PHYSICS.items() if entry.get(f"{name}Global")})
    resets = [float(key.get("time", 0)) for source in (keys, shared) for key in source.get("reset") or ()]
    return {**out, "reset": max((at for at in resets if at <= time), default=-1.0)}


def works(kind, entry, now) -> bool:
    """False when the runtime skips the constraint because it has nothing to mix in."""
    if kind == "physics" and not any(entry.get(key) for key in ("x", "y", "rotate", "scaleX", "shearX")):
        return False
    return any(value for name, value in now.items() if name.startswith("mix"))


def constraints(data) -> dict:
    """{(kind, name): entry} in the order the runtime applies them."""
    found = [(entry.get("order", 0), (kind, entry["name"]), entry) for kind in KINDS for entry in data.get(kind) or []]
    return {key: entry for _, key, entry in sorted(found, key=lambda item: item[0])}


def images(data, slot, name) -> list:
    """[(skin, attachment)] for one attachment name of a slot, in every skin."""
    return [(skin.get("name"), items[name]) for skin in data.get("skins") or []
            for items in [(skin.get("attachments") or {}).get(slot) or {}] if name in items]


def carriers(rig, slot, name) -> set:
    """Bones that place an attachment, whichever skin shows it."""
    own, out = rig.slots[rig.slot_index[slot]]["bone"], set()
    for _, item in images(rig.data, slot, name):
        if item.get("type") == "linkedmesh":
            source = item.get("skin") or "default"
            item = next((found for skin, found in images(rig.data, slot, item.get("parent")) if skin == source), item)
        if not item.get("vertices"):
            out.add(own)
            continue
        out.update(own if bone is None else rig.bones[bone]["name"]
                   for vertex in pose.influences(item) for bone, _, _, weight in vertex if weight)
    return out


class Pulls:
    """Follows one clip through two versions of a file. Call `at` with rising times: physics remembers."""

    def __init__(self, before, after, clip):
        self.rigs = before, after
        self.clips = tuple(rig.clip(clip) for rig in self.rigs)
        self.bones = {bone["name"]: bone for bone in after.bones}  # parents come first
        self.bones.update({bone["name"]: bone for bone in before.bones if bone["name"] not in self.bones})
        self.entries = tuple(constraints(rig.data) for rig in self.rigs)
        orders = [[*mine, *(key for key in other if key not in mine)] for mine, other in (self.entries, self.entries[::-1])]
        self.orders = orders[:1] if orders[0] == orders[1] else orders
        self.shaken: dict[tuple, tuple] = {}  # physics constraint -> (time, reason) of the last change it felt
        self.felt: set[tuple] = set()  # (kind, constraint) and ("deform", path slot) whose own keys had an effect in the last `at`
        self._carriers: dict[tuple, set] = {}
        sides = [{bone["name"]: (bone, (lines.get("bones") or {}).get(bone["name"])) for bone in rig.bones}
                 for rig, lines in zip(self.rigs, self.clips)]
        self.edited = [name for name in self.bones if sides[0].get(name) != sides[1].get(name)]
        self.scales = [float(rig.data["skeleton"].get("referenceScale", 100)) for rig in self.rigs]
        self.same = not self.edited and self.scales[0] == self.scales[1] and all(
            a.get(key) == b.get(key) for (a, b), keys in (((before.data, after.data), ("slots", "skins")), (self.clips, ("slots", "attachments")))
            for key in (*KINDS, *keys))

    def at(self, time) -> dict:
        """{bone: {(kind, name): reason}} for the bones a constraint can place differently at `time`."""
        out: dict[str, dict] = {}
        self.felt = set()
        if self.same:
            return out
        own = self._own(time)
        for order in self.orders:
            pulled: dict[str, tuple] = {}
            state = self._spread(own, pulled, time)
            for key in order:
                hits = self._reach(key, time, own, pulled, state)
                for bone, (reason, *new) in hits.items():
                    # What an earlier constraint did to the same bone stays in force.
                    via = f"{reason}, through {key[0]} constraint {key[1]}"
                    pulled[bone] = key, reason, *(had or (via if now else None) for had, now in zip(pulled.get(bone, (None,) * 4)[2:], new))
                if hits:
                    state = self._spread(own, pulled, time)
            for bone, (key, reason) in state["pull"].items():
                out.setdefault(bone, {})[key] = reason
        return out

    def parts(self, pulled, old, new) -> dict:
        """{slot: {(kind, name): reason}} for what the result of `at` moves in the frame of either version."""
        out = {}
        for slot in old:
            if slot not in new or max(old[slot]["alpha"], new[slot]["alpha"]) < checks.VISIBLE:
                continue
            shown = [frame[slot]["attachment"] for frame in (old, new)]
            shown = [name if any(item.get("type") not in UNSEEN for _, item in images(rig.data, slot, name)) else None
                     for rig, name in zip(self.rigs, shown)]
            hits = {key: reason for bone in sorted(self.carriers(slot, shown)) for key, reason in pulled.get(bone, {}).items()}
            if hits:
                out[slot] = hits
        return out

    def carriers(self, slot, names) -> set:
        """Bones that place what a slot shows, given the attachment name in each version."""
        out = set()
        for side, name in enumerate(names):
            if name is not None:
                if (side, slot, name) not in self._carriers:
                    self._carriers[side, slot, name] = carriers(self.rigs[side], slot, name)
                out |= self._carriers[side, slot, name]
        return out

    def _bone(self, side, name, time) -> dict:
        rig, clip = self.rigs[side], self.clips[side]
        bone = rig.bones[rig.bone_index[name]]
        key = pose.held(((clip.get("bones") or {}).get(name) or {}).get("inherit") or [], time) or {}
        return {**pose.local(bone, clip, time), "length": float(bone.get("length", 0)), "parent": bone.get("parent"),
                "inherit": key.get("inherit", bone.get("inherit", bone.get("transform", "normal")))}

    def _own(self, time) -> dict:
        """{bone: names of its own values that differ}, its parents not counted."""
        out = {}
        for name in self.edited:
            if any(name not in rig.bone_index for rig in self.rigs):
                out[name] = TURN | SHIFT | SIZE
                continue
            a, b = (self._bone(side, name, time) for side in (0, 1))
            changed = {key for key in a if (apart(a[key], b[key]) if isinstance(a[key], float) else a[key] != b[key])}
            if changed:
                out[name] = changed
        return out

    def _spread(self, own, pulled, time) -> dict:
        """Hand changes down to child bones: turn and shift are {bone: reason}, pull is {bone: (constraint, reason)}."""
        turn, shift, pull = {}, {}, {}
        for name, bone in self.bones.items() if own or pulled else ():
            parent, mine = bone.get("parent"), own.get(name, set())
            if name in pulled:
                key, reason, turned, shifted = pulled[name]
                pull[name] = key, reason
                turn.update({name: turned} if turned else {})
                shift.update({name: shifted} if shifted else {})
            elif parent in pull:
                pull[name] = pull[parent]
            if mine & TURN:
                turn.setdefault(name, f"bone {name} changed")
            if mine & SHIFT:
                shift.setdefault(name, f"bone {name} changed")
            if parent in shift:
                shift.setdefault(name, shift[parent])
            if parent in turn:
                now = self._bone(1 if name in self.rigs[1].bone_index else 0, name, time)
                # Every other inherit mode takes at least part of the parent's turn or scale.
                if now["inherit"] != "onlyTranslation":
                    turn.setdefault(name, turn[parent])
                if apart(now["x"], 0) or apart(now["y"], 0):
                    shift.setdefault(name, turn[parent])
        return {"turn": turn, "shift": shift, "pull": pull}

    def _reach(self, key, time, own, pulled, state) -> dict:
        """{bone: (reason, turned, shifted)} for the bones that constraint `key` can place differently."""
        kind = key[0]
        old, new = (entries.get(key) for entries in self.entries)
        entry = new or old
        sides = [(side, settings(kind, side, clip, time)) for side, clip in zip((old, new), self.clips) if side]
        now = [values for _, values in sides]
        if not any(works(kind, *side) for side in sides):
            return {}
        bones = list(dict.fromkeys(bone for side, _ in sides for bone in side.get("bones") or [side["bone"]]))
        turn, shift = state["turn"], state["shift"]
        resized = {bone: f"bone {bone} changed" for bone in bones if own.get(bone, set()) & SIZE}
        shapes, moves = (any(values.get(name) for values in now for name in names) for names in (SHAPE, MOVE))
        reasons = [SETUP if old != new else None]
        if old and new:
            reasons.append(KEYS if any(apart(value, now[1].get(name, 0)) for name, value in now[0].items()) else None)
        if kind == "ik":
            # Turning the second bone by itself does not reach the first one.
            reasons += [shift.get(entry["target"]), turn.get(bones[0]), *(shift.get(bone) for bone in bones), resized.get(bones[-1])]
            shapes, moves = True, False
        elif kind == "transform":
            by_turn, by_shift = self._target(entry, own, pulled, turn, shift)
            if not any(reasons):
                shapes, moves = shapes and bool(by_turn), moves and bool(by_shift)
                reasons += [by_turn if shapes else None, by_shift if moves else None]
        elif kind == "path":
            paths = self._paths(entry["target"], time)
            if not any(found for _, found in paths):
                return {}
            reasons += [self._path(entry["target"], paths, time, turn, shift), *(turn.get(bone) or resized.get(bone) for bone in bones)]
            if f"path {entry['target']} changed" in reasons:
                self.felt.add(("deform", entry["target"]))
        else:
            reasons += [turn.get(bones[0]), shift.get(bones[0]), resized.get(bones[0]),
                        "the reference scale changed" if apart(*self.scales) else None]
            shapes, moves = (any(side.get(name) for side, _ in sides for name in names) for names in (("rotate", "scaleX", "shearX"), "xy"))
        reason = next(filter(None, reasons), None)
        if kind == "physics":
            if reason:
                self.shaken[key] = time, reason
            elif key in self.shaken and now[0]["reset"] <= self.shaken[key][0]:
                reason = f"{self.shaken[key][1]} earlier"
        if not reason:
            # Each bone's own part of the mix. It turned or shifted before this constraint.
            return {bone: (turn.get(bone) or shift[bone], False, False) for bone in bones if bone in turn or bone in shift}
        if reason.startswith(KEYS):
            self.felt.add(key)
        # IK turns the first bone in place, and that carries the second one along.
        return {bone: (reason, shapes, moves or kind == "ik" and bone != bones[0]) for bone in bones}

    @staticmethod
    def _target(entry, own, pulled, turn, shift) -> tuple:
        """Why the turn and the position that a transform constraint copies from its target differ, or None."""
        target, mine = entry["target"], own.get(entry["target"], set())
        if entry.get("local") and target not in pulled:
            # Only the target's own values count, as long as no other constraint has rewritten them.
            changed = f"bone {target} changed"
            return changed if mine & TURN else None, changed if mine & SHIFT else None
        return turn.get(target), shift.get(target) or (turn.get(target) if entry.get("x") or entry.get("y") else None)

    def _paths(self, slot, time) -> list:
        """[(name, [(skin, path attachment)])] shown by a slot in each version."""
        out = []
        for rig, clip in zip(self.rigs, self.clips):
            if slot in rig.slot_index:
                key = pose.held(((clip.get("slots") or {}).get(slot) or {}).get("attachment") or [], time)
                name = key.get("name") if key else rig.slots[rig.slot_index[slot]].get("attachment")
                out.append((name, [(skin, item) for skin, item in images(rig.data, slot, name) if item.get("type") == "path"]))
        return out

    def _path(self, slot, paths, time, turn, shift):
        """What changed in the path itself: the attachment, its deform keys or the bones that carry it."""
        changed = f"path {slot} changed"
        if len(paths) < 2 or paths[0] != paths[1]:
            return changed
        name, found = paths[0]
        for skin, item in found:
            a, b = (pose.deform((((clip.get("attachments") or {}).get(skin) or {}).get(slot) or {}).get(name, {}).get("deform"), time)
                    or (lambda at: 0.0) for clip in self.clips)
            if any(apart(a(at), b(at)) for at in range(2 * sum(map(len, pose.influences(item))))):
                return changed
        return next((turn.get(bone) or shift[bone] for bone in sorted(self.carriers(slot, (name, name))) if bone in turn or bone in shift), None)
