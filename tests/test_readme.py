"""The README must be runnable, not merely readable.

Two failures this file exists for, both found in the README rather than the code:

1.  The Quickstart opened with `pip install --no-deps runproof`. There is no such
    package — pypi.org returns **404** — so the first command a reader typed
    failed. Worse, it contradicted this same README two sections down, which says
    "Nothing to install" and calls the absence of a `pip install` step the proof
    of the zero-dependency claim. A document can hold both a claim and its
    refutation and read fine, because nobody reads a README end to end looking
    for contradictions.

2.  The output blocks were quoted, not produced. A `text` block is the part of a
    repository most likely to drift and least likely to be noticed, because
    nothing executes it.

So: the example is run, and the README must contain exactly what it printed. If a
verdict name or a threshold changes, the documentation goes red alongside the
code instead of quietly describing a program that no longer exists.

Stdlib-only, like the library it documents.
"""

import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
EXAMPLE = ROOT / "examples" / "silent_job.py"


class ReadmeIsExecutable(unittest.TestCase):
    def setUp(self):
        self.readme = README.read_text(encoding="utf-8")

    def test_the_example_exists_and_is_referenced(self):
        self.assertTrue(EXAMPLE.is_file(), "examples/silent_job.py is missing")
        self.assertIn("python -m examples.silent_job", self.readme)

    def _run(self):
        proc = subprocess.run(
            [sys.executable, "-m", "examples.silent_job"],
            cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="strict", timeout=120,
        )
        self.assertEqual(proc.returncode, 0,
                         f"the documented example failed to run:\n{proc.stderr}")
        return proc.stdout

    def test_the_readme_carries_the_examples_exact_output(self):
        output = self._run().strip()
        self.assertTrue(output, "the example produced no output to compare")
        self.assertIn(output, self.readme,
                      "the README no longer carries what the example prints:\n"
                      f"--- actual ---\n{output}")

    def test_the_output_is_deterministic_so_it_can_be_pinned(self):
        # Heartbeats carry timestamps. If one reached the printed output the
        # README could never match twice, and the tempting fix would be to
        # weaken this into a substring check that proves nothing.
        self.assertEqual(self._run(), self._run(),
                         "the example is not reproducible, so its output cannot be pinned")

    def test_every_verdict_name_in_the_readme_is_a_real_one(self):
        """The names, checked against the source rather than against memory.

        Written because a *sibling* document described these four states as
        FRESH / LATE / SILENT / NEVER_RAN. Three of those do not exist. Plausible
        names for a heartbeat library, invented rather than read, and nothing
        caught them because no check compared prose to source.
        """
        from runproof import verdict

        real = {v for k, v in vars(verdict).items()
                if k.isupper() and isinstance(v, str)}
        self.assertTrue(real, "expected verdict constants to discover")
        invented = {"FRESH", "LATE", "SILENT", "HEALTHY", "DEAD"} - real
        for name in sorted(invented):
            with self.subTest(name=name):
                self.assertNotIn(
                    name, self.readme,
                    f"the README names a verdict {name!r} that the code does not define")
        for name in sorted(real):
            with self.subTest(name=name):
                self.assertIn(name, self.readme,
                              f"verdict {name!r} exists but the README never mentions it")

    def test_the_readme_does_not_instruct_an_install_that_would_fail(self):
        """runproof is not published, and says so. A `pip install runproof` line
        is not a typo — it is an instruction that 404s for every reader."""
        # Scoped to fenced command blocks on purpose. The first version scanned
        # the whole document and fired on a sentence that *quoted* the old
        # command while explaining why it was wrong. A citation is not an
        # instruction, and a check that cannot tell them apart forbids
        # discussing the very mistake it exists to prevent.
        blocks = re.findall(r"```(?:bash|sh|console)\n(.*?)```", self.readme, re.S)
        self.assertTrue(blocks, "expected at least one command block in the README")
        for block in blocks:
            for line in block.splitlines():
                if line.strip().startswith("pip install"):
                    with self.subTest(line=line.strip()):
                        self.assertNotIn(
                            "runproof", line,
                            "README instructs installing an unpublished package")


if __name__ == "__main__":
    unittest.main(verbosity=2)
