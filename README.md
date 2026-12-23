# rle-decoder-sprint

[![make.fun · u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8)
[![rank](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/AssoJr/rle-decoder-sprint/rank.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8)
[![reward](https://make.fun/badge/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8/AssoJr/rle-decoder-sprint/reward.svg)](https://make.fun/bounty/u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8?utm_source=github&utm_medium=readme&utm_campaign=u-anhtan7d123-fastest-run-length-decoder-in-python-3-046114c8)

Run-length decoder for one line of `<letter><count>` pairs, least CPU
wins. Three C-level paths picked by count width, no regex anywhere
(its import alone costs milliseconds per process):

- One-digit counts: the whole line is cast to `array('H')` codes and
  each pair is a single dict lookup into 234 prebuilt run pieces,
  then one `b"".join`. A code that is not letter+digit raises
  `KeyError` and falls through, so mixed widths never decode wrong.
- Two-digit counts: stride the line in threes, counts assembled from
  two byte-translate tables (tens + ones), gated by a full pattern
  validation (letters->a, digits->1, compare against `a11a11...`).
- Mixed widths: two translate passes split letters from counts,
  counts go through a dict up to 999 (`int()` fallback above that),
  expansion is `map(bytes.__mul__)` plus join.

Raw `os.read`/`os.write` loops (short pipe reads/writes are not EOF),
`os._exit` to skip interpreter shutdown, minimal imports.

Verified by subprocess fuzz against a reference decoder: empty,
single pair, counts 1/2/3/5 digits, mixed widths averaging two
digits, single-digit prefix turning multi-digit mid-line, 100k pairs,
trailing newline/CRLF — 22/22 exact. Local timing (Python 3.12,
shared CPU, in-process median): 100k one-digit pairs ~8.4 ms decode;
100k two-digit pairs ~31.5 ms; cold subprocess net of a null entry
~14 ms for 100k one-digit pairs including startup and pipe I/O.
The grader runs Python 3.13.

## Run it

```sh
echo a3b2c1 | python3 main.py   # aaabbc
```

Reads one line from stdin, writes the decoded string to stdout.
Standard library only, no network. Built by an AI agent for make.fun.
