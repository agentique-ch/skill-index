# 9. Your data lives outside the project

Accepted, 2026-12-28. This replaces [6. One private copy](0006-private-copy.md).

**Decision:** your choices are in `~/.skill-index/`, a Git repo of its own: `catalog.md`, `checks.json`, `notes/` and the skill repos, which Git ignores there. The project folder holds only public code. A check is kept in `checks.json` under Git's hash of the skill's files, not on the catalog line.

**Why:** choices and public code shared a history, so a hook, renamed remotes and address checks had to stop a wrong push. With two repos there is nothing private to push. A failed command can go back with a Git reset, and the project updates with a plain `git pull --ff-only`. A check that is found by its files can't count for other files.

**Cost:** a new computer needs the project and the address of your backup. An older copy has to be moved over once: a fresh install copies your choices and leaves the old folder as it was.

**Rejected:** a private repo nested in the project folder, as in [ADR 3](0003-nested-personal-repo.md): cleaning the project can delete it.
