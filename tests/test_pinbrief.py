import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from pinbrief import evidence
from pinbrief.cli import main
from pinbrief.evidence import Invalid, LOCK, MANIFEST
from pinbrief.project import Project

FIXTURE = Path(__file__).resolve().parents[1] / "examples" / "release"


class Cases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "sample"
        shutil.copytree(FIXTURE, self.root)
        self.manifest = self.root / MANIFEST
        self.lock = self.root / LOCK
        self.conf = self.root / "commands.json"
        self.source = self.root / "exporter.py"
        self.data = json.loads(self.manifest.read_text("utf-8"))
        self.notes = self.data["notes"]

    def store(self):
        self.manifest.write_text(json.dumps(self.data), "utf-8")

    def state(self, key="stable-test"):
        return Project(self.root).examine()[0][key]["state"]

    def change(self):
        self.conf.write_text('{"stable":{"test":"npm run unit"},"pilot":{"test":"npm run test:next"}}',
                             "utf-8")

    def cli(self, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            status = main(["--root", str(self.root), *args])
        return status, out.getvalue(), err.getvalue()

    def test_demo_clean(self):
        status, out, _ = self.cli("check", "--json")
        self.assertEqual(status, 0)
        self.assertEqual(len(json.loads(out)), 4)
        self.assertNotIn("npm", out)

    def test_isolated_demo(self):
        old = self.lock.read_bytes()
        code, out, _ = self.cli("demo")
        self.assertEqual(code, 0)
        self.assertIn("blocked  [release]", out)
        self.assertIn("changed  [release]", out)
        self.assertEqual(self.lock.read_bytes(), old)

    def test_identifier_ranking(self):
        from pinbrief.rank import tokens
        self.assertTrue({"csv", "export", "csv-export", "导出"} <= tokens("ＣＳＶ-export 导出"))

    def test_init_never_approves_or_copies_commands(self):
        self.manifest.unlink()
        self.lock.unlink()
        (self.root / "package.json").write_text(
            '{"scripts":{"test":"canary-001","build":"compile","custom":"ignored"}}', "utf-8")
        self.assertEqual(self.cli("init")[0], 0)
        self.assertFalse(self.lock.exists())
        self.assertNotIn("canary", self.manifest.read_text("utf-8"))
        self.assertEqual(self.cli("brief", "--scope", "main")[0:2], (1, ""))
        self.assertEqual(self.cli("review", "npm-test", "npm-build", "--write")[0], 0)
        self.assertEqual(self.cli("check")[0], 0)

    def test_init_no_overwrite(self):
        self.lock.unlink()
        old = self.manifest.read_bytes()
        (self.root / "package.json").write_text('{"scripts":{"dev":"watch"}}', "utf-8")
        self.assertEqual(self.cli("init")[0], 2)
        self.assertEqual(self.manifest.read_bytes(), old)

    def test_init_missing_package(self):
        self.assertEqual(self.cli("init")[0], 2)

    def test_cascade(self):
        self.change()
        status, out, err = self.cli("brief", "--scope", "stable")
        self.assertEqual(status, 1)
        self.assertIn("[format]", out)
        self.assertNotIn("npm", out)
        self.assertNotIn("[release]", out)
        self.assertIn("release blocked", err)
        self.assertEqual(self.cli("check", "--scope", "pilot")[0], 0)

    def test_reapproval_is_not_inherited(self):
        self.change()
        self.assertEqual(self.cli("review", "release", "--write")[0], 2)
        Project(self.root).review(["stable-test"], True)
        self.assertEqual(self.state("release"), "changed")
        Project(self.root).review(["release"], True)
        self.assertEqual(self.state("release"), "current")

    def test_transitive_drift_and_topological_batch(self):
        self.notes.insert(0, dict(id="docs", scope="stable", refs=[], text="next", needs=["release"]))
        self.store()
        Project(self.root).review(["docs"], True)
        self.change()
        self.assertEqual(self.state("docs"), "blocked")
        Project(self.root).review(["release", "stable-test"], True)
        self.assertEqual(self.state("docs"), "changed")

    def test_edited_claim(self):
        self.notes[0]["text"] = "run something else"
        self.store()
        self.assertEqual(self.state(), "changed")
        self.assertNotIn("something", self.cli("brief", "--scope", "stable", "--json")[1])

    def test_retirement(self):
        self.notes.pop()
        self.store()
        self.assertEqual(self.state("pilot-test"), "removed")
        self.assertEqual(self.cli("check")[0], 1)
        Project(self.root).review(["pilot-test"], True)
        self.assertEqual(self.cli("check")[0], 0)

    def test_missing_lock_and_dry_run(self):
        self.lock.unlink()
        self.assertEqual(self.state(), "unreviewed")
        self.assertEqual(self.cli("review", "stable-test")[0], 0)
        self.assertFalse(self.lock.exists())
        self.assertEqual(self.cli("brief", "--scope", "stable")[1], "")

    def test_all_or_nothing(self):
        old = self.lock.read_bytes()
        self.source.unlink()
        self.change()
        self.assertEqual(self.cli("review", "stable-test", "format", "--write")[0], 2)
        self.assertEqual(old, self.lock.read_bytes())
        self.assertEqual(self.state("format"), "unavailable")

    def test_interrupted_replace(self):
        old = self.lock.read_bytes()
        self.change()
        with patch("pinbrief.project.os.replace", side_effect=OSError):
            self.assertEqual(self.cli("review", "stable-test", "--write")[0], 2)
        self.assertEqual(self.lock.read_bytes(), old)
        self.assertFalse(list(self.root.glob(".pinbrief-*")))

    def test_concurrent_lock_edit(self):
        p = Project(self.root)
        self.lock.unlink()
        with self.assertRaises(Invalid):
            p.review(["stable-test"], True)
        self.assertFalse(self.lock.exists())

    def test_json_format_and_unrelated_field(self):
        self.conf.write_text('{"stable":{"build":123,"test":"npm test"}}', "utf-8")
        self.assertEqual(self.state(), "current")
        self.assertEqual(self.state("pilot-test"), "unavailable")

    def test_pointer_escape(self):
        self.assertEqual(evidence.pointer('{"a/b":{"~":[false]}}', "/a~1b/~0/0"), False)
        for wrong in ("/01", "/-1", "/1", "/~2"):
            with self.assertRaises(Invalid):
                evidence.pointer("[1]", wrong)

    def test_reject_ambiguous_numbers_and_duplicates(self):
        for val in ('{"x":0,"x":1}', "NaN", "1e9999", "0.1234567890123456789"):
            with self.assertRaises(Invalid):
                evidence.parse_json(val)

    def test_python_not_executed_and_moving_function(self):
        self.source.write_text("raise Exception()\n\n" + self.source.read_text("utf-8")
                               .replace('"json"', '"txt"'), "utf-8")
        self.assertEqual(self.state("format"), "current")

    def test_python_duplicate_and_decorator(self):
        original = self.source.read_text("utf-8")
        self.source.write_text("@decorator\n" + original, "utf-8")
        self.assertEqual(self.state("format"), "changed")
        self.source.write_text(original + "\n" + original, "utf-8")
        self.assertEqual(self.state("format"), "unavailable")

    def test_full_file_bom_and_endings(self):
        self.notes[1]["refs"] = ["exporter.py"]
        self.store()
        Project(self.root).review(["format"], True)
        self.source.write_bytes(b"\xef\xbb\xbf" + self.source.read_text("utf-8")
                                .replace("\n", "\r\n").encode())
        self.assertEqual(self.state("format"), "current")

    def test_scope_reads_only_its_sources(self):
        self.notes[3]["refs"] = ["different.md"]
        self.store()
        with patch("pinbrief.project.fingerprint", wraps=evidence.fingerprint) as spy:
            Project(self.root).brief("stable")
            self.assertEqual(spy.call_count, 2)

    def test_budget_and_chinese_priority(self):
        result = Project(self.root).brief("stable", "导出", 65)
        self.assertIn("format", result["lines"][0])
        self.assertIn("release", result["omitted"])
        self.assertEqual(self.cli("brief", "--scope", "stable", "--budget", "1")[0:2], (1, ""))

    def test_dependency_group_does_not_split(self):
        result = Project(self.root).brief("stable", "validate", 90)
        self.assertIn("release", result["omitted"])
        self.assertLessEqual(sum(len(s) + 1 for s in result["lines"]), 90)

    def test_unknown_scope_or_id(self):
        self.assertEqual(self.cli("brief", "--scope", "other")[0], 2)
        self.assertEqual(self.cli("review", "unknown", "--write")[0], 2)

    def test_invalid_graph(self):
        for dep in ("pilot-test", "release", "unknown"):
            self.notes[0]["needs"] = [dep]
            self.store()
            self.assertEqual(self.cli("check")[0], 2)

    def test_malformed_lock_fails_closed(self):
        self.lock.write_text('{"pins":{"oops":false},"version":1}', "utf-8")
        self.assertEqual(self.cli("brief", "--scope", "stable")[0:2], (2, ""))

    def test_restricted_names(self):
        for path in ("../note.md", "/tmp/x", "C:/x", "file:stream", ".env", "secret.json",
                     "logs/a.txt", "file.key", "a\\b", "pinbrief.json", "dir/../x", "NUL"):
            with self.subTest(path=path), self.assertRaises(Invalid):
                evidence.fingerprint(self.root, path, {})

    def test_link_metadata_denied(self):
        info = os.stat(self.source)
        fake = type("Fake", (), dict(st_mode=info.st_mode, st_file_attributes=1024))
        with patch.object(Path, "lstat", return_value=fake), self.assertRaises(Invalid):
            evidence.read(self.root, "exporter.py")

    def test_real_hardlink(self):
        try:
            os.link(self.source, self.root / "other.py")
        except OSError:
            self.skipTest("filesystem does not support hard links")
        self.assertEqual(self.state("format"), "unavailable")

    def test_hardlink_metadata_denied(self):
        info = os.stat(self.source)
        fake = type("Fake", (), dict(st_mode=info.st_mode, st_nlink=2))
        with patch.object(Path, "lstat", return_value=fake), self.assertRaises(Invalid):
            evidence.read(self.root, "exporter.py")

    def test_loss_of_source_after_review(self):
        self.conf.unlink()
        out = Project(self.root).brief("stable")
        self.assertEqual([r["state"] for r in out["withheld"]], ["unavailable", "blocked"])
        self.assertEqual(len(out["lines"]), 1)

    def test_visible_scope_has_no_pilot_metadata(self):
        self.notes[3]["refs"] = ["missing.json"]
        self.store()
        code, text, err = self.cli("brief", "--scope", "stable", "--json")
        self.assertEqual(code, 0)
        self.assertNotIn("pilot", text + err)

    def test_multiple_sources(self):
        self.notes[0]["refs"].append("exporter.py#py:experimental_format")
        self.store()
        Project(self.root).review(["stable-test"], True)
        self.source.write_text(self.source.read_text("utf-8").replace('"json"', '"txt"'), "utf-8")
        row = Project(self.root).examine()[0]["stable-test"]
        self.assertEqual(row["reasons"], ["ref 2 changed"])
        self.assertEqual(self.state("format"), "current")

    def test_non_regular_or_large(self):
        for bad in (b"\0x", b"\xff", b"x" * (evidence.LIMIT + 1)):
            self.conf.write_bytes(bad)
            self.assertEqual(self.state(), "unavailable")

    def test_no_evidence_echo(self):
        marker = "synthetic-raw-source"
        self.conf.write_text(json.dumps({"stable": {"test": marker}}), "utf-8")
        self.cli("review", "stable-test", "--write")
        self.assertNotIn(marker, self.lock.read_text("utf-8"))
        self.assertNotIn(marker, str(self.cli("brief", "--scope", "stable", "--json")))

    def test_sensitive_note_rejected_without_echo(self):
        marker = "sk" + "-" + "0" * 25
        self.notes[0]["text"] = marker
        self.store()
        result = self.cli("check")
        self.assertEqual(result[0], 2)
        self.assertNotIn(marker, str(result))
