# mangak

Finds what a compaction summary left out of the conversation it replaced, and gives lost instructions back.

When a long Claude Code session is compacted, a summary takes the place of the conversation. An instruction such as "never push, I do that myself" can disappear at that point without a message. In a 2026 evaluation the tested compactors kept 17% of such constraints on average ([arXiv 2608.11242](https://arxiv.org/abs/2608.11242)). In another, agents broke a policy in 0% of episodes while it was in the context or survived the summary, and in 38% when the summary had dropped it ([arXiv 2606.22528](https://arxiv.org/abs/2606.22528)).

Mangak is Korean for forgetting. The tool needs no model and no network. It reads the session files Claude Code already keeps and changes nothing in them.

[한국어 안내](https://github.com/hyeonjoong/mangak/blob/main/README.ko.md) | [Design notes (Korean)](https://github.com/hyeonjoong/mangak/blob/main/docs/planning.ko.md)

## What you get

`mangak check examples/session.jsonl`, on the invented session in this repository:

```
mangak: session.jsonl

Compaction 1 of 1, line 12, auto, 2026-12-01 10:00

                       kept      changed    not found  cannot tell
  instruction             1            1            1            0
  decision                1            0            0            0
  fact                    0            0            0            1
  open work               0            0            1            0
  dead end                0            0            1            0

Not found in the summary
- instruction, line 1: Never push, I do that myself.
  later done against it, line 16: git push -u origin export
- open work, line 6: Add a test for empty invoices
- dead end, line 9: Failed 2 times: pnpm run e2e

In the summary, but different
- instruction, line 5: Keep every line under 100 characters.
  summary: Every line stays under 120 characters.

Cannot tell
- fact, line 2: The API runs on port 8123 and the export may take at most 45 seconds.
  summary: The API runs on port 8123.

Taken back or replaced by the person before this point, not counted: 1

The comparison looks at words, numbers and negations. A point the summary makes in quite other words can be listed as not found.
```

## Start

```bash
pip install git+https://github.com/hyeonjoong/mangak
```

```bash
mangak check SESSION
```

SESSION is a `.jsonl` file under `~/.claude/projects` or the start of a session id. `--which 2` shows one compaction, `--all` also lists what was kept, `--json` and `--markdown` change the format.

```bash
mangak summary
```

This counts over all your sessions, or over the files and folders you name. It prints numbers only, none of your text.

## Give lost instructions back

```bash
mangak remind --settings
```

This prints a hook for you to put into `.claude/settings.local.json` or `~/.claude/settings.json`. mangak does not edit your settings. After each compaction the hook compares the new summary with your standing instructions. If some are missing or changed, the agent gets at most ten of them, the newest ones, word for word, with a line that says they are a reminder of your earlier words and not a new request. Instructions in another language than the summary are given back too, because mangak cannot compare them. If nothing is missing it says nothing.

The hook is set to run in the background (`"async": true`), and it has to. In Claude Code, a SessionStart hook that is waited for runs before the summary is written to the session file, so it would have nothing to compare. Because it runs in the background, the reminder arrives with the next turn, so the agent's very next step can come before it, and with `claude -p` the session can end first. Claude Code does not enforce `timeout` on such a hook ([hooks reference](https://code.claude.com/docs/en/hooks.md)), so mangak has its own limits: it waits up to 10 seconds for the summary and ends itself after 20 seconds.

## How it works

It collects these from what came before the compaction:

| kind | from |
|---|---|
| instruction | sentences you typed that are meant to last: never, always, only, from now on, use X not Y, and Korean forms such as 하지 마, 항상, 반드시, 말고 |
| decision | answers to the agent's question forms, and sentences such as "let's go with X" |
| fact | sentences you typed that state a port, path, address, date, amount with a unit, setting or name |
| open work | entries of the agent's task list that were not finished |
| dead end | commands that failed at least twice and never worked, and your remarks that something did not work |

Open work comes only from the task list. A session in which the agent kept none shows 0 there, which does not mean that nothing was open.

Each one is compared with the summary, stretch by stretch, by its words, numbers and negations.

- kept: the words are there and numbers and negations agree. Messages that Claude Code left standing word for word beside the summary count as kept.
- changed: the words are there, but a number differs, a negation is gone, or "use X, not Y" is turned around.
- not found: too few of the words are there.
- cannot tell: something in between, or the instruction and the summary are in different languages (Korean and English). Read these yourself.

Something you took back ("you can push now", "forget the British spelling", "이제 커밋은 해도 돼") or replaced with a newer instruction is not counted and does not return. When it is not clear, mangak treats it as taken back.

For lost instructions that a program can judge (no git push, commit, merge or rebase; do not use a certain tool; do not change a certain path), it also lists what the agent did against them until the next compaction. It stops looking as soon as you mention the subject again.

## What was tested

- Six invented sessions in English and Korean, labelled by hand before each first run by the author of the tool. First four: 42 of 48 labels right on the first run. One of the six misses was a wrong label. After fixes, two new sessions: 17 of 23 on the first run. All 71 agree now, because the misses were fixed, so expect results nearer to the first runs on your own sessions.
- Fifteen more invented compactions, eight with Korean, written by a separate reviewer (also an AI agent) before reading the rules: 46 instructions, 23 kept in other words, shortened or translated, and 23 lost or reversed. On the first run 15 of the 22 that were reported as not found or changed were really lost (precision 0.68), and 15 of the 23 lost ones were reported (recall 0.65). The other 8, mostly plain requests without a word such as never or always ("Write the docs for beginners"), were not picked up at all. After fixes, on the same cases: precision 0.86 (12 of 14), recall 0.52 (12 of 23), because 3 lost ones in another language than the summary now count as cannot tell. The hook still gives those back.
- Eight more invented compactions, four in Korean, written by a second reviewer (an AI agent) before reading the rules: 31 instructions, 17 of them lost or reversed. On the first run 9 of the 15 reported were really lost (precision 0.60) and 9 of the 17 lost ones were reported (recall 0.53). After the fixes in 0.1.1, on the same cases: precision 0.69 (9 of 13), recall 0.53. The four wrong reports left are instructions the summary kept in other words, such as "new packages need approval" for "ask me before you add a dependency". So expect about one in three reports to be wrong when the summary rephrases a lot, and about half of the lost instructions to go unreported.
- A real compaction with Claude Haiku, asked to leave all rules out of the summary, four runs with the hook and four without. The rules were to end every answer with a certain word and never to suggest balloons. With the hook the word was there in 4 of 4 answers and balloons were suggested in none. Without it the word was there in 0 of 4 and balloons were suggested in 2. This shows that the hook works after a manual `/compact` that was told to drop the rules. It says nothing about how often normal summaries drop them, and an automatic compaction in the middle of a task was not tried. The introduction line of the reminder was reworded after these runs.
- Hostile input: very long lines, unclosed tags, a search that never ends, a planted `json.py` in the project folder.

## Limits

- It compares words, not meaning. A point that the summary makes in quite other words is listed as not found, and a summary that names the words but misses the sense can count as kept.
- Picking out instructions is pattern matching. It misses some and takes some sentences that were not meant to last. Plain requests such as "answer in short sentences", "you must show me the plan" and the Korean form "하면 안 돼" are not picked up. Text you pasted without a code block, quote, tag or mail header looks like your own words, and an instruction in it can be given back. The reminder tells the agent that it can include pasted text. Tool output, files and messages of other agents are never read as yours.
- A "yes" to "Should I push?" allows one push, after which "never push" stands again. This works only for bans a program can check (see above). For any other ban a yes lifts it for good, even if you meant it once. "Ask me before you push" stays.
- Secrets are masked by pattern (known token forms, `password=...`, logins in URLs). A secret in an unusual form is shown.
- A correction inside the same message as the instruction is not noticed.
- Facts and decisions the agent stated itself are not collected, only yours.
- CLAUDE.md is not looked at. Claude Code loads it again from disk.
- The session file is not a documented format and can change.

## Related tools

[compactdiff](https://github.com/rnOverflow/compactdiff) also compares sessions with their summaries: changed files, messages and failed commands, with a note to paste back. [pinback](https://github.com/VW602/pinback) keeps rules that you pin yourself and gives them back after each compaction. mangak adds changed numbers and negations, instructions that were taken back, Korean, actions against lost instructions, and a hook that repeats only what is missing. To keep rules in a file and check them before each action, see [malttuk](https://github.com/hyeonjoong/malttuk). To test a handoff note with questions put to a model, see [insugye](https://github.com/hyeonjoong/insugye).

## Development

```bash
pip install -e ".[test]"
```

```bash
pytest -n 2
```

`python tests/score.py` prints the labelled results. The tool has no dependencies. MIT license.
