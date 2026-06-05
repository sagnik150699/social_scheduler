"""Application entry point.

Intended startup sequence (implemented across tasks T1–T8 — see TASKS.md):
    1. Load config (config/settings.yaml).
    2. Initialize the SQLite post queue + APScheduler persistent jobstore.
    3. Run the catch-up sweep: publish posts whose scheduled time already passed.
    4. Start the scheduler and launch the GUI / system-tray app.

This is currently a stub so the package is importable and runnable end-to-end as scaffolding.
"""

from __future__ import annotations


def main() -> int:
    """Console entry point (see ``[project.scripts]`` in pyproject.toml)."""
    print(
        "SocialScheduler — scaffold only.\n"
        "Nothing is wired up yet. See TASKS.md for the next task to implement."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
