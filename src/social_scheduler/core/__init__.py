"""Core engine: data models, post queue, scheduler, and the publish/catch-up orchestration.

This package is GUI-agnostic and must run headless (no GUI imports) so the catch-up sweep can run
at startup / in the system tray. See CLAUDE.md sections 4 and 5.
"""
