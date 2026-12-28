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

# tick two skills that do the same job, on a clean screen: searching "tdd" shows just those two
Type "skill-index pick"
Sleep 500ms
Enter
Wait+Screen /space on\/off/
Sleep 2s
Type "/"
Type@120ms "tdd"
Sleep 1s
Enter
Sleep 500ms
Space
Sleep 700ms
Down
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
Type "add a check for empty input to app.py, test first"
Sleep 1s
Enter
Sleep 2s
Hide
# the agent asks which of the two to use, in a dialog with checkboxes
# shortcut: expects checkboxes, Claude can also ask another way; record again if this wait times out
Wait+Screen /to toggle/
Sleep 1s
Show
Sleep 4s
Space
Sleep 1500ms
# Submit is below the two skills and "Type something else"
Down
Sleep 300ms
Down
Sleep 300ms
Down
Sleep 700ms
Enter
Sleep 1s
# confirms a review screen if there is one, and does nothing otherwise
Enter
# end while it loads
Sleep 4s
