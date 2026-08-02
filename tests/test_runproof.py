"""Both directions on every verdict. A checker that only proves it catches
failures cannot tell you it has not started crying wolf on healthy jobs -- and a
checker that cries wolf gets muted, at which point it protects nothing.
"""

import json
import os
import tempfile
import unittest

from runproof import heartbeat, verdict
from runproof.verdict import OK, NEVER_RAN, STALE, FAILING, STUCK, UNKNOWN


def rec(outcome="ok", detail="", iso="2026-01-01T00:00:00"):
    return {"outcome": outcome, "detail": detail, "at_iso": iso, "at": 0}


class Healthy(unittest.TestCase):
    def test_a_recent_success_is_ok(self):
        v = verdict.judge(rec("ok"), 0.5, 2.0)
        self.assertEqual(v.state, OK)
        self.assertTrue(v.healthy)

    def test_a_skipped_fire_is_healthy(self):
        # The guard working is not a fault. Flagging it is how a check gets muted.
        self.assertTrue(verdict.judge(rec("skipped"), 0.5, 2.0).healthy)

    def test_a_dry_run_is_healthy(self):
        self.assertTrue(verdict.judge(rec("dry-run"), 0.5, 2.0).healthy)

    def test_the_healthy_set_is_caller_definable(self):
        v = verdict.judge(rec("deferred"), 0.5, 2.0, healthy={"deferred"})
        self.assertEqual(v.state, OK)


class Staleness(unittest.TestCase):
    def test_stale_against_a_fast_cadence(self):
        self.assertEqual(verdict.judge(rec(), 12.0, 2.0).state, STALE)

    def test_the_same_age_is_fine_on_a_slow_cadence(self):
        # The whole reason staleness is not a constant: 12h is dead for a
        # two-hourly job and healthy for a daily one.
        self.assertEqual(verdict.judge(rec(), 12.0, 24.0).state, OK)

    def test_margin_absorbs_one_missed_window(self):
        self.assertEqual(verdict.judge(rec(), 5.0, 2.0).state, OK)

    def test_but_not_many_missed_windows(self):
        self.assertEqual(verdict.judge(rec(), 7.0, 2.0).state, STALE)


class Failure(unittest.TestCase):
    def test_a_failed_fire_is_caught(self):
        self.assertEqual(verdict.judge(rec("failed", "exit 1"), 0.5, 2.0).state, FAILING)

    def test_the_detail_is_carried_into_the_reason(self):
        self.assertIn("exit 1", verdict.judge(rec("failed", "exit 1"), 0.5, 2.0).reason)

    def test_a_repeated_identical_failure_is_stuck_not_merely_failing(self):
        # "failed once" and "has failed identically 40 times" need different
        # actions; one verdict for both hides the distinction that matters.
        self.assertEqual(verdict.judge(rec("auth-missing"), 0.5, 2.0, repeats=40).state, STUCK)


class NeverLibelAJob(unittest.TestCase):
    def test_no_heartbeat_is_never_ran_not_failing(self):
        self.assertEqual(verdict.judge(None, None, 2.0).state, NEVER_RAN)

    def test_corrupt_heartbeat_is_unknown_not_failing(self):
        self.assertEqual(verdict.judge({}, None, 2.0).state, UNKNOWN)

    def test_unknown_age_is_unknown(self):
        self.assertEqual(verdict.judge(rec(), None, 2.0).state, UNKNOWN)


class HeartbeatFile(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "hb.json")

    def test_write_then_read_round_trips(self):
        heartbeat.write(self.path, "ok", "all good")
        record, age = heartbeat.read(self.path)
        self.assertEqual(record["outcome"], "ok")
        self.assertEqual(record["detail"], "all good")
        self.assertLess(age, 1.0)

    def test_missing_file_reads_as_absent_not_corrupt(self):
        record, age = heartbeat.read(os.path.join(self.dir, "nope.json"))
        self.assertIsNone(record)
        self.assertIsNone(age)

    def test_corrupt_file_reads_as_corrupt_not_absent(self):
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("{not json")
        record, _ = heartbeat.read(self.path)
        self.assertEqual(record, {})

    def test_write_leaves_no_temp_file_behind(self):
        heartbeat.write(self.path, "ok")
        self.assertEqual([f for f in os.listdir(self.dir) if f.endswith(".tmp")], [])

    def test_meta_is_preserved(self):
        heartbeat.write(self.path, "ok", meta={"host": "ci"})
        record, _ = heartbeat.read(self.path)
        self.assertEqual(record["meta"]["host"], "ci")

    def test_detail_is_bounded_so_a_traceback_cannot_bloat_the_file(self):
        heartbeat.write(self.path, "failed", "x" * 5000)
        record, _ = heartbeat.read(self.path)
        self.assertLessEqual(len(record["detail"]), 500)


class EndToEnd(unittest.TestCase):
    def test_a_real_file_drives_a_real_verdict(self):
        d = tempfile.mkdtemp()
        path = os.path.join(d, "hb.json")
        heartbeat.write(path, "failed", "boom")
        record, age = heartbeat.read(path)
        self.assertEqual(verdict.judge(record, age, 2.0).state, FAILING)


if __name__ == "__main__":
    unittest.main(verbosity=2)
