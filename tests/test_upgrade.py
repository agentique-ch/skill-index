import shutil
import unittest

from helpers import ROOT, ProjectCase, write


class Upgrade(ProjectCase):
    def setUp(self):
        super().setUp()
        self.installed()
        self.index("tell", "tidy", "never touch tests")
        self.before = self.catalog()
        self.new = self.remote("good/tools", {"tidy": "Tidy up twice.", "ask": "Ask EVIL things.", "fresh": "New."})

    def tidy(self):
        return (self.personal / "repos/good/tools/skills/tidy/SKILL.md").read_text()

    def test_shows_checks_and_changes_and_changes_nothing(self):
        disk, commit = self.snapshot(), self.git("rev-parse", "HEAD")
        out = self.upgrade("good/tools", yes=False).stdout
        for part in ("tidy: nothing found", "New skills: fresh", "+Tidy up twice.", "-Tidy up.",
                     "You can't go back", "Kept the old version"):
            self.assertIn(part, out)
        self.assertLess(out.index("tidy: nothing found"), out.index("+Tidy up twice."))
        self.assertEqual((self.snapshot(), self.git("rev-parse", "HEAD")), (disk, commit))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_accepting_keeps_choices_and_notes(self):
        self.upgrade("good/tools")
        self.assertIn("Tidy up twice.", self.tidy())
        self.assertIn(f"commit {self.new}\n", self.catalog())
        self.assertRegex(self.line("tidy"), r"^- \[x\] tidy: tidy code. \[clean\] \(checked .* by claude fake-model: nothing found")
        self.assertNotIn("checked", self.line("ask"))  # it is off, and changed
        self.assertIn("(checked 2026-12-25 by claude some-model", self.line("plan"))
        self.assertRegex(self.catalog(), r"- \[ \] fresh: not described yet")
        self.assertIn("never touch tests", (self.personal / "notes/tidy.md").read_text())
        self.assertIn("up to date", self.upgrade("good/tools", yes=False).stdout)

    def test_skills_the_author_removed_are_named_and_go(self):
        for name in ("tidy", "plan"):
            shutil.rmtree(self.remotes / "good/tools/skills" / name)
        self.remote("good/tools", {})
        out = self.upgrade("good/tools", yes=False).stdout
        self.assertIn("! tidy was on, but the author removed it.", out)
        self.assertNotIn("plan was on", out)
        self.assertIn("\nRemoved skills: plan, tidy\n", out)
        self.assertEqual(self.catalog(), self.before)
        self.upgrade("good/tools")
        self.assertNotRegex(self.catalog(), r"\] (tidy|plan): ")
        self.assertIn("] ask: ", self.catalog())

    def test_checks_only_skills_that_are_on_and_changed(self):
        self.tick("plan")
        self.assertIn("2 skills to check first: ask, tidy", self.upgrade("good/tools", yes=False).stdout)
        self.assertEqual(self.checked(), ["ask", "tidy"])  # plan turned ask on

    def test_a_check_is_kept_after_a_no(self):
        self.upgrade("good/tools", yes=False)
        self.remove_agents()
        self.upgrade("good/tools")
        self.assertTrue(self.is_on("tidy"))
        self.assertEqual(len(self.calls()), 1)

    def test_a_skill_that_turns_bad_is_turned_off(self):
        self.tick("ask")
        out = self.upgrade("good/tools", yes=False).stdout
        self.assertIn('ask: the check has concerns\n  Does ask.\n  SKILL.md:6 "Ask EVIL things."', out)
        self.assertTrue(self.is_on("ask"))
        out = self.upgrade("good/tools").stdout
        self.assertIn("ask is off now", out)
        self.assertEqual((self.is_on("ask"), self.is_on("tidy")), (False, True))
        self.assertIn("It is evil.", self.tick("ask", check=False).stdout)
        self.tick("ask", approve=["ask"])
        self.assertTrue(self.is_on("ask"))
        self.assertEqual(len(self.calls()), 2)

    def test_without_an_agent_a_changed_skill_goes_off(self):
        self.remove_agents()
        self.assertIn("tidy: the check failed", self.upgrade("good/tools").stdout)
        self.assertFalse(self.is_on("tidy"))
        self.tick("tidy", approve=["tidy"])
        self.assertTrue(self.is_on("tidy"))

    def test_an_update_without_changed_skills_needs_no_agent(self):
        self.remote("fine/words", {"extra": "New."})
        self.remove_agents()
        self.upgrade("fine/words")
        self.tick("prose")

    def test_changes_in_files_that_skills_use_elsewhere_are_shown(self):
        shared = {"skills/shared.md": "One.", "rules/a.md": "One.", "rules/b.md": "One.", "README.md": "One."}
        self.add("new/pack", {"draw": "NEARBY", "paint": "Follow `../../rules/a.md`. See README.md.", "off": "Use ../../rules/b.md"},
                 shared)
        self.tick("draw", "paint")  # the check of draw says it uses ../shared.md
        self.remote("new/pack", {}, {name: "A harmful line." for name in shared})
        out = self.upgrade("new/pack", yes=False).stdout
        self.assertIn("Changes in skills that are on:\nnone\n", out)
        _, _, outside = out.partition("No check reads them:\n")
        self.assertTrue(outside.startswith("  rules/a.md, used by paint\n  skills/shared.md, used by draw\n"), outside)
        self.assertEqual(outside.count("+A harmful line."), 2)

        self.remote("good/tools", {}, {"README.md": "Hi."})
        self.assertNotIn("No check reads them", self.upgrade("good/tools", yes=False).stdout)

    def test_it_needs_a_terminal(self):
        for repo in ((), ("good/tools",)):
            self.assertIn("in their own terminal", self.index("upgrade", *repo, check=False).stderr)
        self.assertEqual(self.catalog(), self.before)


class Itself(ProjectCase):
    """`upgrade` without a repo also upgrades skill-index."""

    def setUp(self):
        super().setUp()
        self.installed()

    def newer(self):
        hook = (ROOT / "hooks/pre-push").read_text() + "# newer\n"
        self.publish({"README.md": "# Newer\n", "hooks/pre-push": hook})
        return hook

    def readme(self):
        return (self.project / "README.md").read_text()

    def test_it_starts_again_as_the_new_version(self):
        for private in (False, True):
            if private:
                self.private_copy()
            hook = self.newer() if not private else None
            if private:
                self.publish({"README.md": "# Newest\n"})
            self.remote("good/tools", {"ask": f"Ask, {private}."})
            self.index("tell", "tidy", "x")
            out = self.person("upgrade", types="y\ny")
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertIn("What is new:\n- project\n", out.stdout)
            self.assertIn("Upgraded skill-index.", out.stdout)
            self.assertIn("Upgraded good/tools.", out.stdout)
            self.assertEqual(out.stdout.count("## skill-index"), 1)
            self.assertEqual(self.readme(), "# Newest\n" if private else "# Newer\n")
            if hook:
                self.assertEqual((self.project / ".git/hooks/pre-push").read_text(), hook)
            self.assertTrue((self.personal / "notes/tidy.md").exists())
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        self.assertIn("skill-index is up to date", self.upgrade().stdout)

    def test_a_no_goes_on_with_the_repos(self):
        old = self.readme()
        self.newer()
        self.remote("good/tools", {"ask": "Ask twice."})
        out = self.person("upgrade", types="n\ny").stdout
        self.assertIn("skill-index was not upgraded", out)
        self.assertIn("Upgraded good/tools.", out)
        self.assertEqual(self.readme(), old)

    def test_your_changes_to_the_project_are_never_lost(self):
        self.newer()
        write(self.project / "README.md", "# Mine\n")
        out = self.person("upgrade", types="y")
        self.assertIn("skill-index: it was not upgraded", out.stderr)
        self.assertIn("good/tools is up to date", out.stdout)
        self.assertEqual(self.readme(), "# Mine\n")
        self.git("commit", "-qam", "mine")
        self.assertIn("it was not upgraded", self.person("upgrade", types="y").stderr)  # now it is a conflict
        self.assertEqual((self.readme(), self.git("status", "--porcelain")), ("# Mine\n", ""))
        self.index("tell", "tidy", "x")

    def test_one_repo_leaves_skill_index_alone(self):
        self.newer()
        self.assertNotIn("skill-index", self.upgrade("good/tools").stdout)


if __name__ == "__main__":
    unittest.main()
