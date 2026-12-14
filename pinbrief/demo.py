"""Exercise the real checker without reading or modifying the caller's project."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .evidence import MANIFEST
from .project import Project


def show(root, title):
    report = Project(root).brief("stable")
    print(title)
    for line in report["lines"]:
        print("  keep     " + line)
    for row in report["withheld"]:
        print(f"  {row['state']:8} [{row['id']}] {', '.join(row['reasons'])}")


def run():
    notes = [
        dict(id="test", scope="stable", refs=["app.json#/test"], text="Run npm test."),
        dict(id="format", scope="stable", refs=["app.json#/format"], text="Export CSV."),
        dict(id="release", scope="stable", refs=[], needs=["test", "format"],
             text="Verify the CSV export with the stable test suite before release."),
    ]
    with TemporaryDirectory(prefix="pinbrief-demo-") as directory:
        root = Path(directory)
        manifest = root / MANIFEST
        config = root / "app.json"
        manifest.write_text(json.dumps(dict(version=1, notes=notes)), "utf-8")
        config.write_text('{"test":"npm test","format":"csv"}', "utf-8")
        Project(root).review(["test", "format", "release"], write=True)
        show(root, "1. Reviewed handoff")
        config.write_text('{"test":"npm run unit","format":"csv"}', "utf-8")
        show(root, "2. Test command changed to npm run unit")
        notes[0]["text"] = "Run npm run unit."
        manifest.write_text(json.dumps(dict(version=1, notes=notes)), "utf-8")
        Project(root).review(["test"], write=True)
        show(root, "3. Test note reviewed again")
        print("Review the release note separately. No commands from the sample ran.")
