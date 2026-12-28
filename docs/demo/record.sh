#!/bin/sh
# Records docs/demo/demo.tape against a fresh install, then puts your own setup back. Needs vhs and a signed-in claude.
# Close other agent sessions first: your skills are gone while it runs.
set -eu
out=$(cd "$(dirname "${1:-demo.mp4}")" && pwd)/$(basename "${1:-demo.mp4}")
tape=$(cd "$(dirname "$0")" && pwd)/demo.tape
data=$HOME/.skill-index
saved=$HOME/.skill-index.saved
links=".claude/skills/skill-index .agents/skills/skill-index .freehand/skills/skill-index .local/bin/skill-index"
[ ! -e "$saved" ] || { echo "$saved exists: an earlier run did not finish. Move it back to $data first." >&2; exit 1; }
DEMO=$(mktemp -d "$HOME/skill-index-demo.XXXXXX")
export DEMO
mkdir "$DEMO/app"
printf '%s\n' 'def find_duplicates(items):' '    found = []' '    for i, a in enumerate(items):' \
  '        for b in items[i + 1:]:' '            if a == b and a not in found:' '                found.append(a)' \
  '    return found' > "$DEMO/app/app.py"
# the video ends on `git diff`, so the file starts committed
git -C "$DEMO/app" init -q
git -C "$DEMO/app" add app.py
git -C "$DEMO/app" -c user.name=demo -c user.email=demo@example.invalid commit -qm before

# the installer and the demo can change these, so they are copied now and put back
files=".claude/CLAUDE.md .claude/settings.json .pi/agent/AGENTS.md .freehand/AGENTS.md .config/opencode/AGENTS.md"

restore() {
  for file in $files; do
    key=$(echo "$file" | tr / _)
    if [ -f "$DEMO/$key" ]; then cp -p "$DEMO/$key" "$HOME/$file"; fi
  done
  if [ -d "$saved" ]; then rm -rf "$data"; mv "$saved" "$data"; fi
  for link in $links; do
    # the links share one name, so each is saved under its whole path
    key=$(echo "$link" | tr / _)
    if [ -f "$DEMO/$key" ]; then ln -sfn "$(cat "$DEMO/$key")" "$HOME/$link"; fi
  done
  rm -rf "$DEMO"
}
trap restore EXIT INT TERM
for file in $files; do
  if [ -f "$HOME/$file" ]; then cp -p "$HOME/$file" "$DEMO/$(echo "$file" | tr / _)"; fi
done
for link in $links; do
  if [ -L "$HOME/$link" ]; then readlink "$HOME/$link" > "$DEMO/$(echo "$link" | tr / _)"; rm "$HOME/$link"; fi
done
mv "$data" "$saved"
# a session started from inside Claude Code must not look like a child of it
for name in $(env | sed -n 's/^\(CLAUDE[A-Z_]*\)=.*/\1/p'); do unset "$name"; done
vhs "$tape" -o "$out"
