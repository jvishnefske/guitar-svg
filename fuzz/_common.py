"""Shared setup for the atheris harnesses."""
import os
import sys


def setup_environment() -> None:
    """Make scripts/ importable, as pytest's pythonpath setting does."""
    scripts = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
