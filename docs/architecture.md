# Architecture

Agents see one skill. It reads a catalog, picks a skill from it and loads that file.

```
agent → ~/.claude/skills/skill-index (link) → skill/SKILL.md
      → ~/.skill-index/catalog.md               one line per skill, [x] is on
      → ~/.skill-index/repos/<owner>/<repo>/…   the skill itself
      → ~/.skill-index/notes/<skill>.md         your notes, which win
```

## Parts

| Part | Job |
|---|---|
| `skill/SKILL.md` | Tells the agent how to find and load skills. Read on every task, so keep it short |
| `index.py` | The `skill-index` command, linked in `~/.local/bin`. Makes every change in `~/.skill-index/`, commits it, and pushes if there is a backup. Its `--help` is the only description of how to manage skills. Needs no extra Python packages |
| `security-check.md` | What the checking agent is told to look for in a skill |
| `describe.md` | Added to a check of a skill that has no catalog line yet, so that the agent proposes one |
| `install.sh` | Checks for Git and Python 3, then runs `index.py install`, which ends with the checklist |
| `catalog.default.md` | The default repos, their commits and skills |
| `~/.skill-index/` | Your data, a Git repo of its own: `catalog.md`, `checks.json` and `notes/` |
| `~/.skill-index/repos/` | The skill repos, as plain clones that Git ignores |
| `check.sh` | Runs all tests in small batches side by side, doc links included. They use a temporary home folder and stand-ins for GitHub and the agents. `tests/run_prompts.py` is separate: it runs a real agent |

## Rules

- Finding a skill only reads files. It never runs `index.py`.
- `index.py` is the only thing that writes to `~/.skill-index/`, except for what you edit by hand, such as a note. The next command that changes something commits those.
- Every change is one commit in `~/.skill-index/`. Edits by hand are committed before a command writes anything, so a failed command can go back to the last commit without losing them. Only `upgrade` changes the project folder, with a fast-forward.
- `~/.skill-index/` is built beside its place and moved there when it is complete, whether it starts from the defaults, a backup or an older version's `personal/` folder. That folder is only read.
- The catalog is the only record of which repos exist and at which commit. `match_repos()` makes the disk match it, after an install or a failed command.
- A repo is downloaded next to its place and moved there at the recorded commit, so a version nobody was shown is never in use.
- A clone with your own changes or commits is never changed or deleted. The command stops and names them.
- Turning a skill on checks it, unless its files were already checked. `index.py` sends every file in its folder to a fresh Claude Code or OpenCode run with all tools blocked. Adding a repo checks nothing. A skill that is on without a check is checked when you turn it off and on again. An update checks the skills that are on and changed. It links to the full comparison on GitHub, which is the only place that shows changes in files outside those folders. No check reads those.
- A check of a skill that is not described yet also proposes its catalog line, what it needs and which skills do the same job. That text is cleaned, and only names from the catalog count. It is used once the user says yes to turning the skill on.
- Questions are only answered by a person in a terminal. No flag answers one, except `--yes` of `install` and `backup`.
- `upgrade` brings the project to its newest version first and starts again as that version. Then it does the same for each repo.
- `checks.json` has each check and its approval under Git's hash of the skill's folder, so they count only for exactly those files. Every command that changes something first turns off skills whose check has a concern nobody approved, or whose files are not the ones that were checked, such as after combining two computers. A skill that is on without a check, such as a default one, is recorded with its files too.
- Changes are pushed only after `skill-index backup`, and only while `origin` is the same private repo. If another computer pushed first, the message has the Git command to combine them.
- Skills that do the same job say so in their catalog lines, and the agent asks which to use. It also asks when a skill from outside the catalog, such as from a plugin, does the same job. The catalog can't list those, so only the agent can notice.
- Nothing from an added repo is ever run.
- Only the catalog decides what is on. An author's own setting, such as `disable-model-invocation`, doesn't matter here.
- The project can be cloned anywhere. Your data is always in `~/.skill-index/`, so the skill never needs to find the project.
- OpenCode also reads `~/.claude/skills`, so it finds two links to the same skill. That is fine.
- Never put personal data in the public project.
- Words used here are in the [glossary](glossary.md). Reasons are in the decision records:
  [markdown only](adr/0001-markdown-only.md),
  [whole repos](adr/0002-whole-repos.md),
  [nested personal repo](adr/0003-nested-personal-repo.md), replaced by [one private copy](adr/0006-private-copy.md),
  [when we scan](adr/0004-when-we-scan.md), replaced by [an agent checks a skill](adr/0007-agent-check.md),
  [one section per repo](adr/0005-one-section-per-repo.md),
  [one command manages skills](adr/0008-one-command.md),
  [your data lives outside the project](adr/0009-data-outside-the-project.md),
  [adding a repo means trust](adr/0010-adding-means-trust.md).
