<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/agentique-ch/skill-index@cc7d33ff3b99830c532cb39a1b646b631e774020/docs/images/banner.png" width="830" alt="skill-index: Skill manager for coding agents">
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
    <td width="50%" valign="top"><b>✅ One install, every agent</b><br>Claude Code, OpenCode, Pi and Freehand link to the same catalog.</td>
    <td width="50%" valign="top"><b>✅ Optimized context</b><br>The agent runs <code>grep</code> on a catalog with one line per skill.</td>
  </tr>
  <tr>
    <td width="50%" valign="top"><b>✅ Security scan</b><br>A headless agent scans each skill you turn on for prompt injection.</td>
    <td width="50%" valign="top"><b>✅ Persistent rules</b><br>Save your custom rules for a skill, overriding its instructions.</td>
  </tr>
</table>

## Install

```sh
git clone https://github.com/agentique-ch/skill-index.git && ./skill-index/install.sh
```

The installer opens a checklist of the [catalog](catalog.default.md):

<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/agentique-ch/skill-index@cc7d33ff3b99830c532cb39a1b646b631e774020/docs/images/checklist.png" width="640" alt="The checklist. Skills: 9 of 105 on, 1 changed. Under addyosmani/agent-skills, 4 of 26 are on. Each line has a tick box, the skill's name and what it does. api-and-interface-design is ticked.">
</p>

Needs Git and Python 3.9 or newer.

## Usage

The agent matches each task against the skills that are on and names the one it uses. If two do the same job, it asks.

Manage skills with the `skill-index` command:

| Command                                                 | Result                                                                             |
| ------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| `skill-index pick`                                      | opens the checklist to turn skills on and off                                      |
| `skill-index tell code-simplification keep my comments` | adds a rule for that skill, in `~/.skill-index/notes/code-simplification.md`       |
| `skill-index edit code-simplification`                  | opens your rules for that skill in your editor                                     |
| `skill-index edit`                                      | lets you choose the skill from a list first                                        |
| `skill-index add addyosmani/agent-skills`               | adds a repo, then lets you pick its skills                                         |
| `skill-index remove addyosmani/agent-skills`            | removes a repo, keeps your rules                                                   |
| `skill-index upgrade`                                   | shows what is new in skill-index and each repo; you accept or keep the old version |
| `skill-index backup`                                    | backs up your catalog, checks and rules to a private GitHub repo                   |

Your agent can run it for you — say "with humanizer, never change quotes". If a command asks something, the agent gives it to you to run.

## Security

When you turn a skill on, a headless Claude or OpenCode session **with no tools** reads every file in its folder, so a prompt injection can't run anything.

It looks for:

- Hidden or encoded instructions.
- Theft of passwords, keys, tokens or private files.
- Downloaded code or destructive commands.
- Changes to agent settings, permissions, hooks or MCP servers.
- Behaviour the skill's description doesn't mention.

Adding a repo means you trust its author. its skills stay off until you turn them on.

## Backup

Stores your catalog, checks and rules in a private GitHub repo, `skill-index-data`.

1. **Back up.** Run `skill-index backup` once. Every later change is pushed automatically.
2. **Restore.** On a new computer, clone this repo and install with your repo's address: `./skill-index/install.sh https://github.com/YOU/skill-index-data`

Needs GitHub's `gh` tool, signed in. Without a backup, they exist only on your computer.

## Skill Repos

These have been included by default:

- [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills)
- [mattpocock/skills](https://github.com/mattpocock/skills)
- [blader/humanizer](https://github.com/blader/humanizer)
- [danicat/skills](https://github.com/danicat/skills)

Add more with `skill-index add owner/name`.
