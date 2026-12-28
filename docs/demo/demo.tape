# Run with docs/demo/record.sh, never alone: it sets $DEMO and moves your real setup out of the way.
Set Shell zsh
Set FontSize 16
Set Width 1200
Set Height 760
Set Padding 20
Set TypingSpeed 40ms
Set WaitTimeout 300s

Hide
Type `cd "$DEMO" && clear`
Enter
Show

# install: the questions and their long paths are answered off screen
Type "git clone https://github.com/agentique-ch/skill-index.git && ./skill-index/install.sh"
Sleep 1s
Enter
Sleep 2s
Hide
Wait+Screen /Link the skill[\s\S]*y\/N/
Type "y"
Enter
Wait+Screen /AGENTS\.md[\s\S]*y\/N/
Type "y"
Enter
Wait+Screen /space on\/off/
Type "q"
Sleep 1s
Type "clear"
Enter
Show

# tick a skill, on a clean screen
Type "skill-index pick"
Sleep 500ms
Enter
Wait+Screen /space on\/off/
Sleep 2s
Type "/"
Type@120ms "api-and"
Sleep 1s
Enter
Sleep 500ms
Space
Sleep 1500ms
Enter

# security check: the waiting is cut
Wait+Screen /Which agent/
Sleep 1500ms
Type "1"
Enter
Sleep 1s
Hide
Wait+Screen /Turn these on/
Show
Sleep 3s
Type "y"
Enter
Wait+Screen /On: /
Sleep 2s

# ask in plain words, so the agent has to find the skill itself
Hide
Type "clear && cd app"
Enter
Type `claude --permission-mode auto --settings '{"enabledPlugins":{"ponytail@ponytail":false},"statusLine":{"type":"command","command":"true"}}'`
Enter
Hide
Wait+Screen /trust this folder/
Sleep 1s
Down
Enter
Sleep 4s
Show
Sleep 1s
Type "design a better API for find_duplicates in app.py"
Sleep 1s
Enter
Sleep 2s
Hide
Wait+Screen /Using [a-z-]+/
Show
Sleep 3s
# shortcut: a fixed wait, as Claude Code shows nothing reliable when a reply ends; raise it if the diff comes out empty
Hide
Sleep 90s
Ctrl+C
Ctrl+C
Sleep 2s
Type "clear"
Enter
Show

# end on the result
Type "git diff"
Enter
Sleep 5s
Type "clear && echo github.com/agentique-ch/skill-index"
Enter
Sleep 3s
