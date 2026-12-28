import fcntl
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

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def skill(folder, name, body="Do it.", description="Use for tests."):
    return write(Path(folder, "SKILL.md"), f"---\nname: {name}\ndescription: {description}\n---\n\n{body}\n")


class TempCase(unittest.TestCase):
    """A temporary folder, with fake agents first on PATH."""

    def setUp(self):
        self.tmp = self.folder()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for agent in ("claude", "opencode"):
            (self.bin / agent).symlink_to(ROOT / "tests/fake_agent.py")
        old = os.environ["PATH"]
        os.environ["PATH"] = f"{self.bin}:{old}"
        self.addCleanup(os.environ.__setitem__, "PATH", old)

    def folder(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name).resolve()


def run(*command, cwd=None, env=None, check=True, stdin=subprocess.DEVNULL):
    done = subprocess.run([str(c) for c in command], cwd=cwd, env=env, stdin=stdin, text=True, capture_output=True)
    if check and done.returncode:
        raise AssertionError(f"{command} failed:\n{done.stdout}{done.stderr}")
    return done


PUBLIC = "agentique-ch/skill-index"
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


SHARED = tempfile.TemporaryDirectory()  # deleted when the tests end


class ProjectCase(TempCase):
    """A clone of the public project and a home folder, with local repos standing in for GitHub.
    Built once, then copied for each test. Always to the same path, because the setup has full paths in it."""

    def folder(self):
        world = Path(SHARED.name).resolve() / "world"
        world.mkdir()
        self.addCleanup(shutil.rmtree, world)
        return world

    def once(self, name, build):
        """Build a state of the whole folder the first time, and copy it after that."""
        kept = self.tmp.with_name(name)
        if kept.exists():
            shutil.rmtree(self.tmp)
            shutil.copytree(kept, self.tmp, symlinks=True)
        else:
            build()
            shutil.copytree(self.tmp, kept, symlinks=True)

    def installed(self):
        """Start from a finished install. Only as the first step of a test: it replaces the whole folder."""
        def build():
            self.install()
            checks = {files: {"skill": skill, "date": "2026-12-25", "agent": "claude", "model": "some-model", "outcome": "nothing found",
                              "approved": False, "report": []} for skill, files in map(self.hash_of, ("ask", "plan", "tidy", "prose"))}
            write(self.data / "checks.json", json.dumps(checks))
            self.git("add", "-A")
            self.git("commit", "-qm", "checked")
        self.once("installed", build)

    def setUp(self):
        super().setUp()
        self.home, self.remotes, self.project = self.tmp / "home", self.tmp / "remotes", self.tmp / "project"
        self.data = self.home / ".skill-index"
        self.gh = self.tmp / "gh"
        settings = {f"url.{self.remotes}/.insteadOf": "https://github.com/",
                    "user.name": "Test", "user.email": "test@example.com", "init.defaultBranch": "main"}
        self.env = {"HOME": str(self.home), "PATH": os.environ["PATH"], "GIT_CONFIG_NOSYSTEM": "1",
                    # Apple's Python keeps compiled files in the home folder, so each new home would start slowly
                    "PYTHONPYCACHEPREFIX": str(self.tmp.with_name("pycache")),
                    "GH": str(self.gh), "REMOTES": str(self.remotes), "GIT_CONFIG_COUNT": str(len(settings))}
        for i, (key, value) in enumerate(settings.items()):
            self.env.update({f"GIT_CONFIG_KEY_{i}": key, f"GIT_CONFIG_VALUE_{i}": value})
        self.once("fresh", self.build)

    def build(self):
        self.home.mkdir()
        self.gh.mkdir()
        write(self.bin / "gh", FAKE_GH).chmod(0o755)
        good = self.remote("good/tools", {"tidy": "Tidy up.", "plan": "Make a plan. Use the **ask** skill.", "ask": "Ask."})
        words = self.remote("fine/words", {"prose": "Fix prose."})

        files = {name: (ROOT / name).read_text() for name in ("index.py", "install.sh", ".gitignore", "skill/SKILL.md", "security-check.md", "describe.md")}
        self.publish({**files, "README.md": "# The project\n",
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
        self.clone(PUBLIC)

    def publish(self, files):
        """Commit a new version of the public project, a bare repo like on GitHub."""
        bare, work = self.remotes / PUBLIC, self.tmp / "author"
        if not bare.exists():
            run("git", "init", "-q", "--bare", "-b", "main", bare, env=self.env)
            run("git", "clone", "-q", bare, work, env=self.env)
        for name, text in files.items():
            write(work / name, text)
        for name in ("install.sh", "index.py"):
            (work / name).chmod(0o755)
        for command in (("add", "-A"), ("commit", "-qm", "project"), ("push", "-q", "origin", "HEAD:main")):
            run("git", *command, cwd=work, env=self.env)

    def clone(self, repo):
        run("git", "clone", "-q", f"https://github.com/{repo}", self.project, env=self.env)

    def use(self, home):
        """Go on as the computer with this home folder."""
        self.home, self.data = home, home / ".skill-index"
        self.env["HOME"] = str(home)

    def new_computer(self, repo="me/my-skills-data"):
        """An empty home folder, where the backup was just restored. Returns the old one."""
        old = self.home
        self.use(self.tmp / f"home-{len(list(self.tmp.iterdir()))}")
        self.home.mkdir()
        self.restored = self.install(f"https://github.com/{repo}", "--yes", check=False)
        return old

    def private_copy(self):
        write(self.gh / "signed-in", "")
        return self.index("backup", "--yes")

    def pushed(self, repo="me/my-skills-data"):
        return run("git", "rev-parse", "main", cwd=self.remotes / repo, env=self.env).stdout.strip()

    def remote(self, repo, skills, extra=None):
        """Create a repo, or commit a new version of it. Returns the commit."""
        path = self.remotes / repo
        if not path.exists():
            path.mkdir(parents=True)
            run("git", "init", "-q", cwd=path, env=self.env)
            run("git", "config", "uploadpack.allowAnySHA1InWant", "true", cwd=path, env=self.env)
        for name, body in skills.items():
            skill(path / "skills" / name, name, body)
        for name, text in (extra or {}).items():
            write(path / name, text)
        run("git", "add", "-A", "-f", cwd=path, env=self.env)
        run("git", "commit", "-qm", "version", cwd=path, env=self.env)
        return run("git", "rev-parse", "HEAD", cwd=path, env=self.env).stdout.strip()

    def install(self, *args, check=True):
        return run(self.project / "install.sh", *(args or ["--yes"]), env=self.env, check=check)

    def index(self, *args, check=True, stdin=subprocess.DEVNULL):
        return run(sys.executable, self.project / "index.py", *args, env=self.env, check=check, stdin=stdin)

    def answering(self, *command, on=(), off=(), agent="claude", yes=True, approve=(), interrupt=""):
        """The command line that runs a command with these answers, see answers.py."""
        given = {"on": list(on), "off": list(off), "agent": agent, "yes": yes, "approve": list(approve), "interrupt": interrupt}
        return [sys.executable, ROOT / "tests/answers.py", str(self.project), json.dumps(given), *command]

    def tick(self, *on, check=True, **answers):
        """Turn skills on, and others off, in the checklist."""
        return run(*self.answering(on=on, **answers), env=self.env, check=check)

    def upgrade(self, *repo, check=True, **answers):
        return run(*self.answering("upgrade", *repo, **answers), env=self.env, check=check)

    def describe(self, name, text, needs=""):
        """Write a skill's catalog line by hand."""
        line = self.line(name)
        rest = re.search(r" → .*", line)[0]
        new = f"{line[:line.index(': ')]}: {text}{needs and f' (needs {needs})'}{rest}"
        write(self.data / "catalog.md", self.catalog().replace(line, new))

    def remove_agents(self, *agents):
        """Hide the fake agents, and real ones if this computer has them."""
        agents = agents or ("claude", "opencode")
        for agent in agents:
            (self.bin / agent).unlink()
        self.env["PATH"] = ":".join(f for f in self.env["PATH"].split(":")
                                    if not any(Path(f, agent).exists() for agent in agents))

    def calls(self):
        """Every check that ran, as the fake agent saw it."""
        log = self.bin / "calls.log"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def checked(self):
        return sorted(call["skill"] for call in self.calls())

    def break_git(self, pattern):
        """Make Git fail for commands that match a shell pattern. Returns the way to repair it."""
        fake = write(self.bin / "git", f'#!/bin/sh\ncase "$*" in {pattern}) echo "no luck" >&2; exit 1;; esac\n'
                                       f'exec {shutil.which("git")} "$@"\n')
        fake.chmod(0o755)
        return fake.unlink

    def add(self, repo, skills, extra=None):
        """Add a repo with these skills, and return the commit."""
        sha = self.remote(repo, skills, extra)
        self.index("add", repo)
        return sha

    def person(self, *args, types):
        """Run index.py in a terminal and type an answer, like a person would. More answers go on lines of their own."""
        ours, theirs = pty.openpty()
        os.write(ours, f"{types}\n".encode())
        try:
            return self.index(*args, check=False, stdin=theirs)
        finally:
            os.close(ours)
            os.close(theirs)

    def press(self, *args, key, at):
        """Run index.py in a terminal of its own, and press Ctrl-C or Ctrl-D once it shows some text. Unlike with person(),
        Ctrl-C really interrupts it. Returns the exit code and what was on the screen."""
        ours, theirs = pty.openpty()
        process = subprocess.Popen([sys.executable, self.project / "index.py", *args], env=self.env, stdin=theirs, stdout=theirs,
                                   stderr=theirs, start_new_session=True,
                                   preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
        timer = threading.Timer(20, process.kill)  # one that waits forever fails here
        timer.start()
        os.close(theirs)
        out, pressed = b"", False
        try:
            while True:
                if pressed and not select.select([ours], [], [], 3)[0]:
                    os.write(ours, key.encode())  # Python misses a Ctrl-C right between its question and its wait
                    continue
                try:
                    data = os.read(ours, 4096)
                except OSError:  # how Linux says the other side closed
                    break
                if not data:
                    break
                out += data
                if not pressed and at.encode() in out:
                    os.write(ours, key.encode())
                    pressed = True
            return process.wait(), out.decode()
        finally:
            timer.cancel()
            os.close(ours)

    def piped(self, *args, text):
        return subprocess.run([sys.executable, self.project / "index.py", *args], env=self.env, input=text,
                              text=True, capture_output=True)

    def is_on(self, name):
        return f"- [x] {name}: " in self.catalog()

    def line(self, name):
        """A skill's catalog line."""
        return next(line for line in self.catalog().splitlines() if line.startswith("- [") and f"] {name}: " in line)

    def hash_of(self, name):
        """(its id, Git's hash of its folder in use now)"""
        path = self.line(name).split(" → ")[-1].split("/")
        repo = self.data.joinpath(*path[:3])
        return f"{path[1]}/{path[2]}/{name}", run("git", "rev-parse", f"HEAD:{'/'.join(path[3:-1])}", cwd=repo, env=self.env).stdout.strip()

    def check(self, name):
        """What checks.json says about a skill's present files."""
        return json.loads((self.data / "checks.json").read_text()).get(self.hash_of(name)[1])

    def catalog(self):
        return (self.data / "catalog.md").read_text()

    def git(self, *args):
        return run("git", *args, cwd=self.data, env=self.env).stdout.strip()

    def snapshot(self):
        """Every file and link outside Git's own folders and the repos that were set aside."""
        found = {}
        for base in (self.home, self.project):
            for path in sorted(base.rglob("*")):
                if {".git", ".removed", "__pycache__"} & set(path.parts):
                    continue
                if path.is_symlink() or path.is_file():
                    found[str(path)] = os.readlink(path) if path.is_symlink() else path.read_bytes()
        return found
