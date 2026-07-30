"""Pytest configuration for md-renderer tests."""
import sys
from pathlib import Path

# Ensure render.py is importable
sys.path.insert(0, str(Path(__file__).parent.parent))