import unittest

from helpers import ProjectCase


class OwnSkills(ProjectCase):
    """Skills you wrote live in a repo of your own, which is added like any other."""

    def test_write_use_and_change_one(self):
        self.installed()
        self.remote("you/my-skills", {"release-notes": "Write them."})
        self.trust("you/my-skills")
        self.index("add", "you/my-skills")
        self.describe("release-notes", "write release notes. [changelog]")
        self.tick("release-notes")
        self.index("tell", "release-notes", "keep it short")
        line = next(line for line in self.catalog().splitlines() if "changelog" in line)
        self.assertTrue(line.startswith("- [x] release-notes: "))
        file = self.personal / line.split("→ ")[1]
        self.assertIn("Write them.", file.read_text())

        self.remote("you/my-skills", {"release-notes": "Write them in one page.", "standup": "Sum up."})
        self.assertIn("+Write them in one page.", self.upgrade("you/my-skills", yes=False).stdout)
        self.upgrade("you/my-skills")
        self.assertIn("one page", file.read_text())
        self.assertTrue(self.is_on("release-notes"))
        self.assertIn("- [ ] standup: ", self.catalog())
        self.assertIn("write release notes. [changelog]", self.catalog())


if __name__ == "__main__":
    unittest.main()
