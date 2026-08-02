"""Write and read the heartbeat file.

The contract that makes the rest work: a job writes a heartbeat on EVERY fire,
including the ones that did no work. A heartbeat only written on success cannot
tell "it succeeded an hour ago" apart from "it has been crashing for a week",
because both look like an old file.

Writes are atomic (temp file + os.replace) so a crash mid-write cannot leave a
truncated record that reads as corruption on the next check.
"""

import json
import os
import time


def write(path, outcome, detail="", meta=None):
    """Record one fire. `outcome` is a short string: ok, skipped, failed, ...

    Returns the record written, so a caller can log exactly what it recorded.
    """
    record = {
        "outcome": str(outcome),
        "detail": str(detail)[:500],
        "at": time.time(),
        "at_iso": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime()),
    }
    if meta:
        record["meta"] = meta
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2, sort_keys=True)
    os.replace(tmp, path)  # atomic on POSIX and Windows
    return record


def read(path):
    """Return (record, age_hours). (None, None) if absent; ({}, age) if corrupt.

    The three results are deliberately distinguishable: absent means the job has
    never reached the runner, corrupt means it wrote something unreadable, and a
    real record means it ran. Collapsing those loses the diagnosis.
    """
    if not os.path.exists(path):
        return None, None
    try:
        with open(path, encoding="utf-8-sig") as fh:
            record = json.load(fh)
    except (ValueError, OSError):
        return {}, None
    if not isinstance(record, dict):
        return {}, None
    age = (time.time() - os.path.getmtime(path)) / 3600.0
    return record, age
