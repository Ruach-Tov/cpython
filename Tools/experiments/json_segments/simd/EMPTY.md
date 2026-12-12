# Empty JSON containers

Follow [MACRO.md](MACRO.md) at 0cfb657 for the official source and [DECIMAL.md](DECIMAL.md) through cdecimalbuild.py in a scratch directory. Stock is the installed GIL CPython 3.12.16. The others are compatibility extensions on the same interpreter, using the f876971 C formatter. This was a shared AMD EPYC 9V74 guest.

## Did EMPTY regress?

Two independent runs of pyperf 2.11.0 with the official EMPTY case gave +6.9% [−8.3, +27.1] and −8.3% [−31.4, +2.2] for cdecimal elapsed time versus stock. Each used 18 blocks of three fresh workers, all six orders three times, three warmups and five measured values per worker, 16 loops of 2,000 calls per value. Neither resolves 2.8%.

Using the same official function and data within one process, alternating all six orders in each of 51 blocks, gave **+6.9% [+4.0, +12.7]**. The fast path gave −11.7% [−16.9, −5.7] versus stock. Independent timeit checks on CPUs 2 and 8 also found a small consistent penalty and reversed it. The direction is credible here. The precise magnitude is environment dependent.

## Where the time goes

Median ns for an empty dict on CPU 2, with prebuilt arguments in the first three rows. Construction includes disposal. These are separately timed operations, so differences need not add up.

| Operation | Stock | cdecimal | emptyfast |
|---|---:|---:|---:|
| Construct C encoder | 100.3 | 100.0 | 106.8 |
| Call reused C encoder | 81.4 | 107.2 | 47.2 |
| Construct and call | 175.1 | 201.8 | 142.8 |
| json.dumps | 684.5 | 718.8 | 650.6 |

Construction alone does not explain the original gap. emptybuild.py caches two immutable one-element result tuples per module. After validating the call, exact empty dict, list and tuple roots can return a new reference before planning. No recursive or subclass shortcut. No instruction changes.

## Controls

CPU 8 median paired change in json.dumps elapsed time vs stock, negative is faster. Full intervals in [empty-confirm.txt](empty-confirm.txt) and the [CPU 2 run](empty-balanced.txt).

| Input | cdecimal | emptyfast |
|---|---:|---:|
| Empty dict | +5.8% | −5.2% |
| Empty list | +6.3% | −5.0% |
| Empty tuple | +6.7% | −5.4% |
| One element, dict / list / tuple | −8.6 / −8.7 / −8.4% | −8.6 / −9.4 / −8.4% |
| Empty under dict and list, dict / list / tuple | −13.0 / −13.2 / −13.5% | −12.1 / −12.1 / −12.1% |
| 512 dicts, shared / distinct | −42.3 / −42.1% | −44.7 / −46.2% |
| 512 lists, shared / distinct | −53.4 / −53.2% | −55.2 / −54.1% |
| 512 empty tuples, shared | −56.7% | −56.5% |
| Record with id, name and empty fields | −20.0% | −21.5% |
| 256 records with id and empty fields | −55.2% | −54.1% |
| 256 mixed empty triples | −66.3% | −66.8% |

CPython reuses the exact empty tuple. The 256-record case **regressed 2.5% [2.1, 2.8] vs cdecimal**, also about 2.4% on CPU 2. Nonempty inputs never hit the cache. Layout and dispatch effects remain possible. Keep this experimental.

Each timeit case uses 31 blocks of shuffled permutations repeated three times per block. Each row of raw data contains within-block medians. Summary columns give stock, cdecimal and emptyfast median ns, then paired median percent changes cdecimal/stock, emptyfast/stock and emptyfast/cdecimal with 95% percentile intervals from resampling blocks 5,000 times. Ratios of marginal medians may differ. Intervals reflect local variation and cannot account for systematic drift, code layout or other hardware.

## Reproduce

    python3 emptybuild.py
    PYTHONMALLOC=debug python3 emptycheck.py
    python3 emptyofficial.py > empty-official.csv
    python3 emptyofficial.py > empty-repeat.csv
    taskset -c 7 python3 emptywithin.py > empty-within.csv
    python3 emptybench.py --balanced > empty-balanced.csv
    taskset -c 8 python3 emptybench.py --balanced > empty-confirm.csv
    python3 emptystats.py empty-balanced.csv empty-official.csv
    python3 emptystats.py empty-confirm.csv empty-repeat.csv
    python3 emptystats.py empty-within.csv empty-official.csv

Adjust affinity to permitted CPUs. All 299 option/input comparisons matched cdecimal, plus direct API, cycle and subclass checks. These include separators, indent, default, encoder override, sorting and invalid arguments. Some options use Python fallback on this host. There were 18 pre-existing differences against stock 3.12.16 for an empty dict subclass overriding items(), alone or nested. Both experimental builds serialize the items it supplies while stock skips them on the affected paths.
