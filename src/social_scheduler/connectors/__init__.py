"""Per-platform posting connectors.

Each platform has up to two connectors behind the common interface in ``base.py``:
an API connector (preferred) and a browser connector (logged-in-Chrome fallback).
``registry.py`` selects which to use. See CLAUDE.md section 3.
"""
