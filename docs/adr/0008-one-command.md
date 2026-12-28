# 8. One command manages skills

Accepted, 2026-12-28.

**Decision:** skills are managed with the `skill-index` command, and its `--help` is the only place that explains how. `manage.md` is gone. The agent finds and uses skills that are on. It can run the same command when asked, but only a person in a terminal can answer its questions. There is no undo.

Each command is one word that reads like a sentence, such as `skill-index tell code-simplification keep my comments`. A repo is always written `owner/name`, because a repo and a skill can have the same name, such as `humanizer`.

**Why:** the instructions for agents repeated what the command does, and the two could drift apart. Ticking skills in a list of 105 is faster in a terminal, costs no tokens and can't be misread. Flags that passed on a user's answer, such as `--trust`, were a second way to answer each question, and needed rules on when an agent may use them.

The agent in the chat used to write the catalog line of a new skill. Now the check does, as it reads every file anyway.

**Cost:** an agent can't turn a skill on or off. An accepted version of a repo can't be rolled back. A harmful skill could influence its own catalog line, so the user sees the line before it is used.

**Rejected:**

- A slash command with a menu in each agent: more files to keep the same, and the list of skills still goes through the model.
- A second agent run for the catalog line: twice the cost.
