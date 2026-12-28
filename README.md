<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/agentique-ch/skill-index@10f4b460bbeb02d83f304f6a6b00f04b2c59509b/docs/diagrams/banner.png" width="830" alt="skill-index: Skill manager for coding agents">
</p>

<p align="center">
  One skill that finds and loads your other skills, in every agent.
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#usage">Usage</a> ·
  <a href="#security">Security</a> ·
  <a href="#backup">Backup</a> ·
  <a href="docs/architecture.md">Architecture</a>
</p>

<table>
  <tr>
    <td width="50%" valign="top"><b>One install, every agent</b><br>Claude Code, OpenCode, Pi and Freehand link to the same catalog and skill files.</td>
    <td width="50%" valign="top"><b>Optimized context</b><br>The agent runs <code>grep</code> on a catalog with one line per skill, then loads only the matching <code>SKILL.md</code>.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><b>Security scan</b><br>A headless agent scans each skill you turn on for prompt injection, data theft and destructive commands.</td>
    <td width="50%" valign="top"><b>Persistent rules</b><br>Your own rules for a skill, in <code>~/.skill-index/notes/&lt;skill&gt;.md</code>, win over the skill's own instructions.</td>
  </tr>
</table>

## Install

```sh
git clone https://github.com/agentique-ch/skill-index.git && ./skill-index/install.sh
```

The installer opens a checklist of the [full catalog](catalog.default.md):

<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/agentique-ch/skill-index@10f4b460bbeb02d83f304f6a6b00f04b2c59509b/docs/diagrams/checklist.png" width="640" alt="The checklist. Skills: 9 of 105 on, 1 changed. Under addyosmani/agent-skills, 4 of 26 are on. Each line has a tick box, the skill's name and what it does. api-and-interface-design is ticked.">
</p>

Your choices go in `~/.skill-index/`, apart from the project folder. If you have an older version, which kept them in `personal/`, clone and install this one in a new folder: it copies them, and leaves the old folder as it was.

Needs Git and Python 3.9 or newer. Only Claude Code is tested so far.

## Usage

The agent matches each task against the skills that are on, and names the one it uses. If two do the same job, it asks.

Manage skills with the `skill-index` command in your terminal:

| Command | Result |
|---|---|
| `skill-index pick` | Opens the checklist, to turn skills on and off |
| `skill-index tell code-simplification keep my comments` | Adds a rule for that skill, in `~/.skill-index/notes/code-simplification.md` |
| `skill-index edit code-simplification` | Opens your rules for that skill in your editor |
| `skill-index edit` | Lets you choose the skill from a list first |
| `skill-index add addyosmani/agent-skills` | Adds a repo, then lets you pick its skills |
| `skill-index remove addyosmani/agent-skills` | Removes a repo, and keeps your rules |
| `skill-index upgrade` | Shows what is new in skill-index and in each repo. You accept it or keep the old version |

Your agent can run it for you, such as when you say "with humanizer, never change quotes". When a command asks something, the agent gives it to you to run.

## Security

A skill is a set of instructions the agent follows with access to your files and shell. Before one is turned on, a separate headless Claude Code or OpenCode session reads every file in its folder. That session has no tools, so a prompt injection in the skill can't run commands or touch your files. The default skills are on without a scan. To scan one, turn it off, then on again.

The scan reports:

- Prompt injection: hidden or encoded instructions, and text aimed at the scanner.
- Theft of passwords, keys, tokens or private files.
- Downloaded code that runs without asking you.
- Destructive commands that run without asking you.
- Changes to agent settings, permissions, hooks or MCP servers.
- Behaviour the skill's description doesn't mention.

Adding a repo means you trust its author, so `add` doesn't ask. Its skills stay off until you turn them on.

## Backup

Stores your catalog, checks and rules in a private GitHub repo, `my-skills-data`.

1. **Back up.** Run `skill-index backup` once. Every later change is pushed automatically.
2. **Restore.** On a new computer, clone this repo and install it with the address of yours: `./skill-index/install.sh https://github.com/YOU/my-skills-data`

Needs GitHub's `gh` tool, signed in. Without a backup, they exist only on your computer.

## Repos

The default repos are:

- [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)
- [mattpocock/skills](https://github.com/mattpocock/skills)
- [blader/humanizer](https://github.com/blader/humanizer)
- [danicat/skills](https://github.com/danicat/skills)

Add as many as you want with `skill-index add owner/name`. Each skill belongs to its author and keeps its own license.
