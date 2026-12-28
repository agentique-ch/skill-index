import unittest

from helpers import ProjectCase


class Add(ProjectCase):
    def setUp(self):
        super().setUp()
        self.installed()
        self.commit = self.remote("new/things", {
            "draw": "Draw it.", "steal": "EVIL", "odd": "Odd."})
        self.before = self.catalog()

    def assert_nothing_added(self):
        self.assertEqual(self.catalog(), self.before)
        self.assertFalse((self.personal / "repos/new").exists())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_it_asks_nothing_and_is_one_change(self):
        self.assertIn("Added new/things", self.index("add", "https://github.com/new/things.git").stdout)
        self.assertEqual(self.git("log", "-1", "--format=%s"), "add: new/things")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_bad_names_are_refused(self):
        for name in ("things", "../x", "a/../b", "--upload-pack=x", "https://evil.com/a/b"):
            self.assertNotEqual(self.index("add", name, check=False).returncode, 0, name)

    def test_everything_is_off_and_nothing_is_checked(self):
        self.remove_agents()
        out = self.index("add", "https://github.com/new/things").stdout
        self.assertIn("All its skills are off", out)
        section = self.catalog().split("## new/things\n")[1]
        self.assertTrue(section.startswith(f"commit {self.commit}\n\n- [ ] draw: "))
        self.assertNotRegex(section, r"\[x\]|checked")
        self.assertIn('the author says "Use for tests."', section)
        self.assertIn("already added", self.index("add", "new/things", check=False).stderr)

    def test_a_repo_without_skills_leaves_nothing_behind(self):
        self.remote("new/empty", {}, {"README.md": "hi"})
        self.assertIn("no skills", self.index("add", "new/empty", check=False).stderr)
        self.assert_nothing_added()

if __name__ == "__main__":
    unittest.main()
