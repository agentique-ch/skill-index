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
Type@1ms "git "
Sleep 120ms
Type@1ms "clone "
Sleep 120ms
Type@1ms "https://github.com/agentique-ch/skill-index.git "
Sleep 120ms
Type@1ms "&& "
Sleep 120ms
Type@1ms "./skill-index/install.sh"
Sleep 120ms
Sleep 500ms
Enter
Wait+Screen /Fetching addyosmani/
Sleep 1500ms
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
Type "claude --model sonnet --effort low --permission-mode auto"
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
# shortcut: a fixed wait, as Claude Code shows nothing reliable when a reply ends; raise it if the reply is cut off
Hide
Sleep 40s
# end on the reply
Show
Sleep 10s
