<h1 align="center">runproof</h1>

<p align="center"><strong>Prove a scheduled job actually ran.</strong><br/>
A job that fails loudly is a good day. The expensive one stops running and says nothing.</p>

<p align="center">
  <a href="https://github.com/Lancimoun/runproof/actions/workflows/ci.yml"><img src="https://github.com/Lancimoun/runproof/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/dependencies-zero%20(stdlib)-5ed7bd?style=flat-square" alt="Zero dependencies">
  <img src="https://img.shields.io/badge/License-MIT-blue?style=flat-square" alt="License: MIT">
</p>

<p align="center">
  <a href="#the-problem">The problem</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#the-verdicts">The verdicts</a> ·
  <a href="#design-rules">Design rules</a> ·
  <a href="#provenance">Provenance</a>
</p>

---

## The problem

You put something on a schedule — a cron job, a Task Scheduler entry, a nightly
sync, an autonomous agent. It works. You stop thinking about it.

Then one day it stops, and **nothing happens**. No error lands in your inbox. No
dashboard turns red. The log simply stops growing, and the honest answer to *"has
that been running?"* quietly degrades from a fact into a belief. You usually find
out from the consequence — the stale report, the backup that isn't there — which
is the most expensive possible moment to learn it.

The failure is not that the job broke. It is that **nothing was watching whether
it ran at all**, and absence of noise is indistinguishable from success.

runproof is the smallest thing that fixes that: the job writes a heartbeat on
*every* fire, and `judge()` turns that file into a verdict you can gate on.

---

## Quickstart

```bash
git clone https://github.com/Lancimoun/runproof   # or vendor the two files
```

There is no PyPI package, deliberately: runproof is two stdlib-only files, and
vendoring them is less machinery than depending on them.

**In the job** — write a heartbeat on every path, including the ones that did no work:

```python
from runproof import heartbeat

try:
    if another_instance_is_running():
        heartbeat.write("run.json", "skipped", "lock held by another driver")
    else:
        do_the_work()
        heartbeat.write("run.json", "ok", "42 records synced")
except Exception as exc:
    heartbeat.write("run.json", "failed", str(exc))
    raise
```

**In your monitoring** — read it back and judge it against the cadence you expect:

```python
from runproof import heartbeat, judge

record, age = heartbeat.read("run.json")
v = judge(record, age, interval_hours=2)      # "this should fire every 2h"

if not v.healthy:
    raise SystemExit(f"{v.state}: {v.reason}")
```

```text
STALE: last fire was 12.4h ago (limit 6.0h for a 2h cadence),
       outcome 'ok' at 2026-01-14T03:11:07. It has stopped firing.
```

That is the whole API: `write`, `read`, `judge`.

---

## The verdicts

| Verdict | Means | Healthy |
|---|---|:---:|
| `OK` | Fired recently, with an outcome you consider healthy | ✅ |
| `NEVER_RAN` | No heartbeat exists — it has never reached the runner | ❌ |
| `STALE` | It used to fire and has stopped | ❌ |
| `FAILING` | The last fire ended badly | ❌ |
| `STUCK` | The **same** failure on N consecutive fires | ❌ |
| `UNKNOWN` | The heartbeat is unreadable — liveness cannot be established | ❌ |

`STUCK` is separate from `FAILING` on purpose. *"Failed once"* and *"has failed
identically forty times"* call for completely different actions — a retry versus
a human — and collapsing them into one verdict hides the distinction that decides
what you do next.

---

## Design rules

Every rule here exists because the obvious version of it produces a confident
wrong answer.

**Staleness is measured against the cadence you declare, not a constant.**
Twelve hours is dead for a two-hourly job and perfectly healthy for a daily one.
Any hardcoded threshold is wrong for somebody, so `judge()` takes
`interval_hours` and applies a margin (default 3×) so a sleeping laptop or one
missed window does not read as death.

**A skipped fire is healthy.** A job that declined to run because another
instance held the lock is the guard *working*. Reporting that as a problem trains
the reader to ignore the check — and a check people ignore protects nothing.

**A missing or corrupt heartbeat is never `FAILING`.** It is `NEVER_RAN` or
`UNKNOWN`. A checker must not accuse a job of a condition it cannot observe; the
honest verdict for "I cannot tell" is "I cannot tell".

**Heartbeats are written on every outcome, including boring ones.** A heartbeat
written only on success cannot tell *"succeeded an hour ago"* from *"has been
crashing for a week"* — both are just an old file. Writing on failure is what
makes the file a liveness signal rather than a success log.

**Writes are atomic.** Temp file plus `os.replace`, so a crash mid-write cannot
leave a truncated record that the next check reads as corruption.

**`judge()` is pure.** No clock, no filesystem, no network — it takes a record
and an age and returns a verdict, which is why every rule above is testable in
both directions without touching a disk.

---

## Provenance

Extracted from operating an autonomous agent loop, where all three failures
happened for real inside a single week:

- **A lock outlived its iteration by 37 hours**, marked `in_progress` over work
  that had already finished, because the release step never ran after a crash —
  and the lock file was gitignored, so no diff, no `git status` and no review
  would ever have surfaced it.
- **A scheduled job was one command from being installed that would have failed
  on every single fire.** It was caught only by running the untested path before
  shipping it; a dry run had validated everything *except* the step that does the
  work.
- **A job failed identically every time** for one fixed reason, which a plain
  "failed" verdict would have reported as forty separate incidents instead of one
  standing condition.

The tool is small because each rule in it was paid for once already.

---

## The four verdicts, executed

The checked-in example walks every state against a real heartbeat file. CI runs it
on every push and a test compares this block against its actual output, so these
are not claims about behaviour — they are that behaviour, printed.

```bash
python -m examples.silent_job
```

```text
just ran   : OK
3h late    : OK
12.4h late : STALE  healthy=False
never ran  : NEVER_RAN  healthy=False
ran+failed : FAILING
```

Two distinctions do the work. **`STALE` is not `FAILING`** — a job that ran and
reported an error is a different fact from one that quietly stopped, and collapsing
them loses the expensive case. And **`NEVER_RAN` is not an error either**: an absent
heartbeat means nothing ran, which is precisely what error-based alerting cannot
see, because nothing failed.

Note that `3h late` still reads `OK`. The threshold comes from the cadence you
declare, not a fixed timeout — a two-hour job and a weekly job are not judged the
same way.

## Install & run

Nothing to install. Standard library only — `json`, `os`, `time`.

```bash
git clone https://github.com/Lancimoun/runproof
cd runproof
python -m unittest discover tests    # 26 tests, no installs
```

The CI badge above runs that exact command on Python 3.9–3.13. Because runproof
has zero dependencies, a green run with **no `pip install` step** is itself the
proof of the zero-dependency claim.


## Further reading

[**Your AI agent's tests are lying to you**](https://lancimoun.github.io/writing/fake-tests.html) — runproof answers "did the job actually run?". This answers the harder version: "did the check actually check?" — including a rule that had never matched anything, ever, while reporting success.

---

<p align="center"><sub>MIT · Built by <a href="https://github.com/Lancimoun">Architect L.</a> with Claude Code</sub></p>
