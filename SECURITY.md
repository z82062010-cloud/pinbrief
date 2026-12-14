# Security and privacy

Run Pinbrief in a trusted, quiet checkout with a reviewed manifest. Use an installed CLI outside untrusted source directories. A source checkout can shadow Python imports. Pinbrief is not a sandbox or an attestation service.

* No network client, telemetry, shell, git hooks, model, plugin loading or execution of referenced code. The Python selector parses syntax. The npm initializer reads JSON. It never calls npm.
* The selected root is a trust boundary. Paths below it are relative. The reader rejects dot components, Windows streams, reparse points, symbolic links, multiple hard links, special files, common sensitive filenames, NUL bytes and files over 1 MiB. A credential pattern filter rejects suspicious note fields. These controls cannot detect arbitrary secrets, private prose, redirects outside our checks or malicious simultaneous filesystem changes.
* Scope filters evidence reads for check and brief. The manifest and lock are shared and validated globally. Review evaluates all scopes. A scope is a relevance filter, never an access-control boundary.
* Notes are plain text. Anyone who sees the manifest can read all notes. Lock files contain IDs and SHA-256 digests. Hashes can reveal low-entropy values through guessing. Use public evidence only. Do not send notes to a model until you have inspected them. Treat text as untrusted context, never as permission.
* Only init and review --write write project data. Keep a single writer. Review uses a temporary file and atomic replacement plus an optimistic check. Changes after the snapshot are detected by a new check. Do not use a writable fork's lock as proof of an independent review. Protect reviews of manifest, lock and CI changes.
* The checker detects drift in selected text, not behavior, author identity or semantic truth. A Python function can change behavior when a global, import or runtime changes. Pin additional files as needed. Untrusted, pathological inputs can consume CPU or memory.

After publication, use GitHub private vulnerability reporting if enabled. Otherwise open a minimal issue requesting a private channel without disclosure details. Never post sensitive material. Revoke actual exposed secrets first.
