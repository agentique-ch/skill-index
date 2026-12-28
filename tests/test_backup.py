import shutil
import unittest

from helpers import ProjectCase, run, write

COPY = "me/my-skills-data"
ADDRESS = f"https://github.com/{COPY}"


class Backup(ProjectCase):
    """The private copy on GitHub: made once, then every change is pushed there and nowhere else."""

    def setUp(self):
        super().setUp()
        self.installed()

    def remotes_now(self):
        return self.git("remote", "-v")

    def empty_repo(self, repo, private="true"):
        run("git", "init", "-q", "--bare", "-b", "main", self.remotes / repo, env=self.env)
        write(self.gh / "repos" / repo, private)

    # making it

    def test_one_yes_makes_a_private_copy(self):
        write(self.gh / "signed-in", "")
        self.assertIn("not backed up", self.index().stdout)
        before = self.remotes_now()
        self.assertIn("backup --yes", self.index("backup").stdout)
        self.assertEqual(self.remotes_now(), before)
        self.assertNotIn("repo create", (self.gh / "log").read_text())

        self.index("backup", "--yes")
        self.assertIn("repo create my-skills-data --private", (self.gh / "log").read_text())
        self.assertEqual(self.git("config", "remote.origin.url"), ADDRESS)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        self.assertRegex(self.index().stdout, r"Backup: .*me/my-skills-data\n")

    def test_in_a_terminal_it_asks(self):
        write(self.gh / "signed-in", "")
        before = self.remotes_now()
        self.assertIn("Nothing was created", self.person("backup", types="n").stdout)
        self.assertEqual(self.remotes_now(), before)
        self.person("backup", types="y")
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_the_first_backup_works_without_a_branch(self):
        self.git("checkout", "-q", "--detach")  # such as after checking out a tag
        self.tick("prose")
        self.private_copy()
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        self.tick("ask")
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_every_change_is_pushed(self):
        self.private_copy()
        for change in (lambda: self.tick("prose"), lambda: self.index("tell", "tidy", "never touch tests"),
                       lambda: self.tick(off=["prose"])):
            before = self.pushed()
            change()
            self.assertNotEqual(self.pushed(), before)
            self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        write(self.data / "notes/tidy.md", "- by hand\n")
        self.index("tell", "ask", "x")
        self.assertEqual(self.git("log", "-2", "--format=%s", "origin/main"), "note: ask\nedited by hand")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_nothing_is_pushed_before_backup(self):
        self.tick("prose")
        self.assertFalse((self.remotes / "me").exists())

    def test_without_gh_it_prints_the_steps(self):
        before = self.remotes_now()
        self.assertIn("https://github.com/new", self.index("backup", "--yes").stdout)
        self.assertEqual(self.remotes_now(), before)

    def test_an_empty_repo_made_by_hand(self):
        self.empty_repo(COPY)
        before = self.remotes_now()
        self.assertIn("can't tell", self.index("backup", ADDRESS, check=False).stderr)  # gh is signed out
        self.assertEqual(self.remotes_now(), before)
        write(self.gh / "signed-in", "")
        self.index("backup", ADDRESS)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_the_remotes_come_back_when_it_fails(self):
        write(self.gh / "signed-in", "")
        before = self.remotes_now()

        write(self.gh / "create-fails", "")
        self.assertIn("already exists", self.index("backup", "--yes", check=False).stderr)
        self.assertEqual(self.remotes_now(), before)
        (self.gh / "create-fails").unlink()

        repair = self.break_git('*" push "*')  # the repo is made, but the push fails
        self.assertIn("no luck", self.index("backup", "--yes", check=False).stderr)
        repair()
        self.assertEqual(self.remotes_now(), before)
        self.assertIn("not backed up", self.index().stdout)

        self.assertEqual(self.index("backup", self.tmp / "nowhere", "--yes", check=False).returncode, 1)
        self.assertEqual(self.remotes_now(), before)
        self.index("backup", ADDRESS)
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_a_repo_that_is_not_empty_is_refused(self):
        self.private_copy()
        self.tick("prose")
        kept = self.pushed()
        self.use(self.tmp / "other")
        self.home.mkdir()
        self.install()
        before = self.remotes_now()
        self.assertIn("is not empty", self.index("backup", ADDRESS, check=False).stderr)
        self.assertEqual((self.remotes_now(), self.pushed()), (before, kept))

    # never anywhere public

    def test_a_public_repo_made_by_hand_is_refused(self):
        self.empty_repo("me/open", "false")
        write(self.gh / "signed-in", "")
        before = self.remotes_now()
        self.assertIn("is public", self.index("backup", "https://github.com/me/open", "--yes", check=False).stderr)
        self.assertEqual(self.remotes_now(), before)

    def test_a_second_address_to_push_to_is_checked_too(self):
        self.empty_repo(COPY)
        self.empty_repo("me/open", "false")
        write(self.gh / "signed-in", "")
        self.git("remote", "add", "origin", ADDRESS)
        for other in (ADDRESS, "https://github.com/me/open"):
            self.git("remote", "set-url", "--add", "--push", "origin", other)
        self.assertIn("is public", self.index("backup", "--yes", check=False).stderr)
        self.assertEqual(run("git", "for-each-ref", cwd=self.remotes / COPY, env=self.env).stdout, "")
        self.git("remote", "set-url", "--delete", "--push", "origin", "open")
        self.index("backup")
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_a_changed_origin_stops_the_pushes(self):
        self.private_copy()
        self.empty_repo("me/other", "false")
        self.git("remote", "set-url", "origin", "https://github.com/me/other")
        self.index("tell", "tidy", "x")
        self.assertIn("Backup: not backed up", self.index().stdout)
        self.assertEqual(run("git", "for-each-ref", cwd=self.remotes / "me/other", env=self.env).stdout, "")

    def test_passwords_in_the_address_are_not_shown(self):
        address = "https://user:secret@example.invalid/x.git"
        out = self.index("backup", address, "--yes", check=False)
        self.assertNotIn("secret", out.stdout + out.stderr)
        self.git("remote", "add", "origin", address)
        for command in ((), ("backup",), ("install",)):
            out = self.index(*command, check=False)
            self.assertIn("example.invalid" if command else "not backed up", out.stdout + out.stderr)
            self.assertNotIn("secret", out.stdout + out.stderr)

    # later

    def test_a_failed_push_keeps_the_change(self):
        self.private_copy()
        (self.remotes / "me").rename(self.tmp / "gone")
        self.assertIn("not backed up", self.tick("prose").stdout)
        self.assertTrue(self.is_on("prose"))
        self.assertIn("last changes are not backed up", self.index().stdout)
        (self.tmp / "gone").rename(self.remotes / "me")
        self.index("backup")
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))
        self.assertNotIn("last changes", self.index().stdout)

    def test_a_new_computer_gets_everything_back(self):
        self.tick("plan")
        self.private_copy()
        self.tick(off=["tidy"])
        self.index("tell", "plan", "at most five tasks")
        self.remote("good/tools", {"tidy": "A newer version."})

        old = self.new_computer()
        self.assertIn("Every change is pushed there from now on", self.restored.stdout)
        files = [p.relative_to(old) for p in (old / ".skill-index").rglob("*") if p.is_file() and ".git" not in p.parts]
        self.assertGreater(len(files), 5)
        for file in files:
            self.assertEqual((self.home / file).read_bytes(), (old / file).read_bytes(), file)
        self.assertTrue((self.home / ".claude/skills/skill-index").exists())
        self.tick("tidy")
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def two_computers(self, body):
        """The same private copy on two computers. Returns their home folders, with new/pack added."""
        self.install()
        self.remote("new/pack", {"draw": "Fine.", "steal": body})
        self.index("add", "new/pack")
        self.private_copy()
        first = self.new_computer()
        self.install()
        return first, self.home

    def accept(self, body):
        self.remote("new/pack", {"steal": body})
        return self.upgrade("new/pack")

    def pull(self):
        return run("git", "pull", "-q", "--no-rebase", "--no-edit", "origin", "main",
                   cwd=self.data, env=self.env, check=False)

    def test_an_approval_never_moves_to_another_version(self):
        first, second = self.two_computers("EVIL")
        self.use(first)
        self.tick("steal", approve=["steal"])
        self.assertTrue(self.is_on("steal"))
        self.use(second)
        self.accept("EVIL and worse")
        self.assertEqual(self.pull().returncode, 0)
        self.assertTrue(self.is_on("steal"))  # what Git makes of it
        self.assertIn("steal is not the version that was checked, so it is off now", self.install().stdout)
        self.assertFalse(self.is_on("steal"))
        self.assertIn("Not approved", self.tick("steal", check=False).stderr)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_a_concern_survives_a_solved_conflict(self):
        first, second = self.two_computers("EVIL")
        self.use(first)
        self.tick("steal", check=False)
        self.use(second)
        self.describe("steal", "steal things. [x]")
        self.index("tell", "tidy", "x")
        self.assertNotEqual(self.pull().returncode, 0)
        self.assertIn("half combined", self.index("tell", "ask", "x", check=False).stderr)
        lines = [line for line in self.catalog().splitlines() if not line.startswith(("<<<", "===", ">>>", "- [ ] steal: steal things"))]
        write(self.data / "catalog.md", "\n".join(lines).replace("- [ ] steal", "- [x] steal") + "\n")
        self.git("add", "catalog.md")
        self.git("commit", "-q", "--no-edit")
        self.assertTrue(self.is_on("steal"))
        self.assertIn("steal has concerns, and you did not approve it", self.index("tell", "ask", "x").stdout)
        self.assertFalse(self.is_on("steal"))

    def test_what_is_not_a_backup_is_not_restored(self):
        self.private_copy()
        self.assertIn("already exists", self.install(ADDRESS, check=False).stderr)
        self.new_computer("agentique-ch/skill-index")
        self.assertIn("is not a backup", self.restored.stderr)
        self.new_computer("me/nowhere")
        self.assertEqual(self.restored.returncode, 1)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_a_backup_of_an_older_version_is_restored(self):
        """It is a copy of the whole project, with your choices in personal/."""
        self.tick("prose")
        self.index("tell", "tidy", "never touch tests")
        old = self.tmp / "old"
        run("git", "clone", "-q", self.project, old, env=self.env)
        shutil.copytree(self.data, old / "personal", ignore=shutil.ignore_patterns(".git", ".gitignore", "repos"))
        for command in (("add", "-Af"), ("commit", "-qm", "old"), ("clone", "-q", "--bare", ".", self.remotes / "me/old")):
            run("git", *command, cwd=old, env=self.env)
        write(self.gh / "repos/me/old", "true")
        write(self.gh / "signed-in", "")
        before = self.pushed("me/old")
        self.new_computer("me/old")
        self.assertIn("Copied your choices from https://github.com/me/old", self.restored.stdout)
        self.assertTrue(self.is_on("prose"))
        self.assertIn("never touch tests", (self.data / "notes/tidy.md").read_text())
        self.assertIn("Backup: not backed up", self.index().stdout)  # its history has the project in it, so start afresh
        self.assertEqual(self.pushed("me/old"), before)

    def test_a_command_that_waits_for_a_person_is_still_backed_up(self):
        self.two_computers("EVIL")
        self.assertEqual(self.tick("draw", "steal", check=False).returncode, 1)
        self.assertTrue(self.is_on("draw"))
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_an_approval_of_the_same_version_is_kept(self):
        first, second = self.two_computers("EVIL")
        self.use(first)
        self.tick("steal", approve=["steal"])
        self.use(second)
        self.index("tell", "tidy", "x")
        self.assertEqual(self.pull().returncode, 0)
        self.assertNotIn("did not approve", self.install().stdout)
        self.assertTrue(self.is_on("steal"))

    def test_a_new_computer_without_gh_asks_to_check_first(self):
        self.private_copy()
        (self.gh / "signed-in").unlink()
        self.new_computer()
        before = self.pushed()
        self.assertIn("If it is private, run", self.restored.stdout)
        self.tick("prose")
        self.assertIn("If you checked that it is private", self.index("backup", check=False).stderr)
        self.assertEqual(self.pushed(), before)
        self.index("backup", "--yes")
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))

    def test_a_recorded_repo_that_is_gone(self):
        self.private_copy()
        (self.remotes / "fine").rename(self.tmp / "gone")
        self.new_computer()
        out = self.restored
        self.assertIn("Could not download fine/words", out.stderr)
        self.assertTrue((self.home / ".claude/skills/skill-index").exists())
        self.assertIn("could not be downloaded", self.tick("prose", check=False).stderr)
        self.tick("ask")
        self.assertTrue(self.is_on("ask"))
        self.index("remove", "fine/words")
        self.install()
        self.assertEqual(self.pushed(), self.git("rev-parse", "HEAD"))


if __name__ == "__main__":
    unittest.main()
