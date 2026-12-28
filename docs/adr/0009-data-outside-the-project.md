# 9. Your data lives outside the project

Accepted, 2026-12-28.

**Decision:** your choices are in `~/.skill-index/`, a Git repo of its own: `catalog.md`, `checks.json`, `notes/` and the skill repos, which Git ignores there. The project folder holds only public code. A check is kept in `checks.json` under Git's hash of the skill's files.

**Why:** with two repos, there is nothing private to push to the public project. A failed command can go back with a Git reset, and the project updates with a plain `git pull --ff-only`. A check that is found by its files can't count for other files.

**Cost:** a new computer needs the project and the address of your backup.

**Rejected:**

- A private repo nested in the project folder: cleaning the project can delete it.
- Choices and public code in one repo: a hook, renamed remotes and address checks would have to stop a wrong push.
