"""Runs a project's command like in a terminal, with every answer given beforehand. Only for the tests: it replaces the
checklist and input(), which test_choose.py uses for real.

    python3 answers.py PROJECT '{"on": ["plan"], "off": [], "agent": "claude", "yes": true, "approve": [], "interrupt": ""}' [COMMAND...]
"""
import builtins
import curses
import json
import re
import sys

project, given, *command = sys.argv[1:]
sys.path.insert(0, project)
import index  # noqa: E402

given = json.loads(given)


def tick(_, shown):
    ticked = {id(s) for section in shown for s in section.skills if s.on}
    ticked |= {id(index.pick(shown, name)[1]) for name in given["on"]}
    return ticked - {id(index.pick(shown, name, prefer_on=True)[1]) for name in given["off"]}


def answer(question):
    print(question, flush=True)
    if given["interrupt"] and given["interrupt"] in question:
        raise KeyboardInterrupt
    if question.startswith("Which agent?"):
        return str(index.installed().index(given["agent"]) + 1) if given["agent"] else ""
    if "[y/N]" in question:
        return "y" if given["yes"] else ""
    name = re.match(r"Type (\S+) to turn it on anyway", question)[1]
    return name if name in given["approve"] else ""


curses.wrapper, curses.set_escdelay = tick, lambda _: None
index.in_terminal = sys.stdin.isatty = lambda: True
builtins.input = answer
sys.exit(index.main(command))
