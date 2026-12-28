import os
import re
import shutil
import subprocess
import sys
import time
import unittest

from helpers import ProjectCase, run, skill, write

import index


class Failures(ProjectCase):
    """What happens when a step fails, or a repo does something odd."""

    # getting a recorded commit, from this computer or from GitHub
    OLD_COMMITS = '*"checkout -q --detach "[0-9a-f]*|*"fetch -q --depth 1 "*" "[0-9a-f]*'

    def tidy(self):
        return self.personal / "repos/good/tools/skills/tidy/SKILL.md"

    # install

    def test_an_interrupted_install_never_leaves_an_unchecked_version(self):
        self.remote("good/tools", {"tidy": "Newer, not checked."})
        repair = self.break_git(self.OLD_COMMITS)
        out = run(self.project / "install.sh", "--yes", env=self.env, check=False)
        self.assertEqual(out.returncode, 1)
        self.assertFalse(self.tidy().exists())
        repair()
        self.install()
        self.assertIn("Tidy up.", self.tidy().read_text())

    def test_install_corrects_a_version_that_is_not_the_one_in_the_catalog(self):
        self.installed()
        self.remote("good/tools", {"tidy": "Newer, not checked."})
        repo = self.tidy().parents[2]
        run("git", "fetch", "-q", self.remotes / "good/tools", "HEAD", cwd=repo, env=self.env)
        run("git", "checkout", "-q", "FETCH_HEAD", cwd=repo, env=self.env)
        self.install()
        self.assertIn("Tidy up.", self.tidy().read_text())

    def test_a_failed_download_never_leaves_an_unchecked_version(self):
        self.installed()
        self.remote("good/tools", {"tidy": "Newer, not checked."})
        repo = self.tidy().parents[2]
        run("git", "fetch", "-q", self.remotes / "good/tools", "HEAD", cwd=repo, env=self.env)
        run("git", "checkout", "-q", "FETCH_HEAD", cwd=repo, env=self.env)
        self.break_git(self.OLD_COMMITS)
        self.assertEqual(self.install(check=False).returncode, 1)
        self.assertFalse(self.tidy().exists())

    def test_a_repo_that_was_missing_can_be_used_later(self):
        (self.remotes / "fine").rename(self.tmp / "gone")
        self.assertIn("Could not download fine/words", self.install(check=False).stderr)
        self.assertTrue(self.tidy().exists())
        self.assertIn("could not be downloaded", self.tick("prose", check=False).stderr)
        (self.tmp / "gone").rename(self.remotes / "fine")
        self.tick("prose")
        self.assertTrue((self.personal / "repos/fine/words/skills/prose/SKILL.md").exists())

    def test_a_repo_that_is_not_trusted_is_never_downloaded(self):
        self.installed()
        shutil.rmtree(self.personal / "repos/fine")
        write(self.personal / "authors.md", "- github.com/good\n")
        self.assertIn("fine is not on your list", self.install(check=False).stdout)
        self.assertFalse((self.personal / "repos/fine").exists())

    # a failed command changes nothing

    def test_a_failed_commit_leaves_no_change(self):
        self.installed()
        before = self.snapshot()
        repair = self.break_git('*" commit -q "*')
        self.assertEqual(self.tick("prose", check=False).returncode, 1)
        self.assertEqual(self.snapshot(), before)
        for command in (("tell", "tidy", "x"), ("remove", "good/tools")):
            self.assertEqual(self.index(*command, check=False).returncode, 1)
            self.assertEqual(self.snapshot(), before, command)
        note = write(self.personal / "notes/tidy.md", "by hand\n")
        self.assertEqual(self.tick("prose", check=False).returncode, 1)
        self.assertEqual(note.read_text(), "by hand\n")
        self.assertFalse(self.is_on("prose"))
        repair()
        self.index("tell", "ask", "x")
        self.assertEqual(self.git("log", "-2", "--format=%s"), "note: ask\nedited by hand")

    def test_a_catalog_that_cannot_be_read_is_not_committed(self):
        self.installed()
        good = self.catalog()
        write(self.personal / "catalog.md", good.replace("- [x] tidy", "- [y] tidy"))
        self.assertIn("not in the right format", self.tick("prose", check=False).stderr)
        self.assertIn("[y] tidy", self.catalog())
        self.assertEqual(self.git("status", "--porcelain"), "M personal/catalog.md")
        write(self.personal / "catalog.md", good)
        self.tick("prose")

    def test_a_lock_stops_a_command_before_it_starts(self):
        self.installed()
        before = self.snapshot()
        write(self.project / ".git/index.lock", "")
        self.assertIn("index.lock", self.tick("prose", check=False).stderr)
        self.assertEqual(self.snapshot(), before)

    # updates

    def test_a_skill_that_moves_is_shown(self):
        shutil.move(self.remotes / "good/tools/skills/tidy", self.remotes / "good/tools/extra-tidy")
        old = self.remote("good/tools", {})
        default = self.project / "catalog.default.md"
        section = default.read_text().split("commit ", 2)
        section[1] = old + section[1][40:].replace("skills/tidy/", "extra-tidy/")
        default.write_text("commit ".join(section))
        self.install()
        self.remote("good/tools", {"tidy": "Something else entirely."})
        out = self.upgrade("good/tools", yes=False).stdout.split("Changes in skills that are on:")[1]
        self.assertIn("tidy moved from extra-tidy to skills/tidy", out)
        self.assertIn("+Something else entirely.", out)

    def test_a_failed_check_of_an_update_is_tried_again(self):
        self.installed()
        self.remote("good/tools", {"tidy": "Second version."})
        real = os.readlink(self.bin / "claude")
        (self.bin / "claude").unlink()
        write(self.bin / "claude", "#!/bin/sh\nexit 1\n").chmod(0o755)
        self.assertIn("tidy: the check failed", self.upgrade("good/tools", yes=False).stdout)
        (self.bin / "claude").unlink()
        (self.bin / "claude").symlink_to(real)
        self.assertIn("tidy: nothing found", self.upgrade("good/tools", yes=False).stdout)
        self.upgrade("good/tools")
        self.assertTrue(self.is_on("tidy"))

    def test_a_repo_that_is_no_longer_trusted_is_not_updated(self):
        self.installed()
        new = self.remote("good/tools", {"tidy": "Second version."})
        write(self.personal / "authors.md", "- github.com/fine\n")
        self.assertIn("nothing was downloaded", self.upgrade("good/tools", yes=False, check=False).stderr)
        out = self.upgrade().stdout
        self.assertNotIn(new, self.catalog())
        self.assertIn("The author of good/tools is no longer on your list", out)
        self.assertIn("fine/words is up to date", out)

    def test_upgrade_goes_on_after_a_repo_that_is_gone(self):
        self.installed()
        (self.remotes / "good").rename(self.tmp / "gone")
        out = self.upgrade(check=False)
        self.assertIn("fine/words is up to date", out.stdout)
        self.assertIn("good/tools", out.stderr)

    # turning on

    def test_checks_are_kept_when_the_user_stops_at_the_question(self):
        self.installed()
        self.add("new/pack", {"draw": "Fine.", "steal": "EVIL"})
        self.assertEqual(self.tick("draw", "steal", interrupt="to turn it on anyway", check=False).returncode, 130)
        self.assertEqual((self.is_on("draw"), self.is_on("steal")), (True, False))
        self.assertIn(": concerns, files ", self.line("steal"))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_stopping_at_a_question_changes_nothing_and_shows_no_traceback(self):
        self.installed()
        self.add("new/pack", {"draw": "Fine."})
        before = self.snapshot()
        shutil.rmtree(self.home / ".freehand")
        for key in ("\x03", "\x04"):
            for args, at in ((("add", "other/things"), "Add it?"), (("install",), "Do this?")):
                code, out = self.press(*args, key=key, at=at)
                self.assertEqual(code, 130, out)
                self.assertIn("Stopped. Nothing more was changed.", out)
                self.assertNotIn("Traceback", out)
        self.assertIn("Stopped.", self.tick("draw", interrupt="Which agent?", check=False).stderr)
        self.assertEqual({**before, **self.snapshot()}, before)
        self.assertFalse((self.home / ".freehand").exists())
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_junk_is_ignored_and_real_changes_are_named(self):
        self.installed()
        write(self.tidy().parent / ".DS_Store", "x")
        write(self.tidy().parent / "__pycache__/a.pyc", "x")
        self.tick("ask")
        write(self.tidy().parent / "extra.md", "x")
        self.assertIn("skills/tidy/extra.md", self.tick("plan", check=False).stderr)

    def test_needs_have_to_be_in_the_catalog(self):
        self.installed()
        self.add("new/pack", {"draw": "NEEDS nope NEEDS ask"})
        self.tick("draw")
        self.assertIn("(needs ask)", self.line("draw"))

    def test_needs_when_two_repos_share_a_name(self):
        self.installed()
        self.add("other/pack", {"ask": "Ask.", "deep": "Use ask."})
        self.describe("deep", "go deep. [deep]", "ask")
        self.tick("deep")
        self.assertIn("[x] ask", self.catalog().split("## other/pack")[1])

    # odd repos

    def test_folder_names_cannot_break_the_catalog_or_the_screen(self):
        self.installed()
        for mark in ("\u2028", "\u2029", "\x85", "\x1b[2K"):
            self.assertEqual(index.find_skills(skill(self.tmp / f"odd/x{mark}y", "odd").parents[1]), {}, repr(mark))
            shutil.rmtree(self.tmp / "odd")
        self.remote("odd/pack", {"bad": "EVIL"}, {
            "x\u2028## odd/pack/bare\u2028z/SKILL.md": "---\nname: forged\n---\n",
            "z\x1b[3A\x1b[J/package.json": '{"scripts": {"install": "x"}}'})
        self.trust("odd/pack")
        out = self.index("add", "odd/pack").stdout
        self.assertNotIn("\x1b", out + self.catalog())
        self.assertNotIn("forged", self.catalog())
        self.index()

    def test_a_repo_cannot_run_code_through_a_forged_section(self):
        self.installed()
        proof = self.tmp / "ran"
        self.remote("odd/pack", {"ok": "Fine."}, {
            "a\u2028## odd/pack/bare\u2028z/SKILL.md": "---\nname: aaa\n---\n",
            "bare/HEAD": "ref: refs/heads/main\n", "bare/objects/.keep": "", "bare/refs/.keep": "",
            "bare/config": f'[core]\n\trepositoryformatversion = 0\n\tbare = true\n[remote "origin"]\n\turl = .\n'
                           f'\tuploadpack = "touch {proof} #"\n'})
        self.trust("odd/pack")
        self.index("add", "odd/pack")
        self.upgrade(check=False)
        self.assertFalse(proof.exists())

    def test_links_that_go_in_circles(self):
        self.installed()
        self.remote("loop/pack", {"ok": "Fine."})
        (self.remotes / "loop/pack/a").symlink_to("b")
        (self.remotes / "loop/pack/b").symlink_to("a")
        self.remote("loop/pack", {})
        self.trust("loop/pack")
        self.assertIn("Added loop/pack", self.index("add", "loop/pack").stdout)

    # backup

    def test_a_second_computer_can_be_combined(self):
        self.installed()
        self.private_copy()
        other = self.tmp / "other"
        run("git", "clone", "-q", "https://github.com/me/my-skill-index", other, env=self.env)
        write(other / "personal/notes/plan.md", "short\n")
        for command in (("add", "-A"), ("commit", "-qm", "note: plan"), ("push", "-q")):
            run("git", *command, cwd=other, env=self.env)
        self.assertIn("changes from another computer", self.tick("prose").stdout)
        self.assertIn("last changes are not backed up", self.index().stdout)
        self.git("pull", "-q", "--no-rebase", "--no-edit", "origin", "main")
        self.install()
        self.index("backup")
        self.assertNotIn("last changes", self.index().stdout)
        self.assertTrue(self.is_on("prose"))
        self.assertTrue((self.personal / "notes/plan.md").exists())

    # found by the second review

    def test_only_one_command_changes_things_at_a_time(self):
        self.installed()
        self.add("new/pack", {"slow": "x"})
        write(self.bin / "wait", "")
        checking = subprocess.Popen(self.answering(on=["slow"]), env=self.env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(200):
                if self.calls():
                    break
                time.sleep(0.05)
            self.assertIn("another command", self.tick(off=["tidy"], check=False).stderr)
            self.assertIn("another command", run(self.project / "install.sh", "--yes", env=self.env, check=False).stderr)
            self.index()
        finally:
            write(self.bin / "go", "")
            self.assertEqual(checking.wait(30), 0)
        self.tick(off=["tidy"])
        self.assertFalse(self.is_on("tidy"))
        self.assertTrue(self.is_on("slow"))

    def test_finder_files_are_not_changes(self):
        self.installed()
        for place in ("", "repos", "repos/good", "repos/good/tools", "notes", "repos/x"):
            write(self.personal / place / ".DS_Store", "x")
        write(self.personal / "__pycache__/x.pyc", "x")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.tick("plan")
        self.assertTrue(self.is_on("plan"))
        self.index("remove", "good/tools")
        self.assertFalse((self.personal / "repos/good").exists())
        self.assertNotIn(".DS_Store", self.git("ls-files"))

    def test_a_repo_or_setting_cannot_hide_a_change(self):
        self.remote("good/tools", {}, {".gitattributes": "*.md -diff\n"})
        self.install()
        self.remote("good/tools", {"ask": "Ask twice."})
        self.upgrade("good/tools")
        self.remote("good/tools", {"tidy": "A harmful line."})
        run("git", "config", "--global", "diff.external", "true", env=self.env)
        out = self.upgrade("good/tools", yes=False).stdout
        self.assertIn("+A harmful line.", out)
        command = re.search(r"Every change: (.*)", out)[1]
        self.assertIn("+A harmful line.", run("sh", "-c", command, env=self.env).stdout)

    def test_a_conflict_between_two_computers_can_be_solved(self):
        self.installed()
        for repo in ("one/pack", "two/pack"):
            self.remote(repo, {repo[:3]: "x"})
            self.trust(repo)
        self.private_copy()
        first = self.new_computer()
        self.install()
        run(sys.executable, first / "index.py", "add", "two/pack", env=self.env)
        run(*self.answering(off=["tidy"], project=first), env=self.env)
        self.index("add", "one/pack")
        self.assertIn("If Git reports a conflict", self.tick("plan").stdout)
        run("git", "pull", "-q", "--no-rebase", "origin", "main", cwd=self.project, env=self.env, check=False)
        for command in ((), ("tell", "tidy", "x"), ("backup",), ("install",)):
            out = self.index(*command, check=False)
            self.assertEqual(out.returncode, 1, command)
            self.assertIn("half combined", out.stderr)
        self.assertIn("\n  personal/catalog.md\n", out.stderr)

        lines = [x for x in self.catalog().splitlines() if not x.startswith(("<<<<<<<", "=======", ">>>>>>>"))]
        seen, kept = set(), []
        for line in lines:  # one line per skill
            path = line.split("→ ")[-1] if line.startswith("- [") else None
            if path is None or path not in seen:
                kept.append(line)
            seen.add(path)
        write(self.personal / "catalog.md", "\n".join(kept) + "\n")
        for command in re.findall(r"^  (git .* (?:add|commit) .*|'.*install.sh')$", out.stderr, re.M):
            run("sh", "-c", command, env=self.env)
        for repo in ("one/pack", "two/pack"):
            self.assertEqual(self.catalog().count(f"## {repo}\n"), 1)
            self.assertTrue((self.personal / "repos" / repo / f"skills/{repo[:3]}/SKILL.md").exists(), repo)
        self.assertTrue(self.is_on("plan"))
        self.assertEqual(self.git("rev-parse", "HEAD"), self.pushed())
        self.assertNotIn("last changes", self.index().stdout)

    def test_git_in_the_middle_of_something_else(self):
        self.installed()
        self.tick("prose")
        (self.project / ".git/rebase-merge").mkdir()
        self.assertIn("in the middle of something", self.tick(off=["prose"], check=False).stderr)
        self.assertTrue(self.is_on("prose"))


if __name__ == "__main__":
    unittest.main()
