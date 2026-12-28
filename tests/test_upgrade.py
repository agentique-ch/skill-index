"""An update is checked and shown first, and changes nothing until the user accepts it."""
import os
import re
import shutil
import unittest

from helpers import World, run, write


class Upgrade(World):
    def upgrade(self, repo="good/tools", **answers):
        return self.person("upgrade", repo, **answers)

    def change(self):
        return self.remote("good/tools", {"tidy": "Tidy up twice.", "ask": "Ask EVIL things.", "fresh": "New."})

    def test_a_no_changes_nothing_and_keeps_the_check(self):
        old = re.search(r"## good/tools\ncommit (\w+)", self.catalog())[1]
        new = self.change()
        before = self.snapshot("checks.json")
        out = self.upgrade(yes=False).stdout
        for part in ("tidy: no threats found", "New skills: fresh", f"https://github.com/good/tools/compare/{old}...{new}\n", "You can't go back", "Kept the old version"):
            self.assertIn(part, out)
        self.assertEqual(self.snapshot("checks.json"), before)
        self.assert_saved()
        self.remove_agents()
        self.upgrade(check=True)
        self.assertEqual((self.on(), self.checked()), (["tidy"], ["tidy"]))  # not checked twice

    def test_a_yes_keeps_choices_and_notes(self):
        self.cli("tell", "tidy", "never touch tests")
        new = self.change()
        self.upgrade(check=True)
        self.assertIn("Tidy up twice.", self.file("good/tools", "tidy").read_text())
        self.assertIn(f"commit {new}\n", self.catalog())
        self.assertTrue(self.line("tidy").startswith("- [x] tidy: tidy code. [clean] →"))
        self.assertEqual([(self.check(name) or {}).get("model") for name in ("tidy", "plan", "ask")], ["fake-model", "some-model", None])
        self.assertRegex(self.catalog(), r"- \[ \] fresh: not described yet")
        self.assertIn("never touch tests", (self.data / "notes/tidy.md").read_text())
        self.assert_saved("upgrade: good/tools")
        self.assertIn("up to date", self.upgrade().stdout)
        for repo in ((), ("good/tools",)):
            self.assertIn("in their own terminal", self.cli("upgrade", *repo).stderr)

    def test_skills_the_author_removed_are_named_and_go(self):
        for name in ("tidy", "plan"):
            shutil.rmtree(self.remotes / "good/tools/skills" / name)
        self.remote("good/tools", {})
        out = self.upgrade().stdout
        self.assertIn("! tidy was on, but the author removed it.", out)
        self.assertNotIn("plan was on", out)
        self.assertIn("\nRemoved skills: plan, tidy\n", out)
        self.assertNotRegex(self.catalog(), r"\] (tidy|plan): ")
        self.assertIn("] ask: ", self.catalog())

    def test_a_skill_that_turns_bad_is_turned_off(self):
        self.tick("plan")  # and ask, which it needs
        self.change()
        out = self.upgrade().stdout
        self.assertIn("2 skills to check first: ask, tidy", out)  # only what is on and changed
        self.assertIn('ask: the check has concerns\n  Does ask.\n  SKILL.md:6 "Ask EVIL things."', out)
        self.assertIn("ask is off now", out)
        self.assertEqual(self.on(), ["plan", "tidy"])
        self.assertIn("It is evil.", self.tick("ask").stdout)
        self.tick("ask", approve=["ask"])
        self.assertIn("ask", self.on())
        self.assertEqual(len(self.calls()), 2)

    def test_a_failed_check_is_tried_again_and_turns_the_skill_off(self):
        self.change()
        real = os.readlink(self.bin / "claude")
        self.break_agent()
        self.assertIn("tidy: the check failed", self.upgrade(yes=False).stdout)
        (self.bin / "claude").unlink()
        (self.bin / "claude").symlink_to(real)
        self.assertIn("tidy: no threats found", self.upgrade(yes=False).stdout)
        self.remote("good/tools", {"tidy": "Third."})
        self.remove_agents()
        self.assertIn("tidy: the check failed", self.upgrade().stdout)
        self.assertEqual(self.on(), [])
        self.remote("fine/words", {"extra": "New."})
        self.upgrade("fine/words", check=True)  # nothing to check, so no agent is needed

    def test_a_skill_that_only_moves_needs_no_check(self):
        shutil.move(self.remotes / "good/tools/skills/tidy", self.remotes / "good/tools/extra-tidy")
        self.remote("good/tools", {})
        self.assertNotIn("Which agent?", self.upgrade(check=True).stdout)  # the same files elsewhere were checked
        self.assertEqual(self.on(), ["tidy"])
        self.assertIn("→ repos/good/tools/extra-tidy/SKILL.md", self.line("tidy"))


class Itself(World):
    """`upgrade` without a repo also upgrades skill-index. test_real.py has the yes, which starts a new process."""

    def test_a_no_goes_on_with_the_repos(self):
        self.publish({"README.md": "# Newer\n"})
        self.remote("good/tools", {"ask": "Ask twice."})
        (self.remotes / "fine").rename(self.tmp / "gone")
        out = self.person("upgrade", yes=False)
        self.assertIn("What is new:\n- project\n", out.stdout)
        self.assertIn("skill-index was not upgraded", out.stdout)
        self.assertIn("Kept the old version of good/tools", out.stdout)
        self.assertIn("fine/words: ", out.stderr)
        self.assertEqual((self.project / "README.md").read_text(), "# The project\n")

    def test_your_changes_to_the_project_are_never_lost(self):
        self.publish({"README.md": "# Newer\n"})
        write(self.project / "README.md", "# Mine\n")
        out = self.person("upgrade")
        self.assertIn("skill-index: it was not upgraded", out.stderr)
        self.assertIn("good/tools is up to date", out.stdout)
        run("git", "commit", "-qam", "mine", cwd=self.project)
        self.assertIn("it was not upgraded", self.person("upgrade").stderr)
        self.assertEqual((self.project / "README.md").read_text(), "# Mine\n")


if __name__ == "__main__":
    unittest.main()
