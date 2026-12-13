# Records docs/demo.gif: the agent answering one question about NYC with the
# SQL behind it and the rows it returned.
#
# Needs the data loaded first (`uv run nyc-agent load`, from the repository
# root). Then, from the repository root:
#
#   vhs docs/demo.tape
#
# Installing VHS: `brew install vhs` on a Mac; on Linux see
# https://github.com/charmbracelet/vhs#installation (it also needs ttyd and
# ffmpeg). The tape uses GPT-6.1 Terra through `llm` (agent-vm). On the Mac,
# delete ` --model llm:terra` below to use the local default model.

Output docs/demo.gif

Set Shell "bash"
Set FontSize 16
Set Width 1200
Set Height 720
Set Padding 24
Set TypingSpeed 35ms
Set WaitPattern /\$\s*$/
Set WaitTimeout 300s
# If the GIF runs long, uncomment to play it back faster:
# Set PlaybackSpeed 2

Hide
Type "export PS1='$ ' && uv run nyc-agent --help >/dev/null && clear"
Enter
Wait
Show

Sleep 500ms
Type `uv run nyc-agent ask "How many living street trees are there in Queens?" --model llm:terra`
Sleep 600ms
Enter
Wait
Sleep 5s
