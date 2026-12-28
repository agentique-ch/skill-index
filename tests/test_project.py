import json
import os
import shutil
import signal
import subprocess
import sys
import time
import unittest

from helpers import ProjectCase, run, skill, write

import index


class TwoRepos(ProjectCase):
    """Your data is in ~/.skill-index, a Git repo of its own. The project only changes with `upgrade`."""

    def project_now(self):
        return [run("git", *command, cwd=self.project, env=self.env).stdout for command in (
            ("rev-parse", "HEAD"), ("remote", "-v"), ("status", "--porcelain", "--ignored"), ("diff",), ("diff", "--cached"))]

    def test_no_command_touches_the_project(self):
        self.installed()
        write(self.project / "README.md", "# Mine\n")
        before = self.project_now()
        self.remote("good/tools", {"tidy": "Second version."})
        self.remote("new/pack", {"draw": "Fine."})
        self.tick("plan", off=["tidy"])
        self.upgrade("good/tools")
        for command in (("tell", "tidy", "x"), ("add", "new/pack"), ("remove", "new/pack"), ("install", "--yes")):
            self.index(*command)
        self.private_copy()
        self.assertEqual(self.project_now(), before)

    def test_what_the_user_edits_during_a_failed_command_is_kept(self):
        self.installed()
        self.add("new/pack", {"draw": "Fine."})
        before = self.catalog()
        agent = self.bin / "claude"
        agent.unlink()
        write(agent, f'#!/bin/sh\nmkdir -p "{self.data}/notes"; echo "- late edit" >> "{self.data}/notes/tidy.md"\nexit 1\n').chmod(0o755)
        self.break_git('*" -m check: "*')
        self.assertEqual(self.tick("draw", check=False).returncode, 1)
        self.assertIn("late edit", (self.data / "notes/tidy.md").read_text())
        self.assertEqual(self.catalog(), before)

    def test_only_the_projects_own_git_repo_counts(self):
        other = self.tmp / "other"
        run("git", "init", "-q", other, env=self.env)
        self.env.update(GIT_DIR=str(other / ".git"), GIT_WORK_TREE=str(other), GIT_INDEX_FILE=str(other / "index"))
        self.install()
        self.tick("prose")
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            del self.env[name]
        self.assertEqual(self.git("log", "-1", "--format=%s"), "on: prose")
        self.assertEqual(run("git", "for-each-ref", cwd=other, env=self.env).stdout, "")

    def test_a_user_who_signs_commits_is_never_asked_to(self):
        for key, value in (("commit.gpgsign", "true"), ("gpg.program", "false")):  # a signing program that always fails
            run("git", "config", "--global", key, value, env=self.env)
        self.install()
        self.tick("prose")
        self.assertEqual(self.git("log", "-1", "--format=%s"), "on: prose")

    def test_a_broken_clone_never_leads_to_the_project(self):
        self.installed()
        head = self.git("rev-parse", "HEAD")
        shutil.rmtree(self.data / "repos/good/tools/.git")
        self.assertIn("not a clone that Git can read", self.install(check=False).stdout)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertTrue((self.data / "repos/good/tools/skills").exists())
        shutil.rmtree(self.data / "repos/good/tools")
        self.install()
        self.tick("ask")

    def test_deleted_choices_come_back(self):
        self.installed()
        self.tick("prose")
        self.index("tell", "tidy", "x")
        shutil.rmtree(self.data / "notes")
        (self.data / "catalog.md").unlink()
        self.assertIn("Run ", self.tick("ask", check=False).stderr)
        self.assertIn("they are back", self.install().stdout)
        self.assertTrue(self.is_on("prose"))
        self.assertTrue((self.data / "notes/tidy.md").exists())

    def test_two_computers_can_be_combined(self):
        self.installed()
        self.private_copy()
        first = self.new_computer()
        self.install()
        self.tick(off=["tidy"])
        self.index("tell", "ask", "from two")
        self.use(first)
        self.tick("prose")
        self.git("pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
        self.assertEqual((self.is_on("tidy"), self.is_on("prose")), (False, True))
        self.assertTrue((self.data / "notes/ask.md").exists())

    # stopped halfway

    def stop(self, pattern, command):
        """Stop a command, like an agent's time limit does, while Git runs something that matches."""
        real = shutil.which("git")
        fake = write(self.bin / "git", f'#!/bin/sh\ncase "$*" in {pattern})\n  {real} "$@"; touch "{self.tmp}/there"; sleep 60;;\n'
                                       f'esac\nexec {real} "$@"\n')
        fake.chmod(0o755)
        process = subprocess.Popen(command, env=self.env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        for _ in range(400):
            if (self.tmp / "there").exists():
                break
            time.sleep(0.05)
        fake.unlink()
        process.send_signal(signal.SIGTERM)
        self.assertNotEqual(process.wait(30), 0)
        try:
            os.killpg(process.pid, signal.SIGKILL)  # the sleep above
        except ProcessLookupError:
            pass
        (self.tmp / "there").unlink()

    def test_a_stopped_download_leaves_nothing_in_place(self):
        self.remote("good/tools", {"tidy": "Newer, not checked."})
        self.stop('*" fetch "*tools*', [self.project / "install.sh"])
        self.assertEqual([p.name for p in (self.data / "repos").iterdir()], [])
        self.install()
        self.assertIn("Tidy up.", (self.data / "repos/good/tools/skills/tidy/SKILL.md").read_text())

    def test_a_stopped_update_goes_back(self):
        self.installed()
        before = self.snapshot()
        self.remote("good/tools", {"tidy": "Second version."})
        self.stop('*" checkout "*', self.answering("upgrade", "good/tools"))
        checks = str(self.data / "checks.json")  # the check itself was finished, so it is kept
        self.assertEqual({**self.snapshot(), checks: 0}, {**before, checks: 0})
        self.assertEqual(self.git("status", "--porcelain"), "")

    # repos on disk

    def test_edits_in_a_clone_are_never_lost(self):
        self.installed()
        path = self.data / "repos/good/tools"
        new = self.remote("good/tools", {"tidy": "Second version."}, {".gitignore": "*.log\n"})
        self.upgrade("good/tools")
        self.remote("good/tools", {"tidy": "Third version."})
        for name, commands in (("skills/tidy/mine.md", [["remove"], ["upgrade"]]), ("ignored.log", [["remove"]])):
            edit = write(path / name, "my edit")
            for command in commands:
                out = (self.upgrade if command == ["upgrade"] else lambda *a, **k: self.index("remove", *a, **k))("good/tools", check=False)
                self.assertIn("changes of yours", out.stderr)
                self.assertIn(name, out.stderr)
                self.assertEqual(edit.read_text(), "my edit")
                self.assertIn(f"commit {new}", self.catalog())
            edit.unlink()
        self.index("remove", "good/tools")
        self.assertFalse(path.parent.exists())

    def test_a_commit_in_a_clone_is_never_lost(self):
        self.installed()
        path = self.data / "repos/good/tools"
        skill(path / "skills/tidy", "tidy", "My own version.")
        run("git", "commit", "-qam", "mine", cwd=path, env=self.env)
        for out in (self.install(check=False), self.index("remove", "good/tools", check=False)):
            self.assertRegex(out.stdout + out.stderr, r"changes of yours.*\n  commit [0-9a-f]+ mine")
            self.assertIn("My own version.", (path / "skills/tidy/SKILL.md").read_text())

    def test_an_edited_clone_that_is_not_in_the_catalog_is_kept(self):
        self.installed()
        edit = write(self.data / "repos/fine/words/mine.md", "my edit")
        text = self.catalog()
        write(self.data / "catalog.md", text[:text.index("## fine/words")])
        self.assertIn("changes of yours", self.install().stdout)
        self.assertEqual(edit.read_text(), "my edit")


class OldCopy(ProjectCase):
    """Moving from a version that kept your choices in personal/, inside the project folder."""

    def setUp(self):
        super().setUp()
        self.installed()
        self.tick("prose")
        self.index("tell", "tidy", "never touch tests")
        write(self.data / "notes/ask.md", "not committed\n")
        self.old = self.tmp / "old-copy"
        shutil.copytree(self.project, self.old, symlinks=True)
        shutil.copytree(self.data, self.old / "personal", symlinks=True, ignore=lambda folder, _: [".git", ".gitignore"] if folder == str(self.data) else [])
        self.now = self.catalog()
        self.add_old_checks()
        shutil.rmtree(self.data)
        for folder in index.SKILL_FOLDERS:
            link = self.home / folder / "skill-index"
            link.unlink()
            link.symlink_to(self.old / "skill")

    def add_old_checks(self):
        """Older versions had each check on the skill's line in the catalog, with its report below."""
        catalog, self.checks = self.catalog(), json.loads((self.data / "checks.json").read_text())
        for files, c in self.checks.items():
            line = self.line(c["skill"].split("/")[2])
            c.update({"outcome": "concerns", "approved": True, "report": ["summary: x", 'concern: a:1 "q → r": bad.']} if "prose" in line else {})
            text, path = line.split(" → ")
            old = (f"{text} (checked {c['date']} by {c['agent']} {c['model']}: {c['outcome']}, files {files}"
                   f"{', approved' if c['approved'] else ''}) → {path}")
            catalog = catalog.replace(line, "\n".join([old, *(f"  - {part}" for part in c["report"])]))
        write(self.old / "personal/catalog.md", catalog)
        (self.old / "personal/checks.json").unlink()

    def tree(self, folder):
        return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts}

    def test_a_fresh_install_copies_your_choices(self):
        before = self.tree(self.old)
        edit = write(self.old / "personal/repos/fine/words/mine.md", "my edit")
        before["personal/repos/fine/words/mine.md"] = edit.read_bytes()
        out = self.install().stdout
        self.assertIn(f"Copied your choices from {self.old}/personal", out)
        self.assertEqual(self.catalog(), self.now)
        self.assertEqual(json.loads((self.data / "checks.json").read_text()), self.checks)
        self.assertTrue(self.is_on("prose") and self.is_on("tidy"))
        self.assertIn("never touch tests", (self.data / "notes/tidy.md").read_text())
        self.assertEqual((self.data / "notes/ask.md").read_text(), "not committed\n")
        self.assertEqual((self.data / "repos/fine/words/mine.md").read_text(), "my edit")
        self.assertEqual((self.home / ".claude/skills/skill-index").resolve(), self.project / "skill")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.tree(self.old), before)
        self.assertNotIn("Copied", self.install().stdout)

    def test_a_failed_move_leaves_nothing_half_made(self):
        before = self.tree(self.old)
        catalog = self.old / "personal/catalog.md"
        good = catalog.read_text()
        write(catalog, good + "- [x] broken\n")
        self.assertIn("not in the right format", self.install(check=False).stderr)
        write(catalog, good)
        repair = self.break_git('*" commit -q "*')
        self.assertIn("no luck", self.install(check=False).stderr)
        repair()
        self.assertEqual([p.name for p in self.home.iterdir() if p.name.startswith(".skill-index")], [])
        self.assertEqual((self.home / ".claude/skills/skill-index").resolve(), self.old / "skill")
        self.assertEqual(self.tree(self.old), before)
        self.install()
        self.assertTrue(self.is_on("prose"))

    def test_an_old_copy_with_the_new_code_stops_and_explains(self):
        before = self.tree(self.old)
        for command in ((), ("upgrade",), ("update",), ("install", "--yes"), ("tell", "tidy", "x")):
            out = run(sys.executable, self.old / "index.py", *command, env=self.env, check=False)
            self.assertEqual(out.returncode, 1)
            self.assertIn("from an older version", out.stderr)
        self.assertEqual(self.tree(self.old), before)
        self.assertFalse(self.data.exists())

    def test_another_folder_in_its_place_is_left_alone(self):
        write(self.data / "mine.txt", "x")
        self.assertIn("already exists", self.install(check=False).stderr)
        self.assertEqual([p.name for p in self.data.iterdir()], ["mine.txt"])


if __name__ == "__main__":
    unittest.main()
