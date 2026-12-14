"""Audit the release allowlist. Print locations only, never matched values."""
import re
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
FILES = """
.github/ISSUE_TEMPLATE/feedback.md .github/workflows/test.yml .gitignore
CONTRIBUTING.md LICENSE README.md README.zh-CN.md SECURITY.md
docs/format.md docs/field-test.md
examples/release/commands.json examples/release/exporter.py
examples/release/pinbrief.json examples/release/pinbrief.lock.json
pinbrief.json pinbrief.lock.json pyproject.toml
pinbrief/__init__.py pinbrief/__main__.py pinbrief/cli.py pinbrief/evidence.py
pinbrief/project.py pinbrief/rank.py pinbrief/demo.py tests/test_pinbrief.py tools/audit.py
""".split()
PATTERNS = [
    r"(?i)(?:gh[pousr]_|github_pat_|sk-|AIza|AKIA|ASIA|xox[baprs]-)[a-z0-9_-]{14,}",
    r"(?i)-----BEGIN [A-Z ]*PRIVATE KEY-----|eyJ[\w-]{10,}\.[\w-]{8,}\.",
    r"""(?i)(?:authorization|password|api[_-]?key|access[_-]?token|secret)\s*['"]?\s*[:=]\s*['"]?[\w/+=.-]{8,}""",
    r"(?i)(?:[a-z]:[\\/](?:users|home)[\\/]|/(?:home|Users)/[^/ ]+/|[\w.+-]+@[\w-]+\.\w+)",
    r"(?i)https?://[^/\s:]+:[^/\s]+@",
]


def inspect(name, raw):
    if not raw or len(raw) > 1_048_576 or b"\0" in raw:
        raise SystemExit(f"unexpected size or binary: {name}")
    for index, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if any(re.search(pattern, line) for pattern in PATTERNS):
            raise SystemExit(f"manual review required: {name} line {index}")


def main():
    for name in FILES:
        path = ROOT / name
        if path.is_symlink() or path.resolve() != path or not path.is_file():
            raise SystemExit(f"missing or indirect path: {name}")
        inspect(name, path.read_bytes())
    if (ROOT / ".git").exists():
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
        if set(filter(None, tracked)) - set(FILES):
            raise SystemExit("unexpected files in git index")
    print(f"checked {len(FILES)} source paths")
    for arg in sys.argv[1:]:
        with zipfile.ZipFile(arg) as archive:
            for name in archive.namelist():
                path = PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts or "\\" in name:
                    raise SystemExit("unexpected archive path")
                if arg.endswith(".whl"):
                    if not (name in FILES and name.startswith("pinbrief/") or
                            re.fullmatch(r"pinbrief-[0-9.]+\.dist-info/(?:METADATA|WHEEL|RECORD|"
                                         r"licenses/LICENSE|entry_points.txt|top_level.txt)", name)):
                        raise SystemExit("unexpected wheel member")
                elif name.partition("/")[2] not in FILES:
                    raise SystemExit("unexpected source archive member")
                inspect(name, archive.read(name))
            print(f"checked {len(archive.namelist())} archive members")


if __name__ == "__main__":
    main()
