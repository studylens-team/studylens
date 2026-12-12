"""Shared test setup.

The tutor speaks French by default (backend/harness/memory.py). Most tests were written against the
English replies, so the suite runs with TUTOR_LANGUAGE=English; tests of the French default and of
the French replies set the language themselves. Set before any backend module is imported, and
passed on to the servers the end-to-end tests start.
"""

import os

os.environ["TUTOR_LANGUAGE"] = "English"
