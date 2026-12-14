# Manifest and review semantics

Use UTF-8. Place `pinbrief.json` and the generated `pinbrief.lock.json` at the project root. The CLI does not search parent directories. Use `--root DIR` before the subcommand. The [example](../examples/release/pinbrief.json) covers all note fields.

| Field | Contract |
| --- | --- |
| version | Integer 1 |
| notes | 1–128 objects. No duplicate IDs, duplicate JSON keys or unknown fields |
| id, scope | Lowercase ASCII letter followed by up to 47 lowercase letters, digits, hyphens or underscores |
| text | One reviewed line, 1–500 characters. No control characters or outer whitespace |
| refs | Required array of 0–16 distinct relative references, up to 256 characters each |
| needs | Optional array of 0–16 distinct same-scope IDs. The graph must be acyclic |

Every note requires a reference or a prerequisite. Maximum 128 references and 64 distinct files per scan. Each file must be a single regular UTF-8 text file up to 1 MiB. Use forward slashes. No hidden components, tilde paths, links, restricted names or manifest self-references. See [security](../SECURITY.md).

| Reference | Value bound to the review |
| --- | --- |
| `src/run.ts` | All text, ignoring an initial UTF-8 BOM and normalizing CRLF/CR to LF |
| `package.json#/scripts/test` | Selected JSON value. Object key order and JSON whitespace are immaterial. Use ~1 for slash, ~0 for tilde, decimal array indices without leading zeros. No URI decoding. Ambiguous numbers or duplicate keys fail closed |
| `app.py#py:Client.run` | Unique direct Python class/function path. From first decorator or definition line to the last syntax line, inclusive. Moving the definition alone does not cause drift. Includes same-line comments. Excludes external dependencies, trailing comment lines and runtime rebinding |

Each lock entry holds a digest of the complete normalized note including ordered bindings, a digest for each selected value, and a digest of each prerequisite entry. Hash input is sorted compact UTF-8 JSON with SHA-256. Lock entries contain no raw source excerpts. A change to any prerequisite propagates even after that prerequisite is approved. Exact reversion restores the previous state if its review was never replaced.

| State | Meaning and next step |
| --- | --- |
| current | Selected values match the recorded review. Semantic correctness still requires judgment |
| unreviewed | No baseline. Review text and evidence before writing a pin |
| unavailable | Missing, disallowed, invalid or ambiguous evidence. Fix the numbered reference |
| blocked | A prerequisite is not current. Inspect it first |
| changed | Note, binding, value or upstream revision differs. Recheck the claim |
| removed | An orphaned lock entry. After inspecting the deletion, retire it with `review ID --write`. Only global check reports it |

`review ID [ID ...]` previews the previous states and intended actions. Add `--write` to apply the entire named batch in topological order. No wildcard or automatic refresh. A review can still approve a false statement. Require a human to inspect the actual diff. Do not automatically approve generated notes.

`brief --scope S` emits only current notes, prerequisite first. Ranking uses shared English words and Chinese characters and bigrams. Ties use topological order. Query affects priority, not eligibility. The default 1,600-character budget (1–50,000) includes IDs, spaces and one logical LF per line. A dependent is omitted if its required group cannot fit. Metadata and JSON framing are outside this budget.

`check --json` and `review --json` produce arrays of rows. `brief --json` returns scope, lines, omitted IDs and withheld status rows. In text mode brief sends diagnostics to stderr. Exit 0 means complete or a successful review operation, 1 means drift or an incomplete brief, 2 means invalid inputs or operational failure. A preview does not write a lock. In shell automation handle 1 explicitly.
