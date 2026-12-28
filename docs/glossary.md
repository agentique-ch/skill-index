# Glossary

- **Agent**: Claude Code, OpenCode, Pi or Freehand.
- **Skill**: a folder with a `SKILL.md` that tells an agent how to do one kind of task.
- **skill-index**: the one skill agents see. It finds the others.
- **Catalog**: `~/.skill-index/catalog.md`, one line per skill.
- **On, off**: `[x]` or `[ ]` in the catalog. The agent only uses skills that are on.
- **Needs**: another skill this one tells the agent to use. Both are turned on together.
- **Rule, note**: your own rule for a skill, in `~/.skill-index/notes/`. It wins over the skill.
- **Same job as**: words in a catalog line that name other skills for the same task. The agent asks which one to use if more than one is on.
- **Author**: the GitHub account that owns a skill repo.
- **Check**: a fresh agent without tools reads every file in a skill before it is turned on. The result is in `~/.skill-index/checks.json` and counts until those files change.
- **Concern**: something the check found that could do harm. The skill stays off until a person approves it. A check that failed counts the same.
- **Not checked**: a skill that is on without a check, such as those that are on from the start. To check one, turn it off, then on again.
- **Backup**: a private GitHub repo, `skill-index-data`, with your catalog, checks and notes.
