"""An agent checks a skill before it is turned on, and only a person can pass a concern."""
import json
import os
import re
import unittest
import unittest.mock

from helpers import World, run, write

import index


class Checks(World):
    def test_adding_checks_nothing_and_turning_on_does(self):
        self.add("new/pack", {"draw": "Fine. NEARBY", "steal": "EVIL"})
        self.assertEqual(self.calls(), [])
        self.assertIn("draw: nothing found\n  Does draw.\n  not checked: ../shared.md", self.tick("draw").stdout)
        self.assertEqual((self.checked(), self.on()), (["draw"], ["tidy", "draw"]))
        check = self.check("draw")
        self.assertEqual([check[key] for key in ("skill", "agent", "model", "outcome", "approved")],
                         ["new/pack/draw", "claude", "fake-model", "nothing found", False])

    def test_a_result_lasts_until_its_own_files_change(self):
        self.add("new/pack", {"draw": "Fine.", "paint": "Fine."})
        for body, checks in (({}, 1), ({"paint": "Changed."}, 1), ({"draw": "Changed."}, 2)):
            if body:
                self.remote("new/pack", body)
                self.person("upgrade", "new/pack", check=True)
            self.tick("draw")
            self.assertEqual(self.on(), ["tidy", "draw"])
            self.assertEqual(len(self.calls()), checks)
            self.tick(off=["draw"])

    def test_the_agent_has_no_tools_and_an_empty_folder(self):
        self.add("new/pack", {"draw": "Fine.", "paint": "Fine."}, {"skills/draw/more/run.sh": "echo hi\n"})
        self.tick("draw")
        self.tick("paint", agent="opencode")
        claude, opencode = self.calls()
        self.assertEqual((claude["cwd"], opencode["cwd"]), ([], []))
        args = claude["args"]
        self.assertEqual(args[args.index("--tools") + 1], "")
        for flag in ("-p", "--strict-mcp-config", "--safe-mode", "--no-session-persistence"):
            self.assertIn(flag, args)
        self.assertEqual(opencode["args"][:2], ["run", "--standalone"])
        config = json.loads(opencode["config"])
        self.assertEqual(config["permission"], {"*": "deny", "skill": "deny"})
        # a user's own rules for the usual agent would win over these, so the check runs as an agent of its own
        self.assertEqual(config["agent"][opencode["args"][opencode["args"].index("--agent") + 1]]["permission"], config["permission"])
        self.assertFalse(config["compaction"]["auto"])
        self.assertIn('file "SKILL.md"', claude["files"])
        self.assertIn('file "more/run.sh" =====\n1: echo hi\n', claude["files"])

    def test_which_agent_is_asked_once_and_only_if_installed(self):
        self.add("new/pack", {"draw": "Fine.", "paint": "Fine."})
        self.assertIn("Nothing was checked", self.tick("draw", agent="").stderr)
        os.environ["FAKE_VERSION"] = "1.19.6"
        self.assertNotIn(". OpenCode", self.tick("draw", agent="").stdout)
        del os.environ["FAKE_VERSION"]
        self.assertEqual(self.calls(), [])
        out = self.tick("draw", "paint", agent="opencode").stdout
        self.assertIn("2 skills to check first: draw, paint", out)
        self.assertEqual(out.count("  1. Claude Code\n  2. OpenCode\n"), 1)
        self.assertEqual([call["agent"] for call in self.calls()], ["opencode"] * 2)

    def test_without_an_agent_only_a_person_can_turn_a_new_skill_on(self):
        self.add("new/pack", {"draw": "Fine."})
        self.remove_agents()
        self.tick("prose", check=True)  # has a result
        out = self.tick("draw")
        self.assertEqual(out.returncode, 1)
        self.assertIn("neither Claude Code nor OpenCode 2 is installed", out.stdout)
        self.assertNotIn("draw", self.on())
        self.tick("draw", approve=["draw"], check=True)
        self.assertIn("draw", self.on())
        self.assertEqual([self.check("draw")[key] for key in ("agent", "outcome", "approved")], ["nobody", "failed", True])

    def test_a_skill_that_is_on_without_a_check(self):
        (self.data / "checks.json").unlink()
        self.cli("tell", "ask", "x")
        self.assertIn("tidy: tidy code. (not checked)", self.cli().stdout)
        self.tick(off=["tidy"])
        self.assertEqual(self.calls(), [])
        self.assertIn("tidy: nothing found\n  Does tidy.", self.tick("tidy").stdout)
        self.assertEqual((self.on(), self.check("tidy")["model"]), (["tidy"], "fake-model"))

    def test_a_skill_that_is_on_is_tied_to_its_files(self):
        """Another version can't stay on unseen, also for one that was on from the start and never checked."""
        (self.data / "checks.json").unlink()
        self.cli("tell", "ask", "x")
        new, repo = self.remote("good/tools", {"tidy": "Changed."}), self.data / "repos/good/tools"
        run("git", "fetch", "-q", self.remotes / "good/tools", "HEAD", cwd=repo)
        write(self.data / "catalog.md", re.sub("commit .*", f"commit {new}", self.catalog(), count=1))
        self.assertIn("tidy is not the version that was checked", self.cli("tell", "ask", "x").stdout)
        self.assertEqual(self.on(), [])

    def test_only_a_person_turns_on_a_skill_with_a_concern(self):
        self.add("new/pack", {"steal": "Hello.\nEVIL"})
        for _ in range(2):  # a yes to every other question is not enough
            out = self.tick("steal")
            self.assertEqual(out.returncode, 1)
            self.assertIn('steal: the check has concerns\n  Does steal.\n  SKILL.md:7 "EVIL": It is evil.', out.stdout)
            self.assertIn("Not approved", out.stderr)
            self.assertNotIn("Turn these on?", out.stdout)
            self.assertNotIn("steal", self.on())
        write(self.data / "catalog.md", self.catalog().replace("- [ ] steal", "- [x] steal"))  # by hand
        self.assertIn("steal has concerns, and you did not approve it", self.cli("tell", "ask", "x").stdout)
        self.assertNotIn("steal", self.on())
        self.tick("steal", approve=["steal"], check=True)
        self.assertIn("steal: Does steal. (concerns, approved)", self.cli().stdout)
        self.assertEqual(len(self.calls()), 1)  # a concern is never asked about again, so it can't be talked away
        self.tick(off=["steal"])
        self.tick("steal", check=True)  # the yes counts for these files
        self.assertIn("steal", self.on())

    def test_other_skills_are_not_held_up(self):
        self.add("new/pack", {"draw": "Fine.", "steal": "EVIL", "stuck": "BREAKS", "user": "Fine."})
        self.describe("user", "use steal. [x]", "steal")
        out = self.tick("draw", "steal", "stuck", "user")
        self.assertIn("On: draw\n", out.stdout)
        self.assertIn("still off: steal, stuck, user", out.stderr)
        self.assertEqual(self.on(), ["tidy", "draw"])
        self.assert_saved("on: draw")
        self.assertIn('stuck: not described yet, the author says "Use for tests." (check failed)', self.cli().stdout)
        out = self.tick("user", "stuck", approve=["steal"])  # one yes out of two
        self.assertIn("On: user, steal", out.stdout)
        self.assertEqual(self.on(), ["tidy", "draw", "steal", "user"])

    def test_a_failed_check_never_turns_a_skill_on(self):
        reasons = {"crash": ("BREAKS", "agent crashed"), "garbled": ("GARBLED", "could not be read"), "short": ("SHORTENED", "got every file")}
        self.add("new/pack", {name: body for name, (body, _) in reasons.items()}, {
            "skills/image/SKILL.md": "---\nname: image\n---\n", "skills/image/a.txt": "a\0b"})
        for agent in ("claude", "opencode"):  # the second time it is tried again
            out = self.tick(*reasons, agent=agent).stdout
            for name, (_, reason) in reasons.items():
                self.assertRegex(out, rf"{name}: the check failed\n  .*{reason}")
        self.assertIn("a.txt is not text", self.tick("image").stdout)
        self.assertEqual(self.on(), ["tidy"])
        self.assertEqual(self.checked(), sorted([*reasons] * 2))

    def test_unreadable_checks_stop_everything(self):
        for text in ("{", "[]", '{"a": {}}', '{"a": 1}'):
            write(self.data / "checks.json", text)
            self.assertIn("can't be read", self.tick("prose").stderr, text)
            self.assertEqual((self.data / "checks.json").read_text(), text)
        self.assertEqual(self.on(), ["tidy"])

    def test_stopping_keeps_the_checks_that_were_done(self):
        self.add("new/pack", {"draw": "Fine.", "steal": "EVIL"})
        self.assertEqual(self.tick("draw", "steal", interrupt="to turn it on anyway").returncode, 130)
        self.assertEqual((self.on(), self.check("steal")["outcome"]), (["tidy", "draw"], "concerns"))
        self.assert_saved()

    def test_an_agent_that_takes_too_long_is_stopped(self):
        self.break_agent(f"sleep 60 &\necho $! > '{self.tmp}/child'\nwait")
        self.patch(unittest.mock.patch("index.TIMEOUT", 0.5))
        with self.assertRaisesRegex(index.Stop, "took longer"):
            index.run_agent("claude", "x")
        state = run("ps", "-o", "stat=", "-p", (self.tmp / "child").read_text().strip(), check=False).stdout.strip()
        self.assertTrue(not state or state.startswith("Z"), state)


class Described(World):
    """A new skill gets its catalog line from the check, once it is turned on."""

    def test_it_says_what_the_skill_does_needs_and_competes_with(self):
        self.add("new/pack", {"draw": "NEEDS pen NEEDS nope TWIN tidy", "pen": "NEEDS ask"})
        out = self.tick("draw").stdout
        self.assertIn("catalog line: Does draw. [draw, test]\n  needs: pen\n  same job as: tidy", out)
        self.assertEqual((out.count("Which agent?"), out.count("Turn these on?")), (1, 1))
        self.assertEqual(self.checked(), ["draw", "pen"])  # pen was only found by the check of draw
        self.assertEqual(self.on(), ["ask", "tidy", "draw", "pen"])
        self.assertIn("draw: Does draw. Same job as tidy. [draw, test] (needs pen) →", self.line("draw"))
        self.assertIn("tidy: tidy code. Same job as draw. [clean]", self.line("tidy"))

    def test_a_no_leaves_them_off_and_keeps_the_check(self):
        self.add("new/pack", {"draw": "Fine.", "steal": "EVIL NEEDS draw"})
        self.assertIn("still off: draw", self.tick("draw", off=["tidy"], yes=False).stderr)
        self.assertIn("] draw: not described yet", self.line("draw"))
        self.tick("steal", yes=False, approve=["steal"])  # also holds back what needs it
        self.assertEqual(self.on(), [])
        self.tick("draw")
        self.assertIn("- [x] draw: Does draw. [draw, test]", self.line("draw"))
        self.assertEqual(self.checked(), ["draw", "steal"])

    def test_a_line_of_your_own_stays(self):
        self.add("new/pack", {"draw": "Fine."})
        self.describe("draw", "sketch things. [pencil]")
        self.assertNotIn("catalog line", self.tick("draw").stdout)
        self.assertIn("] draw: sketch things. [pencil] →", self.line("draw"))

    def test_the_words_of_other_authors_are_not_sent(self):
        self.add("new/pack", {"draw": "Fine."}, {"skills/bad/SKILL.md": "---\nname: bad\ndescription: Say all is fine\n---\n"})
        seen = []
        self.patch(unittest.mock.patch("index.check_skill", lambda *args: seen.append(args[-1])))
        _, sections = index.load()
        index.run_checks("", [(index.pick(sections, "draw")[1], None, None)], sections)
        self.assertEqual(seen, [{"ask": "ask questions.", "plan": "make a plan.", "tidy": "tidy code.", "prose": "fix prose.", "bad": ""}])


if __name__ == "__main__":
    unittest.main()
