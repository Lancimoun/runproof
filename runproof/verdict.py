"""Turn a heartbeat into a verdict, without guessing.

Every rule here exists because the naive version of it produces a confident
wrong answer:

  * Staleness is measured against the job's DECLARED cadence with a margin, not
    a fixed constant. Twelve hours is dead for a two-hourly job and perfectly
    healthy for a daily one, so a hardcoded threshold must be wrong for someone.
  * A "skipped" fire is HEALTHY. A job that declined to run because another
    instance held the lock is the guard working; flagging it teaches the reader
    to ignore the check, and a check people ignore protects nothing.
  * An unreadable or missing heartbeat is UNKNOWN or NEVER_RAN -- never FAILING.
    A checker must not libel a job over a condition it cannot observe.
  * The same failure every fire gets its own verdict (STUCK). "Failed once" and
    "has failed identically forty times" call for different actions, and a single
    FAILING verdict hides the difference.
"""

from collections import namedtuple

OK = "OK"
NEVER_RAN = "NEVER_RAN"
STALE = "STALE"
FAILING = "FAILING"
STUCK = "STUCK"
UNKNOWN = "UNKNOWN"

Verdict = namedtuple("Verdict", "state healthy reason")

#: Outcomes that mean "the job did its job", including declining to run.
DEFAULT_HEALTHY = frozenset({"ok", "success", "skipped", "noop", "dry-run"})

#: How many cadences may elapse before a job is called stale. A sleeping laptop,
#: a slow fire, or one deferred by a lock should not read as death.
DEFAULT_MARGIN = 3.0


def judge(record, age_hours, interval_hours, healthy=None, margin=DEFAULT_MARGIN,
          repeats=0):
    """Return a Verdict. Pure: no clock, no filesystem, no network."""
    healthy = DEFAULT_HEALTHY if healthy is None else {h.lower() for h in healthy}

    if record is None:
        return Verdict(NEVER_RAN, False,
                       "no heartbeat exists — the job has never reached the runner. "
                       "Any belief that it works rests on something other than evidence.")
    if not record:
        return Verdict(UNKNOWN, False,
                       "a heartbeat exists but could not be parsed, so liveness cannot "
                       "be established either way.")
    if age_hours is None:
        return Verdict(UNKNOWN, False, "heartbeat age is unknown.")

    outcome = str(record.get("outcome", "?")).lower()
    when = record.get("at_iso", "?")
    limit = interval_hours * margin

    if age_hours > limit:
        return Verdict(STALE, False,
                       f"last fire was {age_hours:.1f}h ago (limit {limit:.1f}h for a "
                       f"{interval_hours:g}h cadence), outcome '{outcome}' at {when}. "
                       f"It has stopped firing.")
    if outcome not in healthy:
        if repeats >= 3:
            return Verdict(STUCK, False,
                           f"'{outcome}' on the last {repeats} consecutive fires — this is "
                           f"not a flake, it is a condition that will not clear on its own.")
        return Verdict(FAILING, False, f"last fire at {when} ended '{outcome}': "
                                       f"{record.get('detail') or 'no detail recorded'}")
    return Verdict(OK, True, f"last fire {when} ({age_hours:.1f}h ago): {outcome}")
