# Colossal Cave as an interactive text workload

[Brandon Rhodes's Python Adventure](https://github.com/brandon-rhodes/python-adventure)
ships two deterministic Python prompt walkthroughs. This harness uses the unmodified
[1.7 wheel](https://pypi.org/project/adventure/1.7/) and executes only the two
hash-checked fixtures. Run in a fresh virtual environment in this directory.

```sh
python3 -m pip install --only-binary=:all: --no-deps --require-hashes -r cave_requirements.txt
export PYTHONHASHSEED=1
python3 cave_speedrun.py --route perfect --show
python3 cave_speedrun.py --route long
python3 profile_cave.py
bash run_cave.sh
```

The last command replaces the sample CSVs. It uses Linux taskset on CPUs 1 through 7
sequentially. Adjust for the available CPU set. The order seed only shuffles the
six jobs in each round. The walkthrough sets the game seed. Display mode echoes
the commands and checks the replies without timing.

## What we measure

Each run starts a fresh game and namespace. We execute Python interactive statements
with the normal display hook and capture UTF-8 through a write-through TextIOWrapper
over BytesIO. The process CPU timer includes game logic, Python execution, prompt
writes, response assembly, encoding and buffer growth. It excludes startup, imports
and initial game setup, welcome text, pre-run collection, validation, user input,
command echo and terminal rendering. Save and restore (compressed pickle in memory)
and a diagnostic expression are timed separately. Session totals include those
blocks. This is a warm REPL workload with short responses, without screen redraws.

* Cached reuses compiled commands. Every response is computed anew.
* Compile adds compilation of each command in single-statement mode.
* Status uses cached commands and replaces the constant prompt with an f-string
  showing zero-padded turn and room numbers. It includes lookups and longer writes.

Preflight checks each response against upstream doctests and checks the final
score, turn count and finished state. Plain and compiled runs must match the same
transcript including prompts. Status has its own preflight reference. All 378
timed transcripts matched byte for byte, including the welcome text. The CSVs
record SHA-256 for cross-process comparisons.

## Stock baseline

CPython 3.12.16, AMD EPYC 9V74, shared Linux host. Median of seven process
medians, nine shuffled rounds per process. Brackets span process medians and
describe variability. These are not confidence intervals.

| Route and score | Play inputs | Cached ms | Compile ms | Status ms |
| --- | ---: | ---: | ---: | ---: |
| Long, 698 turns, 278/350 | 722 | 30.69 [26.75–34.89] | 42.99 [34.20–46.80] | 35.18 [31.63–41.10] |
| Perfect, 266 turns, 350/350 | 268 | 10.89 [8.48–13.83] | 14.68 [11.58–15.81] | 10.42 [8.55–14.45] |

Commands and game turns differ, especially when restoring earlier state.
Long adds 15.93 ms for checkpoint operations in cached mode, bringing the
median session to 46.63 ms. Pairing play times within rounds before taking
medians gives compile overheads of 27.7% and 30.2%. Status ratios span
0.946–1.318 and 0.827–1.104 across processes. Neither route reliably isolates
a prompt penalty. See [summary](cave_summary.csv) and [profile](cave_profile.txt).

## Where fusion could help

The six game modules contain no f-strings. They exercise formatting, uppercasing,
incremental concatenation and trailing newline normalization. The long run visits
98 rooms and emits 1,307 nonempty fragments across 723 commands including save.
310 commands have multiple fragments, up to 15. The median response is 67 bytes.
The perfect route visits 71 rooms with 455 fragments and a 72.5-byte median.

Running profile_cave.py with the separate CPython 3.12.10 sys._str_life
instrumentation also writes the four trace files. Tracing includes checkpoints
and excludes initialization. No traced timings enter the table. The long plain
trace records 723 slice-to-concatenation transitions (71,793 payload bytes)
and 1,171 concatenation results consumed by further concatenation (162,081
payload bytes). The status trace adds 1,454 formatted fields feeding 727
prompt joins (18,902 joined bytes). These counts describe opportunities.
They do not measure recoverable allocation or CPU savings.

A next test could accumulate uppercased fragments and normalize the trailing
newlines once at the response boundary. Preserve the existing str result,
including reads during command handling, and require unchanged transcripts.
Measure assembly separately alongside the whole route. The current runs
establish a baseline only. They do not invoke the private fusion extension.
