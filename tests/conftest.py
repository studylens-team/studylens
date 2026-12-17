"""Shared test setup.

The tutor speaks English by default (backend/harness/memory.py). The suite also sets
TUTOR_LANGUAGE=English, so a developer's .env can't change the results; tests of French and of
the French replies set the language themselves. Set before any backend module is imported, and
passed on to the servers the end-to-end tests start.
"""

import os

os.environ["TUTOR_LANGUAGE"] = "English"

# The stage-script switches (backend/live.py, Dec 13) are on by default. The older live tests were
# written before them, so the suite runs with both off; tests/test_stage_script.py turns them on.
os.environ["TUTOR_FOLLOW_STUDENT"] = "0"
os.environ["LIVE_CHECK_PHOTO"] = "0"
