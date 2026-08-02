"""runproof — prove a scheduled job actually ran.

A job that fails loudly is a good day. The expensive failure is the one that
stops running and says nothing: the log stops growing, no error appears, and the
honest answer to "has it been working?" quietly becomes "I assumed so".

runproof turns that assumption into a check. A job writes a heartbeat on EVERY
outcome -- success, skip, and crash alike -- and `judge()` reads it back and
returns a verdict you can gate on.

Stdlib only. No daemon, no server, no dependency.
"""

from .heartbeat import read, write
from .verdict import OK, NEVER_RAN, STALE, FAILING, STUCK, UNKNOWN, Verdict, judge

__all__ = ["read", "write", "judge", "Verdict",
           "OK", "NEVER_RAN", "STALE", "FAILING", "STUCK", "UNKNOWN"]
__version__ = "0.1.0"
