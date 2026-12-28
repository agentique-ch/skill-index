"""A small world for the tests: a home folder, the project, and local repos that stand in for GitHub."""
import contextlib
import fcntl
import io
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import termios
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
SHARED = tempfile.TemporaryDirectory()  # deleted when the tests end
WORLD = Path(SHARED.name).resolve() / "world"
os.environ["HOME"] = str(WORLD / "home")  # before index.py works out where ~/.skill-index is: the real one is never used
import index  # noqa: E402

PUBLIC = "agentique-ch/skill-index"
GIT = subprocess.run(["git", "--exec-path"], capture_output=True, text=True).stdout.strip()  # past the slow start of Apple's wrapper
PROJECT = ("index.py", "install.sh", ".gitignore", "skill/SKILL.md", "prompts/security-check.md", "prompts/describe.md")
FAKE_GH = """#!/bin/sh
# Stands in for GitHub. GH holds: signed-in, and whether repos/<owner>/<repo> is private.
echo "$@" >> "$GH/log"
[ -e "$GH/signed-in" ] || exit 1
case "$1 $2" in
  "repo create")
    [ "$4 $5" = "--private --source" ] || exit 2
    [ ! -e "$GH/create-fails" ] || { echo "Name already exists on this account" >&2; exit 1; }
    git init -q --bare -b main "$REMOTES/me/$3" && mkdir -p "$GH/repos/me" && echo true > "$GH/repos/me/$3"
    git -C "$6" remote add "$8" "https://github.com/me/$3";;
  "api --hostname") cat "$GH/$4";;
esac
"""


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def skill(folder, name, body="Do it.", description="Use for tests."):
    return write(Path(folder, "SKILL.md"), f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n")


def run(*command, cwd=None, check=True, stdin=subprocess.DEVNULL):
    done = subprocess.run([str(c) for c in command], cwd=cwd, stdin=stdin, text=True, capture_output=True)
    if check and done.returncode:
        raise AssertionError(f"{command} failed:\n{done.stdout}{done.stderr}")
    return done


class World(unittest.TestCase):
    """good/tools has tidy, which is on, ask, and plan, which needs ask. fine/words has prose. Fake agents are first on
    PATH. The world is built once, then copied to the same path for each test, because the setup has full paths in it."""

    def setUp(self):
        self.tmp, self.home, self.data = WORLD, WORLD / "home", WORLD / "home/.skill-index"
        self.assertEqual(index.DATA, self.data)
        self.bin, self.gh, self.remotes, self.project = (self.tmp / name for name in ("bin", "gh", "remotes", "project"))
        settings = {f"url.{self.remotes}/.insteadOf": "https://github.com/", "user.name": "Test",
                    "user.email": "test@example.com", "init.defaultBranch": "main", "init.templateDir": ""}
        env = {"PATH": f"{self.bin}:{GIT}:{os.environ['PATH']}", "GIT_CONFIG_NOSYSTEM": "1", "GH": str(self.gh), "TERM": "xterm", "NO_COLOR": "1",
               "PYTHONPYCACHEPREFIX": str(self.tmp.with_name("pycache")),  # or Apple's Python starts slowly in each new home
               "REMOTES": str(self.remotes), "GIT_CONFIG_COUNT": str(len(settings))}
        for i, (key, value) in enumerate(settings.items()):
            env.update({f"GIT_CONFIG_KEY_{i}": key, f"GIT_CONFIG_VALUE_{i}": value})
        self.patch(mock.patch.dict(os.environ, env))
        for name in ("VISUAL", "EDITOR"):
            os.environ.pop(name, None)
        self.patch(mock.patch.multiple(index, ROOT=self.project, only_one=lambda: None))
        self.addCleanup(index.stopping.clear)
        index.written.clear()
        built = self.tmp.with_name("built")
        self.addCleanup(shutil.rmtree, self.tmp)
        if built.exists():
            run("cp", "-R", built, self.tmp)
        else:
            self.build()
            run("cp", "-R", self.tmp, built)

    def patch(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def build(self):
        for folder in (self.home, self.bin, self.gh):
            folder.mkdir(parents=True)
        for agent in ("claude", "opencode"):
            (self.bin / agent).symlink_to(ROOT / "tests/fake_agent.py")
        write(self.bin / "gh", FAKE_GH).chmod(0o755)
        good = self.remote("good/tools", {"tidy": "Tidy up.", "plan": "Make a plan. Use the **ask** skill.", "ask": "Ask."})
        words = self.remote("fine/words", {"prose": "Fix prose."})
        self.publish({**{name: (ROOT / name).read_text() for name in PROJECT}, "README.md": "# The project\n",
                      "catalog.default.md": f"""# Skills

## good/tools
commit {good}

- [ ] ask: ask questions. [question] → repos/good/tools/skills/ask/SKILL.md
- [ ] plan: make a plan. [plan] (needs ask) → repos/good/tools/skills/plan/SKILL.md
- [x] tidy: tidy code. [clean] → repos/good/tools/skills/tidy/SKILL.md

## fine/words
commit {words}

- [ ] prose: fix prose. [writing] → repos/fine/words/skills/prose/SKILL.md
"""})
        run("git", "clone", "-q", f"https://github.com/{PUBLIC}", self.project)
        self.cli("install", "--yes", check=True)
        checks = {files: index.Check(name, "2026-12-25", "claude", "some-model", index.CLEAN)
                  for name, files in map(self.hash_of, ("ask", "plan", "tidy", "prose"))}
        write(self.data / "checks.json", index.write_checks(checks))
        self.git("commit", "-qam", "checked")

    # repos that stand in for GitHub

    def publish(self, files):
        """Commit a new version of the public project."""
        bare, work = self.remotes / PUBLIC, self.tmp / "author"
        if not bare.exists():
            run("git", "init", "-q", "--bare", bare)
            run("git", "clone", "-q", bare, work)
        for name, text in files.items():
            write(work / name, text)
        for name in ("install.sh", "index.py"):
            (work / name).chmod(0o755)
        for command in (("add", "-A"), ("commit", "-qm", "project"), ("push", "-q", "origin", "HEAD:main")):
            run("git", *command, cwd=work)

    def remote(self, repo, skills, extra=None):
        """Create a repo, or commit a new version of it. Returns the commit."""
        path = self.remotes / repo
        if not path.exists():
            path.mkdir(parents=True)
            run("git", "init", "-q", cwd=path)
            run("git", "config", "uploadpack.allowAnySHA1InWant", "true", cwd=path)
        for name, body in skills.items():
            skill(path / "skills" / name, name, body)
        for name, text in (extra or {}).items():
            write(path / name, text)
        run("git", "add", "-A", "-f", cwd=path)
        run("git", "commit", "-qm", "version", cwd=path)
        return run("git", "rev-parse", "HEAD", cwd=path).stdout.strip()

    def add(self, repo, skills, extra=None):
        sha = self.remote(repo, skills, extra)
        self.cli("add", repo, check=True)
        return sha

    # running commands

    def cli(self, *args, person=False, on=(), off=(), agent="claude", yes=True, approve=(), interrupt="", check=False):
        """Run a command in this process. With `person` it is in a terminal, and these are the answers."""
        def tick(sections, one=False):
            ticked = {id(s) for section in sections for s in section.skills if s.on}
            ticked |= {id(index.pick(sections, name)[1]) for name in on}
            return ticked - {id(index.pick(sections, name, prefer_on=True)[1]) for name in off}

        def answer(question):
            print(question)
            if interrupt and interrupt in question:
                raise KeyboardInterrupt
            if question.startswith("Which agent?"):
                return str(index.installed().index(agent) + 1) if agent else ""
            if "[y/N]" in question:
                return "y" if yes else ""
            name = re.match(r"Type (\S+) to turn it on anyway", question)[1]
            return name if name in approve else ""

        out, err = io.StringIO(), io.StringIO()
        out.isatty = lambda: person
        with mock.patch("sys.stdin", SimpleNamespace(isatty=lambda: person)), mock.patch("builtins.input", answer), \
                mock.patch.object(index, "open_checklist", tick), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = index.main([str(arg) for arg in args])
            except SystemExit as stop:
                code = stop.code
        done = SimpleNamespace(returncode=code, stdout=out.getvalue(), stderr=err.getvalue(), text=out.getvalue() + err.getvalue())
        if check:
            self.assertEqual(code, 0, done.text)
        return done

    def person(self, *args, **answers):
        return self.cli(*args, person=True, **answers)

    def tick(self, *on, **answers):
        return self.person("pick", on=on, **answers)

    def terminal(self, *command, keys=(), kill=20):
        """Run the real command in a terminal of its own. `keys` holds (text on the screen, what to type then).
        Returns the exit code and what was on the screen."""
        ours, theirs = pty.openpty()
        process = subprocess.Popen([sys.executable, self.project / "index.py", *command], stdin=theirs, stdout=theirs, stderr=theirs,
                                   start_new_session=True, preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
        timer = threading.Timer(kill, process.kill)  # one that waits forever fails here
        timer.start()
        os.close(theirs)
        out, keys, last = b"", list(keys), ""
        try:
            while True:
                if last in ("\x03", "\x04") and not select.select([ours], [], [], 1)[0]:
                    os.write(ours, last.encode())  # Python misses a Ctrl-C right between its question and its wait
                    continue
                try:
                    data = os.read(ours, 4096)
                except OSError:  # how Linux says the other side closed
                    break
                if not data:
                    break
                out += data
                while keys and keys[0][0].encode() in out:
                    last = keys.pop(0)[1]
                    os.write(ours, last.encode())
            return process.wait(), out.decode()
        finally:
            timer.cancel()
            os.close(ours)

    def break_git(self, pattern):
        """Make Git fail for commands that match a shell pattern. Returns the way to repair it."""
        fake = write(self.bin / "git", f'#!/bin/sh\ncase "$*" in {pattern}) echo "no luck" >&2; exit 1;; esac\n'
                                       f'exec {shutil.which("git")} "$@"\n')
        fake.chmod(0o755)
        return fake.unlink

    def break_agent(self, script="exit 1"):
        (self.bin / "claude").unlink()
        write(self.bin / "claude", f"#!/bin/sh\n{script}\n").chmod(0o755)

    def remove_agents(self, *agents):
        """Hide the fake agents, and real ones if this computer has them."""
        agents = agents or ("claude", "opencode")
        for agent in agents:
            (self.bin / agent).unlink()
        os.environ["PATH"] = ":".join(f for f in os.environ["PATH"].split(":")
                                      if not any(Path(f, agent).exists() for agent in agents))

    # backup

    def private_copy(self):
        write(self.gh / "signed-in", "")
        return self.cli("backup", "--yes", check=True)

    def pushed(self, repo="me/skill-index-data"):
        return run("git", "rev-parse", "main", cwd=self.remotes / repo).stdout.strip()

    def new_computer(self, repo="me/skill-index-data"):
        """An empty home folder, where a backup is restored. Returns what that said. The old one is kept for swap()."""
        self.home.rename(self.tmp / "other")
        self.home.mkdir()
        return self.cli("install", f"https://github.com/{repo}", "--yes")

    def swap(self):
        """Go on at the other computer. Its home folder comes to the same path."""
        self.home.rename(self.tmp / "now")
        (self.tmp / "other").rename(self.home)
        (self.tmp / "now").rename(self.tmp / "other")

    # looking

    def calls(self):
        """Every check that ran, as the fake agent saw it."""
        log = self.bin / "calls.log"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def checked(self):
        return sorted(call["skill"] for call in self.calls())

    def git(self, *args):
        return run("git", *args, cwd=self.data).stdout.strip()

    def assert_saved(self, message=None):
        self.assertEqual(self.git("status", "--porcelain"), "")
        if message:
            self.assertEqual(self.git("log", "-1", "--format=%s"), message)

    def catalog(self):
        return (self.data / "catalog.md").read_text()

    def line(self, name):
        return next(line for line in self.catalog().splitlines() if line.startswith("- [") and f"] {name}: " in line)

    def on(self):
        """The names of the skills that are on."""
        return re.findall(r"(?m)^- \[x\] (\S+):", self.catalog())

    def hash_of(self, name):
        """(its id, Git's hash of its folder in use now)"""
        path = self.line(name).split(" → ")[-1].split("/")
        repo = self.data.joinpath(*path[:3])
        return f"{path[1]}/{path[2]}/{name}", run("git", "rev-parse", f"HEAD:{'/'.join(path[3:-1])}", cwd=repo).stdout.strip()

    def check(self, name):
        """What checks.json says about a skill's present files."""
        return json.loads((self.data / "checks.json").read_text()).get(self.hash_of(name)[1])

    def describe(self, name, text, needs=""):
        """Write a skill's catalog line by hand."""
        line = self.line(name)
        new = f"{line[:line.index(': ')]}: {text}{needs and f' (needs {needs})'} → {line.split(' → ')[-1]}"
        write(self.data / "catalog.md", self.catalog().replace(line, new))

    def file(self, repo, name):
        return self.data / "repos" / repo / "skills" / name / "SKILL.md"

    def snapshot(self, *without):
        """Every file and link in the home folder and the project, outside Git's own folders."""
        found = {}
        for base in (self.home, self.project):
            for path in base.rglob("*"):
                if not {".git", "__pycache__", *without} & set(path.parts) and (path.is_symlink() or path.is_file()):
                    found[str(path)] = os.readlink(path) if path.is_symlink() else path.read_bytes()
        return found
