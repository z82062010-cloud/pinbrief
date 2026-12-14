"""Console entry point. Only init and review --write change project state."""
import argparse
import json
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .evidence import Invalid
from .project import Project, initialize


def parser():
    p = argparse.ArgumentParser(prog="pinbrief", description="Check reviewed project notes against local evidence.")
    try:
        release = version("pinbrief")
    except PackageNotFoundError:
        release = "source"
    p.add_argument("--version", action="version", version="%(prog)s " + release)
    p.add_argument("--root", type=Path, default=Path.cwd(), help="directory containing pinbrief.json")
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="simulate a handoff in a disposable sample project")
    commands.add_parser("init", help="create unreviewed notes from common package.json scripts")
    for name, help_text in (("check", "report drift without printing notes"),
                            ("brief", "print current notes for one scope"),
                            ("review", "preview a review, optionally write it")):
        sub = commands.add_parser(name, help=help_text)
        sub.add_argument("--json", action="store_true", help="machine-readable output")
        if name == "review":
            sub.add_argument("ids", nargs="+", help="explicit note IDs, including retired ones")
            sub.add_argument("--write", action="store_true", help="record these reviews atomically")
        else:
            sub.add_argument("--scope", required=name == "brief")
        if name == "brief":
            sub.add_argument("--query", default="", help="prioritize matching terms")
            sub.add_argument("--budget", type=int, default=1600, help="max note characters with LF")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.command == "demo":
            from .demo import run
            run()
            return 0
        if args.command == "init":
            ids = initialize(args.root)
            print("Created pinbrief.json. Review the notes and scripts first.")
            print("Unreviewed:", *ids)
            return 0
        project = Project(args.root)
        if args.command == "brief":
            result = project.brief(args.scope, args.query, args.budget)
            if args.json:
                print(json.dumps(result, ensure_ascii=False))
            else:
                for line in result["lines"]:
                    print(line)
                for row in result["withheld"]:
                    print("withheld", row["id"], row["state"], file=sys.stderr)
                if result["omitted"]:
                    print("over budget:", *result["omitted"], file=sys.stderr)
            return int(bool(result["withheld"] or result["omitted"]))
        if args.command == "check":
            rows = list(project.examine(args.scope)[0].values())
        else:
            rows = project.review(list(dict.fromkeys(args.ids)), args.write)
        if args.json:
            print(json.dumps(rows, ensure_ascii=False))
        else:
            for r in rows:
                msg = [r["id"], r["state"], *r["reasons"]]
                if "action" in r:
                    msg.extend(["->", r["action"], "(written)" if r["written"] else "(preview)"])
                print("  ".join(msg))
        return int(args.command == "check" and any(r["state"] != "current" for r in rows))
    except (OSError, Invalid, RecursionError, UnicodeError) as exc:
        message = str(exc) if isinstance(exc, Invalid) else "cannot access project files"
        print("pinbrief:", message, file=sys.stderr)
        return 2
