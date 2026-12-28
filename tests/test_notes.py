import unittest

from helpers import ROOT, ProjectCase


class Notes(ProjectCase):
    def setUp(self):
        super().setUp()
        self.installed()

    def test_a_note_is_saved_and_added_to(self):
        self.index("note", "tidy", "never touch tests")
        self.index("note", "tidy", "ask", "before   deleting")
        self.assertEqual((self.personal / "notes/tidy.md").read_text(),
                         "# My notes for tidy\n\n- never touch tests\n- ask before deleting\n")
        self.assertIn("tidy: tidy code. (has notes)", self.index("list").stdout)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_note_needs_a_real_skill(self):
        self.assertIn("no skill called nope", self.index("note", "nope", "x", check=False).stderr)
        self.assertEqual(self.index("note", "../../escape", "x", check=False).returncode, 1)

    def test_the_skill_says_notes_are_read_after_and_win(self):
        text = (ROOT / "skill/SKILL.md").read_text()
        self.assertLess(text.index("Read the file after the last"), text.index("personal/notes/<name>.md"))
        self.assertIn("A note wins", text)

if __name__ == "__main__":
    unittest.main()
