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
        self.change()
        before = self.snapshot("checks.json")
        out = self.upgrade(yes=False).stdout
        for part in ("tidy: nothing found", "New skills: fresh", "+Tidy up twice.", "-Tidy up.", "You can't go back", "Kept the old version"):
            self.assertIn(part, out)
        self.assertLess(out.index("tidy: nothing found"), out.index("+Tidy up twice."))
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
        self.assertIn("tidy: nothing found", self.upgrade(yes=False).stdout)
        self.remote("good/tools", {"tidy": "Third."})
        self.remove_agents()
        self.assertIn("tidy: the check failed", self.upgrade().stdout)
        self.assertEqual(self.on(), [])
        self.remote("fine/words", {"extra": "New."})
        self.upgrade("fine/words", check=True)  # nothing to check, so no agent is needed

    def test_changes_in_files_that_skills_use_elsewhere_are_shown(self):
        shared = {"skills/shared.md": "One.", "rules/a.md": "One.", "rules/b.md": "One.", "README.md": "One."}
        self.add("new/pack", {"draw": "NEARBY", "paint": "Follow `../../rules/a.md`. See README.md.", "off": "Use ../../rules/b.md"}, shared)
        self.tick("draw", "paint")  # the check of draw says it uses ../shared.md
        self.remote("new/pack", {}, {name: "A harmful line." for name in shared})
        out = self.upgrade("new/pack", yes=False).stdout
        self.assertIn("Changes in skills that are on:\nnone\n", out)
        _, _, outside = out.partition("No check reads them:\n")
        self.assertTrue(outside.startswith("  rules/a.md, used by paint\n  skills/shared.md, used by draw\n"), outside)
        self.assertEqual(outside.count("+A harmful line."), 2)

    def test_a_repo_or_setting_cannot_hide_a_change(self):
        self.remote("good/tools", {}, {".gitattributes": "*.md -diff\n"})
        self.upgrade(check=True)
        self.remote("good/tools", {"tidy": "A harmful line."})
        run("git", "config", "--global", "diff.external", "true")
        out = self.upgrade(yes=False).stdout
        self.assertIn("+A harmful line.", out)
        self.assertIn("+A harmful line.", run("sh", "-c", re.search(r"Every change: (.*)", out)[1]).stdout)

    def test_a_skill_that_moves_is_shown(self):
        shutil.move(self.remotes / "good/tools/skills/tidy", self.remotes / "good/tools/extra-tidy")
        self.remote("good/tools", {})
        self.assertNotIn("Which agent?", self.upgrade().stdout)  # the same files elsewhere were checked
        self.remote("good/tools", {"tidy": "Something else entirely."})
        out = self.upgrade(yes=False).stdout.split("Changes in skills that are on:")[1]
        self.assertIn("tidy moved from extra-tidy to skills/tidy", out)
        self.assertIn("+Something else entirely.", out)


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
