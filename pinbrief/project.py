"""Evaluate prerequisites before their dependents and persist explicit reviews."""
import json
import os
import re
import tempfile
from pathlib import Path

from .evidence import (LOCK, MANIFEST, LIMIT, Invalid, digest, fingerprint,
                       parse_json, read, require, safe_string)
from .rank import tokens


def initialize(root):
    """Bootstrap a review queue for common npm scripts without copying commands."""
    root = Path(root).resolve(strict=True)
    package = parse_json(read(root, "package.json"))
    scripts = package.get("scripts") if isinstance(package, dict) else None
    require(isinstance(scripts, dict), "expected package.json with scripts")
    notes = []
    for name in ("test", "build", "lint", "dev", "start", "check", "typecheck"):
        if type(scripts.get(name)) is str and scripts[name].strip():
            notes.append(dict(id="npm-" + name, scope="main",
                              text=f"package.json defines npm run {name}.",
                              refs=["package.json#/scripts/" + name]))
    require(notes, "no supported npm scripts, create pinbrief.json manually")
    require(not os.path.lexists(root / LOCK), "existing lock, restore the matching manifest")
    try:
        with (root / MANIFEST).open("x", encoding="utf-8", newline="\n") as dest:
            json.dump({"version": 1, "notes": notes}, dest, indent=2)
            dest.write("\n")
    except FileExistsError as exc:
        raise Invalid("manifest already exists") from exc
    return [n["id"] for n in notes]


def identifier(name):
    return isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_-]{0,47}", name) and safe_string(name, 48)


def strings(values, check):
    return (type(values) is list and len(values) <= 16 and all(check(v) for v in values)
            and len(set(values)) == len(values))


def ordered_notes(data):
    require(type(data) is dict and set(data) == {"version", "notes"}
            and type(data["version"]) is int and data["version"] == 1
            and type(data["notes"]) is list and 1 <= len(data["notes"]) <= 128,
            "expected version 1 and 1..128 notes")
    notes = {}
    for i, n in enumerate(data["notes"], 1):
        require(type(n) is dict and set(n) in ({"id", "scope", "text", "refs"},
                {"id", "scope", "text", "refs", "needs"})
                and identifier(n["id"]) and n["id"] not in notes and identifier(n["scope"])
                and safe_string(n["text"], 500)
                and strings(n["refs"], lambda r: safe_string(r, 256))
                and strings(n.get("needs", []), identifier)
                and (n["refs"] or n.get("needs")), f"invalid, duplicate or sensitive note #{i}")
        notes[n["id"]] = dict(n, needs=n.get("needs", []))
    require(sum(len(n["refs"]) for n in notes.values()) <= 128, "over 128 references")
    result, active = {}, set()

    def visit(key):
        if key in result:
            return
        require(key not in active, "dependency cycle")
        active.add(key)
        for dep in notes[key]["needs"]:
            require(dep in notes and notes[dep]["scope"] == notes[key]["scope"],
                    f"{key}: missing or cross-scope dependency")
            visit(dep)
        active.remove(key)
        result[key] = notes[key]

    for key in notes:
        visit(key)
    return result


def read_lock(root):
    try:
        data = parse_json(read(root, LOCK))
    except FileNotFoundError:
        return {}
    require(type(data) is dict and set(data) == {"version", "pins"}
            and type(data["version"]) is int and data["version"] == 1
            and type(data["pins"]) is dict, "invalid lock")
    for key, row in data["pins"].items():
        require(identifier(key) and type(row) is dict and set(row) == {"note", "refs", "needs"}
                and type(row["refs"]) is list and type(row["needs"]) is dict
                and all(identifier(k) for k in row["needs"])
                and all(type(h) is str and re.fullmatch("[0-9a-f]{64}", h)
                        for h in [row["note"], *row["refs"], *row["needs"].values()]),
                "invalid pin")
    return data["pins"]


def save(root, pins, old):
    raw = (json.dumps({"version": 1, "pins": pins}, indent=2, sort_keys=True) + "\n").encode()
    require(len(raw) <= LIMIT, "lock too large")
    fd, name = tempfile.mkstemp(dir=root, prefix=".pinbrief-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        require(read_lock(root) == old, "lock changed during review, retry")
        os.replace(name, root / LOCK)
    finally:
        Path(name).unlink(missing_ok=True)


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve(strict=True)
        self.notes = ordered_notes(parse_json(read(self.root, MANIFEST)))
        self.pins = read_lock(self.root)

    def _scan(self, scope):
        self.candidates, self.errors = {}, {}
        cache = {}
        for key, note in self.notes.items():
            if scope is not None and note["scope"] != scope:
                continue
            hashes = []
            for index, ref in enumerate(note["refs"], 1):
                try:
                    hashes.append(fingerprint(self.root, ref, cache))
                except (Invalid, OSError) as exc:
                    reason = str(exc) if isinstance(exc, Invalid) else "unreadable or missing"
                    self.errors[key] = f"ref {index}: {reason}"
                    break
            else:
                if all(d in self.candidates for d in note["needs"]):
                    self.candidates[key] = dict(note=digest(note), refs=hashes,
                        needs={d: digest(self.candidates[d]) for d in note["needs"]})

    def examine(self, scope=None):
        require(scope is None or any(n["scope"] == scope for n in self.notes.values()),
                "unknown scope")
        self._scan(scope)
        return self._evaluate(scope, ())

    def _evaluate(self, scope, accept):
        pins = self.pins.copy()
        rows = {}
        for key, note in self.notes.items():
            if scope is not None and note["scope"] != scope:
                continue
            blocked = [d for d in note["needs"] if rows[d]["state"] != "current"]
            reasons = []
            if key in self.errors:
                state = "unavailable"
                reasons.append(self.errors[key])
            elif blocked:
                state = "blocked"
                reasons.extend("requires " + d for d in blocked)
            else:
                current = self.candidates[key]
                old = pins.get(key)
                if old is None:
                    state = "unreviewed"
                elif current == old:
                    state = "current"
                else:
                    state = "changed"
                    if old["note"] != current["note"]:
                        reasons.append("note or bindings changed")
                    if old["needs"] != current["needs"]:
                        reasons.append("prerequisite revision changed")
                    if old["refs"] != current["refs"]:
                        reasons.extend(f"ref {i} changed" for i, h in enumerate(current["refs"], 1)
                                       if i > len(old["refs"]) or old["refs"][i-1] != h)
                if key in accept:
                    pins[key] = current
                    state = "current"
            rows[key] = dict(id=key, scope=note["scope"], state=state, reasons=reasons)
        if scope is None:
            for key in sorted(self.pins.keys() - self.notes.keys()):
                rows[key] = dict(id=key, state="removed", reasons=["retire this pin"])
        return rows, pins

    def review(self, keys, write=False):
        require(keys and set(keys) <= self.notes.keys() | self.pins.keys(), "unknown review id")
        before, _ = self.examine()
        after, pins = self._evaluate(None, keys)
        for key in keys:
            if key not in self.notes:
                del pins[key]
            else:
                require(after[key]["state"] == "current",
                        f"{key}: cannot review missing evidence or an unreviewed prerequisite")
        if write:
            save(self.root, pins, self.pins)
            self.pins = pins
        return [dict(before[k], action="retire" if k not in self.notes else "pin",
                     written=write) for k in keys]

    def brief(self, scope, query="", budget=1600):
        require(scope is not None and 1 <= budget <= 50000, "scope and budget 1..50000 required")
        rows, _ = self.examine(scope)
        terms = tokens(query)
        eligible = [k for k, row in rows.items() if row["state"] == "current"]

        def score(k):
            return len(terms & tokens(k + " " + self.notes[k]["text"]))

        lines = {}
        remaining = budget
        for key in sorted(eligible, key=score, reverse=True):
            group = {}

            def collect(k):
                if k in lines or k in group:
                    return
                for dep in self.notes[k]["needs"]:
                    collect(dep)
                group[k] = f"[{k}] {self.notes[k]['text']}"

            collect(key)
            cost = sum(len(line) + 1 for line in group.values())
            if cost <= remaining:
                lines.update(group)
                remaining -= cost
        return {"scope": scope, "lines": list(lines.values()),
                "omitted": [k for k in eligible if k not in lines],
                "withheld": [r for r in rows.values() if r["state"] != "current"]}
