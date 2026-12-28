import unittest

from helpers import ProjectCase


class EndToEnd(ProjectCase):
    def test_choose_skills_and_make_them_mine(self):
        self.installed()
        self.assertIn("tidy", self.index("list").stdout)
        self.index("on", "plan")
        self.index("off", "tidy")
        self.index("note", "plan", "at most five tasks")

        self.install()  # a second install keeps every choice
        self.assertEqual([self.is_on(n) for n in ("plan", "ask", "tidy")], [True, True, False])
        self.assertIn("five tasks", (self.personal / "notes/plan.md").read_text())
        for line in self.catalog().splitlines():
            if line.startswith("- [x]"):
                self.assertTrue((self.personal / line.split("→ ")[-1]).exists(), line)


if __name__ == "__main__":
    unittest.main()
