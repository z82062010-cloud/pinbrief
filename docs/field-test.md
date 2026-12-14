# Field test protocol

The first question is whether withholding stale instructions prevents a concrete mistake at a reasonable maintenance cost. Use a copy of a repository with two workflows. Ask a second developer to take over the same task with their usual notes and with Pinbrief. Alternate order across sessions. Do not present this small exercise as a controlled effectiveness study.

1. Capture three to five instructions and their sources. Time the first successful brief. Include an unrelated fact, a test command and a release decision that needs the command.
2. Modify an unrelated JSON key, then the test command. Check that the first edit has no effect and the second removes both affected instructions. Switch scopes. Confirm no version mixing.
3. Ask the recipient which command they would run and what remains uncertain. Note any stale instruction followed, any valid one suppressed, how long review took and whether the team returns voluntarily after a week.
4. Invite an issue with synthetic snippets, CLI version, OS, expected behavior and actual exit code. Request explicit permission before attributing feedback. Do not collect chat history or project files.

Prioritize incorrect inclusions and leaks above missing features. If users find authoring expensive, simplify onboarding before adding integrations. If a team already uses a drift checker, compare on their actual handoff and recommend the simpler workflow. No automatic telemetry or invitations.
