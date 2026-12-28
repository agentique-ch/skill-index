import os
import unittest
from unittest import mock

from helpers import ROOT, ProjectCase, write

import index


class Notes(ProjectCase):
    def setUp(self):
        super().setUp()
        self.installed()

    def test_a_note_is_saved_and_added_to(self):
        self.index("tell", "tidy", "never touch tests")
        self.index("tell", "tidy", "ask", "before   deleting")
        self.assertEqual((self.personal / "notes/tidy.md").read_text(),
                         "# My notes for tidy\n\n- never touch tests\n- ask before deleting\n")
        self.assertIn("tidy: tidy code. (has rules)", self.index().stdout)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_note_needs_a_real_skill(self):
        self.assertIn("no skill called nope", self.index("tell", "nope", "x", check=False).stderr)
        self.assertEqual(self.index("tell", "../../escape", "x", check=False).returncode, 1)

    def edit(self, script, check=True):
        self.env["EDITOR"] = f"'{write(self.tmp / 'my editor', script)}' --wait"
        (self.tmp / "my editor").chmod(0o755)
        return self.person("edit", "tidy", types="")

    def test_edit_opens_your_editor(self):
        self.edit('#!/bin/sh\n[ "$1" = --wait ] && echo "- by hand" >> "$2"\n')
        self.assertEqual((self.personal / "notes/tidy.md").read_text(), "# My notes for tidy\n\n- by hand\n")
        self.assertEqual(self.git("log", "-1", "--format=%s"), "note: tidy")
        out = self.edit('#!/bin/sh\necho "half" >> "$2"\nexit 1\n')
        self.assertIn("were not changed", out.stderr)
        self.assertNotIn("half", (self.personal / "notes/tidy.md").read_text())
        self.edit('#!/bin/sh\necho "# My notes for tidy" > "$2"\n')
        self.assertFalse((self.personal / "notes/tidy.md").exists())
        self.edit("#!/bin/sh\n")  # closed without writing anything
        self.assertFalse((self.personal / "notes/tidy.md").exists())
        self.env["EDITOR"] = "no-such-editor"
        self.assertIn("Set EDITOR", self.person("edit", "tidy", types="").stderr)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_the_editor_needs_a_terminal(self):
        for name in (("tidy",), ()):
            self.assertIn("in their own terminal", self.index("edit", *name, check=False).stderr)

    def test_which_editor_is_opened(self):
        for env, installed, found in (({"VISUAL": "a", "EDITOR": "b"}, ["code"], "a"), ({"EDITOR": "b"}, ["code"], "b"),
                                      ({}, ["nano", "zed", "code"], "code --wait"), ({}, ["nano", "zed"], "zed --wait"),
                                      ({}, ["nano"], "nano")):
            with mock.patch.dict(os.environ, env, clear=True), mock.patch("index.shutil.which", lambda n: n in installed):
                self.assertEqual(index.find_editor(), found)
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch("index.shutil.which", lambda _: None):
            self.assertRaises(index.Stop, index.find_editor)

    def test_it_waits_for_a_window_and_says_which(self):
        write(self.bin / "code", '#!/bin/sh\n[ "$1" = --wait ] && echo "- in a window" >> "$2"\n').chmod(0o755)
        out = self.person("edit", "tidy", types="").stdout
        self.assertIn("in: code --wait\nSave and close the file", out)
        self.assertIn("- in a window", out)

    def test_ctrl_c_keeps_what_was_saved_in_a_window(self):
        write(self.bin / "code", '#!/bin/sh\necho "- saved" >> "$2"\necho ready\nsleep 20\n').chmod(0o755)
        code, out = self.press("edit", "tidy", key="\x03", at="ready")
        self.assertEqual(code, 0, out)
        self.assertIn("- saved", (self.personal / "notes/tidy.md").read_text())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_the_skill_says_notes_are_read_after_and_win(self):
        text = (ROOT / "skill/SKILL.md").read_text()
        self.assertLess(text.index("Read the file after the last"), text.index("personal/notes/<name>.md"))
        self.assertIn("A note wins", text)

if __name__ == "__main__":
    unittest.main()
