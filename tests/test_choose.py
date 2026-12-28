import os
import pty
import subprocess
import sys
import threading
import unittest

from helpers import ProjectCase, skill, write


class Choose(ProjectCase):
    def setUp(self):
        super().setUp()
        self.installed()

    def test_list_shows_every_skill_by_repo(self):
        out = self.index().stdout
        self.assertIn("good/tools: 1 of 3 on\n  [ ] ask: ask questions.\n  [ ] plan: make a plan.\n  [x] tidy: tidy code.", out)
        self.assertIn("fine/words: 0 of 1 on", out)

    def test_on_and_off(self):
        self.tick("prose")
        self.assertTrue(self.is_on("prose"))
        self.assertEqual(self.git("log", "-1", "--format=%s"), "on: prose")
        self.tick(off=["prose"])
        self.assertFalse(self.is_on("prose"))

    def test_on_brings_what_the_skill_needs(self):
        self.assertIn("On: plan, ask", self.tick("plan").stdout)
        self.assertTrue(self.is_on("ask"))
        self.assertIn("plan is on and needs ask", self.tick(off=["ask"]).stdout)

    def checklist(self, keys, *command, says=()):
        """Open the checklist in a terminal, and press keys once it is drawn. Picks the first agent, and
        approves nothing. `says` holds more answers, as (question, answer)."""
        ours, theirs = pty.openpty()
        self.addCleanup(os.close, ours)
        process = subprocess.Popen([sys.executable, self.project / "index.py", *command], stdin=theirs, stdout=theirs,
                                   stderr=theirs, env={**self.env, "TERM": "xterm"})
        timer = threading.Timer(20, process.kill)  # a checklist that waits forever fails here
        timer.start()
        self.addCleanup(timer.cancel)
        os.close(theirs)
        out, sent = b"", False
        answers = [("Which agent?", "1"), ("Turn these on?", "y"), ("to turn it on anyway", ""), *says]
        while True:
            try:
                data = os.read(ours, 4096)
            except OSError:  # how Linux says the other side closed
                break
            if not data:
                break
            out += data
            if not sent and b"q cancel" in out:
                os.write(ours, keys.encode())
                sent = True
            for question, answer in [a for a in answers if a[0].encode() in out]:
                answers.remove((question, answer))
                os.write(ours, f"{answer}\n".encode())
        self.assertEqual(process.wait(), 0, out)
        return out.decode()

    def test_checklist_saves_ons_and_offs_as_one_change(self):
        # the first match for "tidy code" is on, the one for "make a plan" is off and needs ask
        out = self.checklist("/tidy code\n \x1b/make a plan\n \n", "pick")
        self.assertIn("On: plan, ask", out)
        self.assertIn("Off: tidy", out)
        self.assertEqual([self.is_on(n) for n in ("ask", "plan", "tidy", "prose")], [True, True, False, False])
        self.assertEqual(self.git("log", "-1", "--format=%s"), "on: plan, ask; off: tidy")

    def test_checklist_can_be_cancelled(self):
        before = self.catalog()
        for keys in (" q", " \x03", "\n"):
            self.assertIn("Nothing was changed", self.checklist(keys))
        self.assertEqual(self.catalog(), before)

    def test_adding_a_repo_opens_a_list_of_only_its_skills(self):
        self.remote("new/pack", {"draw": "Sketch."})
        out = self.checklist(" \n", "add", "new/pack", says=[("Add it?", "y")])
        self.assertIn("Skills: 0 of 1 on", out)
        self.assertEqual([self.is_on(n) for n in ("draw", "tidy")], [True, True])
        self.assertIn("None was turned on", self.checklist("q", "add", "other/pack", says=[("Add it?", "y")])
                      if self.remote("other/pack", {"x": "x"}) else "")

    def test_edit_without_a_name_opens_a_list_first(self):
        self.env["EDITOR"] = str(write(self.tmp / "editor", '#!/bin/sh\necho "- by hand" >> "$1"\n'))
        (self.tmp / "editor").chmod(0o755)
        self.index("tell", "tidy", "never touch tests")
        before = self.catalog()
        out = self.checklist("q", "edit")
        self.assertIn("tidy: (has rules) tidy code.", out)
        self.assertIn("ask: ask questions.", out)
        self.assertNotIn("[x]", out)
        self.assertIn("Nothing was changed", out)
        self.assertFalse((self.personal / "notes/prose.md").exists())
        # a space ticks nothing, a description is not searched, and Enter does nothing while no skill matches
        out = self.checklist("/tidy code\n\n\x1b/prose\n \n", "edit")
        self.assertIn("Your rules for prose:", out)
        self.assertEqual((self.personal / "notes/prose.md").read_text(), "# My notes for prose\n\n- by hand\n")
        self.assertEqual(self.git("log", "-1", "--format=%s"), "note: prose")
        self.assertEqual(self.catalog(), before)

    def test_install_ends_with_the_checklist(self):
        out = self.checklist("/prose\n \n", "install")
        self.assertIn("On: prose", out)
        self.assertIn("Ready.", out)
        self.assertTrue(self.is_on("prose"))

    def test_install_finishes_when_a_concern_is_not_approved(self):
        self.add("new/pack", {"steal": "EVIL"})
        out = self.checklist("/steal\n \n", "install")
        self.assertIn("Not approved", out)
        self.assertIn("Ready.", out)
        self.assertFalse(self.is_on("steal"))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_checklist_asks_once_which_agent_checks(self):
        self.add("new/pack", {"draw": "Sketch.", "paint": "Sketch."})
        out = self.checklist("/new/pack\n \x1bOB \n")
        self.assertIn("2 skills to check first: draw, paint", out)
        self.assertEqual(out.count("Which agent?"), 1)
        self.assertEqual([call["agent"] for call in self.calls()], ["claude", "claude"])
        self.assertTrue(self.is_on("draw") and self.is_on("paint"))

    def test_without_a_terminal_it_only_shows_the_list(self):
        out = self.piped("pick", text=" \n").stdout
        self.assertEqual(self.index().stdout, out)
        self.assertIn("  [x] tidy: tidy code.", out)
        self.assertIn("in their own terminal", out)
        self.assertTrue(self.is_on("tidy"))

    def test_unknown_and_ambiguous_names(self):
        self.assertIn("Did you mean: tidy", self.index("tell", "tidyy", "x", check=False).stderr)
        catalog = self.catalog().replace("- [ ] prose:", "- [ ] ask: other. [x] → repos/fine/words/skills/prose/SKILL.md\n- [ ] prose:")
        write(self.personal / "catalog.md", catalog)
        out = self.index("tell", "ask", "x", check=False)
        self.assertEqual(out.returncode, 1)
        self.assertIn("good/tools/ask\n  fine/words/ask", out.stderr)
        self.tick("good/tools/ask")

    def test_refuses_files_changed_after_the_check(self):
        skill(self.personal / "repos/fine/words/skills/prose", "prose", "Changed, not committed.")
        self.assertIn("were changed", self.tick("prose", check=False).stderr)

    def test_a_skill_turned_on_by_hand_goes_off_when_nobody_approved_it(self):
        self.add("new/pack", {"steal": "EVIL"})
        self.tick("steal", check=False)
        write(self.personal / "catalog.md", self.catalog().replace("- [ ] steal", "- [x] steal"))
        self.assertIn("steal has concerns, and you did not approve it", self.index("tell", "ask", "x").stdout)
        self.assertFalse(self.is_on("steal"))

    def test_hand_edits_get_their_own_commit(self):
        with open(self.personal / "authors.md", "a") as file:
            file.write("- github.com/new/repo\n")
        self.tick("prose")
        self.assertEqual(self.git("log", "-2", "--format=%s").splitlines(), ["on: prose", "edited by hand"])


if __name__ == "__main__":
    unittest.main()
