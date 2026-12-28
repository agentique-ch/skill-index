"""~/.skill-index: moving from an older version, a failed command, edits by hand, and the backup."""
import json
import re
import shutil
import unittest
import unittest.mock

from helpers import PUBLIC, World, run, skill, write

import index

COPY = "me/my-skills-data"
ADDRESS = f"https://github.com/{COPY}"


class OldCopy(World):
    """Moving from a version that kept your choices in personal/, inside the project folder, and checks in the catalog."""

    def setUp(self):
        super().setUp()
        self.tick("prose")
        self.cli("tell", "tidy", "never touch tests")
        write(self.data / "notes/ask.md", "not committed\n")
        edit = write(self.data / "repos/fine/words/mine.md", "my edit")
        self.now, self.checks = self.catalog(), json.loads((self.data / "checks.json").read_text())
        self.old = self.tmp / "old-copy"
        run("git", "clone", "-q", self.project, self.old)
        shutil.copytree(self.data, self.old / "personal", symlinks=True)
        for name in (".git", ".gitignore", "checks.json"):
            (shutil.rmtree if name == ".git" else type(edit).unlink)(self.old / "personal" / name)
        catalog = self.now
        for files, c in self.checks.items():
            line = self.line(c["skill"].split("/")[2])
            if "prose" in line:
                c.update({"outcome": "concerns", "approved": True, "report": ["summary: x", 'concern: a:1 "q → r": bad.']})
            text, path = line.split(" → ")
            new = (f"{text} (checked {c['date']} by {c['agent']} {c['model']}: {c['outcome']}, files {files}"
                   f"{', approved' if c['approved'] else ''}) → {path}")
            catalog = catalog.replace(line, "\n".join([new, *(f"  - {part}" for part in c["report"])]))
        write(self.old / "personal/catalog.md", catalog)
        shutil.rmtree(self.data)
        for folder in index.SKILL_FOLDERS:
            link = self.home / folder / "skill-index"
            link.unlink()
            link.symlink_to(self.old / "skill")
        self.before = self.tree()

    def tree(self):
        return {str(p): p.read_bytes() for p in self.old.rglob("*") if p.is_file() and "__pycache__" not in p.parts}

    def test_a_fresh_install_copies_your_choices(self):
        self.assertIn(f"Copied your choices from {self.old}/personal", self.cli("install", "--yes", check=True).stdout)
        self.assertEqual(self.catalog(), self.now)
        self.assertEqual(json.loads((self.data / "checks.json").read_text()), self.checks)
        self.assertEqual(self.on(), ["tidy", "prose"])
        self.assertIn("never touch tests", (self.data / "notes/tidy.md").read_text())
        self.assertEqual((self.data / "notes/ask.md").read_text(), "not committed\n")
        self.assertEqual((self.data / "repos/fine/words/mine.md").read_text(), "my edit")
        self.assertEqual((self.home / ".claude/skills/skill-index").resolve(), self.project / "skill")
        self.assert_saved()
        self.assertEqual(self.tree(), self.before)
        self.assertNotIn("Copied", self.cli("install", "--yes", check=True).stdout)

    def test_a_failed_move_leaves_nothing_half_made(self):
        catalog = self.old / "personal/catalog.md"
        good = catalog.read_text()
        for bad in (good + "- [x] broken\n", good.replace("nothing found", "fine")):
            write(catalog, bad)
            self.assertIn("not in the right format", self.cli("install", "--yes").stderr)
        write(catalog, good)
        repair = self.break_git('*" commit -q "*')
        self.assertIn("no luck", self.cli("install", "--yes").stderr)
        repair()
        self.assertEqual([p.name for p in self.home.iterdir() if p.name.startswith(".skill-index")], [])
        self.assertEqual((self.home / ".claude/skills/skill-index").resolve(), self.old / "skill")
        self.assertEqual(self.tree(), self.before)

    def test_an_old_copy_with_the_new_code_stops_and_explains(self):
        index.ROOT = self.old
        for command in ((), ("upgrade",), ("update",), ("install", "--yes"), ("tell", "tidy", "x")):
            out = self.person(*command)
            self.assertEqual(out.returncode, 1)
            self.assertIn("from an older version", out.stderr)
        self.assertEqual(self.tree(), self.before)
        self.assertFalse(self.data.exists())

    def test_another_folder_in_its_place_is_left_alone(self):
        write(self.data / "mine.txt", "x")
        self.assertIn("already exists", self.cli("install", "--yes").stderr)
        self.assertEqual([p.name for p in self.data.iterdir()], ["mine.txt"])

    def test_the_backup_of_an_older_version_is_restored(self):
        """It is a copy of the whole project, with your choices in personal/."""
        shutil.rmtree(self.old / "personal/repos")
        for command in (("add", "-Af"), ("commit", "-qm", "old"), ("clone", "-q", "--bare", ".", self.remotes / "me/old")):
            run("git", *command, cwd=self.old)
        write(self.gh / "repos/me/old", "true")
        write(self.gh / "signed-in", "")
        before = self.pushed("me/old")
        self.assertIn("Copied your choices from https://github.com/me/old", self.new_computer("me/old").stdout)
        self.assertEqual((self.on(), self.catalog()), (["tidy", "prose"], self.now))
        self.assertIn("Backup: not backed up", self.cli().stdout)  # its history has the project in it, so start afresh
        self.assertEqual(self.pushed("me/old"), before)


class Failures(World):
    def test_a_failed_commit_leaves_no_change(self):
        before = self.snapshot()
        repair = self.break_git('*" commit -q "*')
        for command in (("tell", "tidy", "x"), ("remove", "good/tools"), ("pick",)):
            self.assertEqual(self.person(*command, on=["prose"]).returncode, 1)
            self.assertEqual(self.snapshot(), before, command)
        note = write(self.data / "notes/tidy.md", "by hand\n")
        self.assertEqual(self.tick("prose").returncode, 1)
        self.assertEqual((note.read_text(), self.on()), ("by hand\n", ["tidy"]))
        repair()
        self.cli("tell", "ask", "x")
        self.assertEqual(self.git("log", "-2", "--format=%s"), "note: ask\nedited by hand")

    def test_what_the_user_edits_during_a_failed_command_is_kept(self):
        self.add("new/pack", {"draw": "Fine."})
        before = self.catalog()
        self.break_agent(f'mkdir -p "{self.data}/notes"; echo "- late edit" >> "{self.data}/notes/tidy.md"; exit 1')
        self.break_git('*" -m check: "*')
        self.assertEqual(self.tick("draw").returncode, 1)
        self.assertIn("late edit", (self.data / "notes/tidy.md").read_text())
        self.assertEqual(self.catalog(), before)

    def test_a_catalog_that_cannot_be_read_is_not_committed(self):
        write(self.data / "catalog.md", self.catalog().replace("- [x] tidy", "- [y] tidy"))
        self.assertIn("not in the right format", self.tick("prose").stderr)
        self.assertIn("[y] tidy", self.catalog())
        self.assertEqual(self.git("status", "--porcelain"), "M catalog.md")

    def test_git_in_the_middle_of_something(self):
        before = self.snapshot()
        for name in ("index.lock", "rebase-merge", "MERGE_HEAD"):
            write(self.data / ".git" / name, "")
            self.assertIn(f".git/{name}", self.tick("prose").stderr)
            (self.data / ".git" / name).unlink()
        self.assertEqual(self.snapshot(), before)

    def test_only_its_own_git_repo_counts(self):
        other = self.tmp / "other"
        run("git", "init", "-q", other)
        run("git", "config", "--global", "commit.gpgsign", "true")
        run("git", "config", "--global", "gpg.program", "false")  # a signing program that always fails
        env = {"GIT_DIR": str(other / ".git"), "GIT_WORK_TREE": str(other), "GIT_INDEX_FILE": str(other / "index")}
        with unittest.mock.patch.dict(index.os.environ, env):
            self.tick("prose", check=True)
        self.assert_saved("on: prose")
        self.assertEqual(run("git", "for-each-ref", cwd=other).stdout, "")

    def test_no_command_touches_the_project(self):
        def now():
            return [run("git", *command, cwd=self.project).stdout for command in (
                ("rev-parse", "HEAD"), ("remote", "-v"), ("status", "--porcelain", "--ignored"), ("diff",), ("diff", "--cached"))]
        write(self.project / "README.md", "# Mine\n")
        before = now()
        self.remote("good/tools", {"tidy": "Second version."})
        self.tick("plan")
        self.person("upgrade", "good/tools")
        for command in (("tell", "tidy", "x"), ("remove", "good/tools"), ("install", "--yes")):
            self.cli(*command, check=True)
        self.private_copy()
        self.assertEqual(now(), before)


class Repos(World):
    """The skill repos on disk are at the version in the catalog, and what the user changed there is never lost."""
    OLD_COMMITS = '*"checkout -q --detach "[0-9a-f]*|*"fetch -q --depth 1 "*" "[0-9a-f]*'

    def newer(self, body):
        """Put a version there that nobody was shown."""
        self.remote("good/tools", {"tidy": body})
        repo = self.data / "repos/good/tools"
        run("git", "fetch", "-q", self.remotes / "good/tools", "HEAD", cwd=repo)
        run("git", "checkout", "-q", "FETCH_HEAD", cwd=repo)
        run("git", "update-ref", "refs/skill-index/newer", "HEAD", cwd=repo)  # as if index.py fetched it

    def test_install_corrects_or_removes_another_version(self):
        self.newer("Not checked.")
        repair = self.break_git(self.OLD_COMMITS)
        self.assertEqual(self.cli("install", "--yes").returncode, 1)
        self.assertFalse(self.file("good/tools", "tidy").exists())
        repair()
        self.cli("install", "--yes", check=True)
        self.newer("Not checked either.")
        self.cli("install", "--yes", check=True)
        self.assertIn("Tidy up.", self.file("good/tools", "tidy").read_text())

    def test_a_repo_that_is_gone(self):
        shutil.rmtree(self.data / "repos/fine")
        (self.remotes / "fine").rename(self.tmp / "gone")
        self.assertIn("Could not get the right version of fine/words", self.cli("install", "--yes").stderr)
        self.assertIn("could not be downloaded", self.tick("prose").stderr)
        self.tick("ask", check=True)
        (self.tmp / "gone").rename(self.remotes / "fine")
        self.tick("prose", check=True)
        self.assertTrue(self.file("fine/words", "prose").exists())

    def test_edits_in_a_clone_are_never_lost(self):
        path = self.data / "repos/good/tools"
        self.remote("good/tools", {}, {".gitignore": "*.log\n"})
        self.person("upgrade", "good/tools", check=True)
        self.remote("good/tools", {"tidy": "Third version."})
        before = self.catalog()
        for name, stopped in (("skills/tidy/mine.md", ("remove", "upgrade", "pick")), ("ignored.log", ("remove",))):
            edit = write(path / name, "my edit")
            for command in stopped:
                out = self.person(command, *(["good/tools"] if command != "pick" else []), on=["ask"])
                self.assertRegex(out.stderr, rf"(?s)(changes of yours|were changed).*{name}")
                self.assertEqual((edit.read_text(), self.catalog()), ("my edit", before))
            edit.unlink()
        for junk in (".DS_Store", "__pycache__/a.pyc"):
            write(path / junk, "x")
        self.tick("ask", check=True)
        self.cli("remove", "good/tools", check=True)
        self.assertFalse(path.parent.exists())

    def test_commits_and_folders_of_the_user_are_never_lost(self):
        path = self.data / "repos/good/tools"
        skill(path / "skills/tidy", "tidy", "My own version.")
        run("git", "commit", "-qam", "mine", cwd=path)
        edit = write(self.data / "repos/fine/words/mine.md", "my edit")
        text = self.catalog()
        write(self.data / "catalog.md", text[:text.index("## fine/words")])  # taken out by hand
        out = self.cli("install", "--yes").stdout
        self.assertRegex(out, r"changes of yours.*\n  commit [0-9a-f]+ mine")
        self.assertRegex(out, r"fine/words has changes of yours")
        self.assertIn("  commit ", self.cli("remove", "good/tools").stderr)
        self.assertIn("My own version.", self.file("good/tools", "tidy").read_text())
        self.assertEqual(edit.read_text(), "my edit")
        shutil.rmtree(path / ".git")
        head = self.git("rev-parse", "HEAD")
        self.assertIn("not a clone that Git can read", self.cli("install", "--yes").stdout)
        self.assertTrue(self.file("good/tools", "tidy").exists())
        self.assertEqual(self.git("rev-parse", "HEAD"), head)  # Git never took the repo around it instead


class Backup(World):
    """Made once, then every change is pushed there and nowhere else."""

    def refs(self, repo):
        return run("git", "for-each-ref", cwd=self.remotes / repo).stdout

    def empty_repo(self, repo, private="true"):
        run("git", "init", "-q", "--bare", self.remotes / repo)
        write(self.gh / "repos" / repo, private)

    def test_it_is_made_after_a_yes(self):
        self.assertIn("https://github.com/new", self.cli("backup", "--yes").stdout)  # gh is signed out
        write(self.gh / "signed-in", "")
        self.assertIn("backup --yes", self.cli("backup").stdout)
        self.assertIn("Nothing was created", self.person("backup", yes=False).stdout)
        self.cli("tell", "ask", "x")
        self.assertEqual(self.git("remote"), "")
        self.assertNotIn("repo create", (self.gh / "log").read_text())
        self.person("backup", check=True)
        self.assertIn("repo create my-skills-data --private", (self.gh / "log").read_text())
        self.assertEqual(self.git("config", "remote.origin.url"), ADDRESS)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        self.assertRegex(self.cli().stdout, r"Backup: .*me/my-skills-data\n")
        files = run("git", "ls-tree", "-r", "--name-only", "main", cwd=self.remotes / COPY).stdout.split()
        self.assertEqual(files, [".gitignore", "catalog.md", "checks.json", "notes/ask.md"])

    def test_every_change_is_pushed(self):
        self.private_copy()
        self.add("new/pack", {"draw": "Fine.", "steal": "EVIL"})
        write(self.data / "notes/tidy.md", "- by hand\n")
        for change in (lambda: self.cli("tell", "ask", "x"), lambda: self.tick("draw", "steal")):  # the second one ends with an error
            before = self.pushed()
            change()
            self.assertNotEqual(self.pushed(), before)
            self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        (self.remotes / "me").rename(self.tmp / "gone")
        self.assertIn("not backed up", self.tick("prose").stdout)
        self.assertIn("prose", self.on())
        self.assertIn("last changes are not backed up", self.cli().stdout)
        (self.tmp / "gone").rename(self.remotes / "me")
        self.cli("backup", check=True)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        self.assertNotIn("last changes", self.cli().stdout)

    def test_a_backup_that_fails_leaves_no_remote(self):
        write(self.gh / "signed-in", "")
        write(self.gh / "create-fails", "")
        self.assertIn("already exists", self.cli("backup", "--yes").stderr)
        (self.gh / "create-fails").unlink()
        repair = self.break_git('*" push "*')  # the repo is made, but the push fails
        self.assertIn("no luck", self.cli("backup", "--yes").stderr)
        repair()
        self.empty_repo("me/open", "false")
        self.assertIn("is public", self.cli("backup", "https://github.com/me/open", "--yes").stderr)
        self.assertEqual(self.refs("me/open"), "")
        self.assertIn("is not empty", self.cli("backup", f"https://github.com/{PUBLIC}", "--yes").stderr)  # gh can't tell
        self.assertEqual(self.git("remote"), "")
        (self.gh / "signed-in").unlink()
        self.assertIn("can't tell", self.cli("backup", ADDRESS).stderr)
        write(self.gh / "signed-in", "")
        self.cli("backup", ADDRESS, check=True)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_only_the_private_address_that_was_checked_is_pushed_to(self):
        self.private_copy()
        self.empty_repo("me/open", "false")
        start = self.pushed()
        self.git("remote", "set-url", "--add", "--push", "origin", ADDRESS)
        self.git("remote", "set-url", "--add", "--push", "origin", "https://github.com/me/open")  # a second address
        self.cli("tell", "tidy", "x")
        self.assertIn("is public", self.cli("backup", "--yes").stderr)
        self.git("config", "--unset-all", "remote.origin.pushurl")
        self.git("remote", "set-url", "origin", "https://github.com/me/open")
        self.cli("tell", "tidy", "x")
        self.assertIn("Backup: not backed up", self.cli().stdout)
        self.assertEqual((self.refs("me/open"), self.pushed()), ("", start))

    def test_passwords_in_the_address_are_not_shown(self):
        address = "https://user:secret@example.invalid/x.git"
        outs = [self.cli("backup", address, "--yes")]
        self.git("remote", "add", "origin", address)
        outs += [self.cli(*command) for command in (("backup",), ("install",), ("pick",))]
        self.assertIn("example.invalid", outs[1].text)
        self.assertNotIn("secret", "".join(out.text for out in outs))

    def test_a_new_computer_gets_everything_back(self):
        self.tick("plan", off=["tidy"])
        self.cli("tell", "plan", "at most five tasks")
        self.private_copy()
        self.remote("good/tools", {"tidy": "A newer version."})
        before = {path.replace(str(self.home), ""): data for path, data in self.snapshot().items()}
        self.assertIn("already exists", self.cli("install", ADDRESS, "--yes").stderr)
        self.assertIn("Every change is pushed there from now on", self.new_computer().stdout)
        self.assertEqual({path.replace(str(self.home), ""): data for path, data in self.snapshot().items()}, before)
        self.tick("tidy", check=True)
        self.assertEqual(self.calls(), [])  # the check came along
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_a_new_computer_without_gh_asks_to_check_first(self):
        self.private_copy()
        (self.gh / "signed-in").unlink()
        self.assertIn("If it is private, run", self.new_computer().stdout)
        before = self.pushed()
        self.tick("prose")
        self.assertIn("If you checked that it is private", self.cli("backup").stderr)
        self.assertEqual(self.pushed(), before)
        self.cli("backup", "--yes", check=True)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_what_is_not_a_backup_is_not_restored(self):
        self.assertIn("is not a backup", self.new_computer(PUBLIC).stderr)
        self.assertEqual(self.cli("install", "https://github.com/me/nowhere", "--yes").returncode, 1)
        self.assertEqual(list(self.home.iterdir()), [])


class TwoComputers(World):
    def setUp(self):
        super().setUp()
        self.add("new/pack", {"steal": "EVIL"})
        self.private_copy()
        self.new_computer()
        self.swap()

    def pull(self):
        """Run what the message says."""
        out = self.cli("tell", "ask", "pull").stdout
        command = re.search(r"^  (git .* pull .*)$", out, re.M)[1]
        return run("sh", "-c", command.replace("pull", "pull --no-edit"), check=False).returncode

    def test_they_can_be_combined(self):
        self.tick("steal", "prose", approve=["steal"])
        self.swap()
        self.cli("tell", "plan", "from two")
        self.assertEqual(self.pull(), 0)
        self.assertIn("last changes are not backed up", self.cli().stdout)
        self.assertNotIn("did not approve", self.cli("install", "--yes").stdout)  # the yes was for the same files
        self.assertEqual(self.on(), ["tidy", "prose", "steal"])
        self.assertTrue((self.data / "notes/plan.md").exists())
        self.cli("backup", check=True)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_an_approval_never_moves_to_another_version(self):
        self.tick("steal", approve=["steal"])
        self.swap()
        self.remote("new/pack", {"steal": "EVIL and worse"})
        self.person("upgrade", "new/pack")
        self.assertEqual(self.pull(), 0)
        self.assertIn("steal", self.on())  # what Git makes of it
        self.assertIn("steal is not the version that was checked, so it is off now", self.cli("install", "--yes").stdout)
        self.assertNotIn("steal", self.on())
        self.assertIn("Not approved", self.tick("steal").stderr)

    def test_a_concern_reaches_the_other_computer(self):
        self.tick("steal")
        self.swap()
        self.assertEqual(self.pull(), 0)
        write(self.data / "catalog.md", self.catalog().replace("- [ ] steal", "- [x] steal"))
        self.assertIn("steal has concerns, and you did not approve it", self.cli("tell", "ask", "x").stdout)
        self.assertNotIn("steal", self.on())

    def test_a_conflict_changes_nothing_until_it_is_solved(self):
        self.add("one/pack", {"one": "x"})
        self.swap()
        self.add("two/pack", {"two": "x"})
        self.assertNotEqual(self.pull(), 0)
        before = self.catalog()
        for command in (("pick",), ("tell", "tidy", "x"), ("backup",), ("install",)):
            self.assertIn(f"git -C '{self.data}' status", self.cli(*command).stderr, command)
        self.assertEqual(self.catalog(), before)
        self.git("checkout", "--theirs", "catalog.md", "notes")
        self.git("commit", "-qam", "both")
        self.cli("install", "--yes", check=True)
        self.assertTrue(self.file("one/pack", "one").exists())
        self.assertFalse((self.data / "repos/two").exists())


if __name__ == "__main__":
    unittest.main()
