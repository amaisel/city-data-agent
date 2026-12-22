# gpt-oss-120b agent mode, second rerun: what will be compared

*Written December 22, 2026, before the run.*

## What was already seen

The first rerun of gpt-oss-120b in agent mode (December 22, with the native-format parser from PR #8) scored 127 of 270 as originally graded and 128 after the question fixes. Of its 142 misses, 103 ran out of steps. In 76 of those, at least one reply was a final answer written as bare JSON (`{"kind": ..., "text": ..., "sql": ...}`) without the answer tool's wrapper, which the agent couldn't read. I chose this parser fix because of those 76. The original first run scored 33 of 270.

## What changes

Only the parser: the agent now takes a reply that is exactly such an object (bare, in a ```json fence or in `<answer>` tags, with only those keys, a known kind, SQL for an answer and text for a clarify or decline) as a call to the answer tool. Everything else is the same as the first rerun: model `llm:oss`, `--mode agent`, `evals/templates.toml` with `--phrasings 1` (270 groups), 10 steps, 300-second model timeout, the same database snapshot. On every stored reply from GPT-6 Luna, GPT-6.1 Terra and GPT-6.2 Sol, and every single-mode reply, the new parser reads nothing that the old one didn't.

## What will be reported, whichever way the score moves

All three gpt-oss-120b agent runs are graded the same way, against the current questions, with `eval regrade` (no model calls).

1. The score of the second rerun with its 95% interval (bootstrap over question groups).
2. The paired difference from the first rerun and from the original run: the difference with its 95% interval, the counts of questions only one run passed, and the exact McNemar p-value.
3. The paired difference from gpt-oss-120b's own single mode (three-run majority), as in the write-up.
4. Misses split by cause: wrong answer (or asked or declined when it shouldn't), ran out of steps, timed out, blocked by the content filter.
5. How many final answers came as bare JSON, and how many of the 76 questions above now pass.

Each run is a single run, and gpt-oss-120b changed its grade on 41 of 270 questions across three single-mode runs, so run-to-run noise is large. I'll call the score changed only if the paired 95% interval excludes zero, and give the direction and interval either way. If the score barely moves, the write-up will say the bare-JSON answers weren't what held it back. If it falls, it says that too.

Expected cost: the first rerun recorded $0.57, a lower bound because 8 questions had no token counts. This one should cost about the same, likely under $1.
