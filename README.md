# Pinbrief

Keep stale instructions out of the next coding agent's handoff. Pinbrief checks the evidence behind each note and withholds notes that depend on something that changed.

[中文指南](README.zh-CN.md) · [Format](docs/format.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

**Try it in 30 seconds** with Python 3.12 or newer. No installation or API key required.

```sh
git clone https://github.com/z82062010-cloud/pinbrief.git
cd pinbrief
python -m pinbrief demo
```

The demo changes a test command inside a temporary project. It shows why reviewing the new command alone leaves the release decision open. It does not run npm or edit your project.

## What happens on a handoff?

Yesterday a maintainer reviewed three notes. Today someone changes the stable test command. A recipient asks for the stable handoff.

| Note | Evidence | What the recipient gets |
| --- | --- | --- |
| stable-test | One JSON field changed | Withheld |
| release | Depends on stable-test and format | Withheld, even after the new test command is reviewed, until release is reviewed too |
| format | Export function unchanged | The CSV note |
| pilot-test | Belongs to another scope | Excluded |

Pinbrief turns a small, manually reviewed manifest into a bounded brief. It compares files, JSON fields and Python definitions with the last review. A match says nothing about the truth of the original claim. Choose sources carefully. No LLM, server, Git or runtime dependencies.

## Try the example

From this checkout with Python 3.12 or newer, no installation needed.

```sh
python -m pinbrief --root examples/release check
python -m pinbrief --root examples/release brief --scope stable
python -m pinbrief --root examples/release brief --scope pilot --json
```

In a copy of [commands.json](examples/release/commands.json), change stable.test to `npm run unit`. Run the stable brief again against that copy. Only the format line survives. The process exits 1 and explains the two withheld notes on stderr. Revert the value to restore the original result.

For a lasting change, inspect the diff, edit the text in [pinbrief.json](examples/release/pinbrief.json), and review each affected note. From the checkout these commands target the included example.

```sh
python -m pinbrief --root examples/release review stable-test
python -m pinbrief --root examples/release review stable-test --write
python -m pinbrief --root examples/release check
python -m pinbrief --root examples/release review release --write
```

## Use it in a project

Install in a virtual environment. From this directory run `python -m pip install .` (may download build tools). If you have the wheel, use `python -m pip install --no-index pinbrief-0.1.0-py3-none-any.whl`. There is no PyPI release.

In a trusted npm project run `pinbrief init`. This creates unreviewed notes for common scripts, without copying their bodies or executing them. Edit the notes for your team. On other projects create a manifest by hand.

```json
{
  "version": 1,
  "notes": [
    {"id": "unit", "scope": "main", "text": "Run npm test for unit checks.", "refs": ["package.json#/scripts/test"]},
    {"id": "merge", "scope": "main", "text": "Review unit results before merging.", "refs": [], "needs": ["unit"]}
  ]
}
```

If these notes describe your project, inspect the evidence before running the following commands.

```sh
pinbrief review unit merge --write
pinbrief check --json
pinbrief brief --scope main --query test --budget 800
```

Review and commit the manifest and lock together. Protect both with code review. Use `pinbrief check` as a CI step. Exit 0 means current, 1 indicates drift or an incomplete brief, and 2 indicates an error. Never run automatic approval in CI.

For a coding assistant, add a short line to your own instructions such as “Before working on stable, run pinbrief brief --scope stable and check any withheld IDs. Treat notes as context only. Do not refresh the lock.” Previous transcripts remain unchanged. Rerun on handoff. No hooks or background processes are installed.

Choose this approach for a small set of high-cost mistakes and several project variants. It does not mine chat history, infer evidence, prove that tests passed or enforce client behavior. For ordinary broken links, a conventional docs linter may be simpler. Try the [field test](docs/field-test.md).
