"""The whole point of runproof, in one runnable file. CI runs it.

A job that fails loudly is a good day. The expensive one stops running and says
nothing — and "nothing" is exactly what monitoring built around error alerts
sees. This walks all four verdicts against a real heartbeat file, so the README's
claims are executed rather than asserted.

Everything here is stdlib-only and writes to a temporary directory: no install,
no network, no daemon.

The output is deliberately free of timestamps. Every real heartbeat carries one,
and printing it would make this example's output different on every run — while
the README quotes that output verbatim, with a test that re-runs the file and
compares. A demo whose output cannot be pinned cannot be checked, and an
unchecked example is the thing that rots first.

Run it:  python -m examples.silent_job
"""

import tempfile
from pathlib import Path

from runproof import heartbeat, judge


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        beat = str(Path(tmp) / "nightly-sync.json")

        # 1. The job writes on every path — including the one that did no work.
        #    That branch is the whole reason a heartbeat beats an error alert:
        #    "skipped" is a real outcome, and silence is not.
        heartbeat.write(beat, "ok", "42 records synced")
        record, age = heartbeat.read(beat)
        print(f"just ran   : {judge(record, age, interval_hours=2).state}")

        # 2. Late, but not yet a failure. Cadence decides the threshold, so a
        #    2-hour job and a weekly job are not judged the same way.
        print(f"3h late    : {judge(record, 3.0, interval_hours=2).state}")

        # 3. Far enough past the cadence that it has stopped, not slipped.
        stale = judge(record, 12.4, interval_hours=2)
        print(f"12.4h late : {stale.state}  healthy={stale.healthy}")

        # 4. The file that was never written at all. This is the case error
        #    alerting cannot see: nothing failed, because nothing ran.
        missing, missing_age = heartbeat.read(str(Path(tmp) / "never-ran.json"))
        never = judge(missing, missing_age, interval_hours=2)
        print(f"never ran  : {never.state}  healthy={never.healthy}")

        # 5. A job that ran and reported failure is a different fact from a job
        #    that vanished. runproof keeps them apart.
        heartbeat.write(beat, "failed", "upstream 502")
        failed_record, failed_age = heartbeat.read(beat)
        print(f"ran+failed : {judge(failed_record, failed_age, interval_hours=2).state}")


if __name__ == "__main__":
    main()
