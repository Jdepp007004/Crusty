"""
conftest.py — pytest configuration for the crustdata-er test suite.

Sets the project root in sys.path so that 'import src.*' works from the
tests/ directory without requiring package installation.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure the project root is on sys.path
PROJECT_ROOT = Path(__file__).parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
