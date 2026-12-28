"""The real command, in a process or a terminal of its own. Everything else runs index.main() with prepared answers."""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import unittest

from helpers import ROOT, World, run, write

Q = "q cancel"  # the last line of the checklist, so it has been drawn


class Terminal(World):
    def test_from_install_to_a_skill_of_your_own(self):
        shutil.rmtree(self.home)
        self.home.mkdir()
        out = run(self.project / "install.sh", "--yes").stdout
        self.assertIn('export PATH="$HOME/.local/bin:$PATH"', out)
        self.assertIn(f"run: python3 '{self.project}/index.py'", out)
        os.environ["PATH"] = f"{self.home}/.local/bin:{os.environ['PATH']}"
        self.assertTrue(run(self.project / "install.sh", "--yes").stdout.endswith("To change them, run: skill-index pick\n"))
        self.assertIn("good/tools: 1 of 3 on", run("skill-index").stdout)
        self.remote("you/my-skills", {"release-notes": "Write them."})
        run("skill-index", "add", "you/my-skills")
        code, out = self.terminal("pick", keys=[(Q, "/release\n \n"), ("Which agent?", "1\n"), ("Turn these on?", "y\n")])
        self.assertEqual(code, 0, out)
        run("skill-index", "tell", "release-notes", "keep", "it", "short")
        self.assertEqual(self.on(), ["tidy", "release-notes"])
        self.assertIn("Write them.", self.file("you/my-skills", "release-notes").read_text())
        self.assertIn("keep it short", (self.data / "notes/release-notes.md").read_text())

    def test_help_shows_every_command_with_an_example(self):
        out = run(self.project / "index.py", "--help").stdout
        for line in ("pick ", "tell code-simplification keep my comments  # ", "edit code-simplification ", "add addyosmani/agent-skills ",
                     "remove addyosmani/agent-skills ", "upgrade ", "backup ", "install "):
            self.assertIn(f"\n  skill-index {line}", out)
        self.assertIn("example: skill-index add addyosmani/agent-skills", run(self.project / "index.py", "add", "--help").stdout)

    def test_the_checklist(self):
        before = self.catalog()
        for keys in (" q", " \x03", "\n"):
            code, out = self.terminal(keys=[(Q, keys)])
            self.assertEqual((code, self.catalog()), (0, before))
            self.assertIn("Nothing was changed", out)
        # the first match for "tidy code" is on, the one for "make a plan" is off and needs ask
        _, out = self.terminal("pick", keys=[(Q, "/tidy code\n \x1b/make a plan\n \n")])
        self.assertIn("On: plan, ask", out)
        self.assert_saved("on: plan, ask; off: tidy")

    def test_add_and_install_open_the_checklist(self):
        self.remote("new/pack", {"draw": "Sketch.", "paint": "Sketch.", "steal": "EVIL"})
        _, out = self.terminal("add", "new/pack", keys=[(Q, " \x1bOB \n"), ("Which agent?", "1\n"), ("Turn these on?", "y\n")])
        self.assertIn("Skills: 0 of 3 on", out)  # only those of this repo
        self.assertIn("2 skills to check first: draw, paint", out)
        self.assertEqual(self.on(), ["tidy", "draw", "paint"])
        code, out = self.terminal("install", keys=[(Q, "/steal\n \n"), ("Which agent?", "1\n"), ("to turn it on anyway", "\n")])
        self.assertEqual(code, 0, out)
        self.assertIn("Not approved", out)
        self.assertIn("Ready.", out)
        self.assertNotIn("steal", self.on())
        self.assert_saved()

    def test_edit(self):
        self.cli("tell", "tidy", "never touch tests")
        before = self.catalog()
        write(self.bin / "code", '#!/bin/sh\n[ "$1" = --wait ] && echo "- by hand" >> "$2"\necho ready\nsleep 20\n').chmod(0o755)
        _, out = self.terminal("edit", keys=[(Q, "q")])
        self.assertIn("tidy: (has rules) tidy code.", out)
        self.assertNotIn("[x]", out)
        self.assertIn("Nothing was changed", out)
        # a description is not searched, Enter does nothing while no skill matches, a space ticks nothing, and Ctrl-C keeps
        # what was saved in the editor's window
        code, out = self.terminal("edit", keys=[(Q, "/tidy code\n\n\x1b/prose\n \n"), ("ready", "\x03")])
        self.assertEqual(code, 0, out)
        self.assertIn("in: code --wait", out)
        self.assertEqual((self.data / "notes/prose.md").read_text(), "# My notes for prose\n\n- by hand\n")
        self.assertEqual(self.catalog(), before)
        self.assert_saved("note: prose")

    def test_stopping_at_a_question_changes_nothing(self):
        shutil.rmtree(self.home / ".freehand")
        before = self.snapshot()
        for key in ("\x03", "\x04"):
            code, out = self.terminal("install", keys=[("Do this?", key)])
            self.assertEqual(code, 130, out)
            self.assertIn("Stopped. Nothing more was changed.", out)
            self.assertNotIn("Traceback", out)
        self.assertEqual(self.snapshot(), before)

    def test_upgrade_starts_again_as_the_new_version(self):
        self.private_copy()
        code = (ROOT / "index.py").read_text().replace('f"Upgraded {section.repo}."', 'f"Upgraded {section.repo} as the new version."')
        self.publish({"index.py": code})
        self.remote("good/tools", {"ask": "Ask twice."})
        code, out = self.terminal("upgrade", keys=[("Upgrade skill-index?", "y\n"), ("Accept this version", "y\n")])
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("## skill-index"), 1)
        self.assertIn("Upgraded good/tools as the new version.", out)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        self.assertIn("skill-index is up to date", self.person("upgrade").stdout)


class Processes(World):
    ANSWER = "import sys, json; sys.path.insert(0, sys.argv[1]); import index; index.pick_agent = lambda _: 'claude'; " \
             "index.said_yes = lambda _: True; index.need_person = lambda _: None; index.in_terminal = lambda: True; names = json.loads(sys.argv[2]); " \
             "index.open_checklist = lambda sections: {id(s) for sec in sections for s in sec.skills if s.on or s.name in names}; " \
             "sys.exit(index.main(sys.argv[3:]))"

    def start(self, *command, on=()):
        process = subprocess.Popen([sys.executable, "-c", self.ANSWER, self.project, json.dumps(on), *command],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        self.addCleanup(lambda: process.poll() is None and os.killpg(process.pid, signal.SIGKILL))
        return process

    def until(self, ready):
        for _ in range(400):
            if ready():
                return
            time.sleep(0.02)
        self.fail("it took too long")

    def test_three_checks_at_once_and_one_command_at_a_time(self):
        names = ["a1", "a2", "a3", "a4", "a5"]
        self.add("new/pack", {name: "Fine." for name in names})
        before = self.catalog()
        write(self.bin / "wait", "")
        checking = self.start("pick", on=names)
        self.until(lambda: len(self.calls()) >= 3)
        time.sleep(0.3)
        self.assertEqual(len(self.calls()), 3)
        for command in (("tell", "tidy", "x"), ("install", "--yes")):
            self.assertIn("another command", run(self.project / "index.py", *command, check=False).stderr)
        run(self.project / "index.py")  # the list only reads
        checking.send_signal(signal.SIGTERM)  # like an agent's time limit does
        self.assertEqual(checking.wait(10), 143)
        self.assertEqual((len(self.calls()), self.catalog()), (3, before))
        self.assert_saved()
        write(self.bin / "go", "")
        self.assertEqual(self.start("pick", on=names).wait(30), 0)
        self.assertEqual(self.on(), ["tidy", *names])

    def stop(self, pattern, *command):
        """Stop a command while Git runs something that matches."""
        real = shutil.which("git")
        there = self.tmp / "there"
        fake = write(self.bin / "git", f'#!/bin/sh\ncase "$*" in {pattern})\n  {real} "$@"; touch "{there}"; sleep 60;;\n'
                                       f'esac\nexec {real} "$@"\n')
        fake.chmod(0o755)
        process = self.start(*command)
        self.until(there.exists)
        fake.unlink()
        process.send_signal(signal.SIGTERM)
        self.assertNotEqual(process.wait(30), 0)

    def test_a_stopped_command_goes_back(self):
        self.remote("good/tools", {"tidy": "Second version."})
        before = self.snapshot("checks.json")  # a check that was finished is kept
        self.stop('*" checkout "*', "upgrade", "good/tools")
        self.assertEqual(self.snapshot("checks.json"), before)
        self.assert_saved()
        shutil.rmtree(self.data / "repos/good")
        self.stop('*" fetch "*tools*', "install", "--yes")
        self.assertEqual(sorted(p.name for p in (self.data / "repos").iterdir()), ["fine"])


if __name__ == "__main__":
    unittest.main()
