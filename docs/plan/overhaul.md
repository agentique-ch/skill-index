# Overhaul skill-index: same features, about half the code

Goal: `index.py` from 1,643 to about 850 lines, tests from 2,450 to about 700, suite from 80s to under 10s. These are estimates.

**Stays:** one file, no dependencies, the checklist, the tool-less check, typed approval, AI-written catalog lines.
**Goes:** trusted authors, `personal/` inside the project, the push guards, custom rollback.

## Steps, one commit each

1. **Decisions first.** Add ADR 9 (your data in `~/.skill-index`, replaces ADR 6) and ADR 10 (adding a repo means you trust it). Save this plan in `docs/plan/`.
2. **Drop trusted authors.** Remove `authors.default.md`, `authors.md`, the question in `add`, and the checks in `fetch` and `upgrade`.
   - Story "I can only add repos from authors I trust" becomes "Adding a repo means I trust its author. Its skills stay off until I turn them on."
   - Your agent can then add any repo you ask for without a question. Turning a skill on still needs the check and you.
3. **Move your data** to `~/.skill-index/`, its own Git repo: `catalog.md`, `notes/`, and `repos/` (ignored by Git).
   - A failed command resets tracked files to the last commit. Hand edits are committed first, as now.
   - Delete the pre-push hook, the upstream renaming and the public-address checks.
   - Self-upgrade becomes `git pull --ff-only`.
   - `SKILL.md` and Claude Code's read permission use the new path.
4. **Simplify backup.** `backup` creates a private repo with only your data and pushes after each change. It still refuses a public repo. `install.sh <address>` restores on a new computer.
5. **Move checks to `checks.json`,** keyed by the hash of a skill's files, with approvals. It is backed up too. Old catalog lines are converted.
   - A skill that is on goes off if its check has an unapproved concern, or its files changed.
6. **Simplify rare cases.** A clone with your edits: stop and name the files, never delete them. Two computers that differ: show the Git command.
7. **Rewrite tests.** About 50 fast ones and 10 full CLI runs. An old safety test goes only when its replacement passes, or its feature is gone.
8. **Docs.** README, architecture, glossary and `--help`.

## Moving your own install

- Install from a fresh clone. It finds the old copy through the existing link, copies your choices, notes and checks, then moves the links.
- The old folder and `my-skill-index` on GitHub are not changed, so going back means running the old `install.sh`.
- The new backup needs a new private repo. I'd call it `my-skills-data`.
- An in-place upgrade of an old copy stops and explains this, without changing your choices.
- I test this on a copy, then ask before touching your real install or GitHub.

## Done when

- Your 17 skills that are on are still on after the move, with the same checks and notes.
- `./check.sh` passes, and `tests/run_prompts.py claude` does no worse than before. That one uses real Claude quota, so I'd ask first.
