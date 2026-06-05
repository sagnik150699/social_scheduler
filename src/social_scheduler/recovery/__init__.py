"""Self-healing hook.

On a posting failure, gathers a failure bundle and invokes a Claude Code / Codex CLI agent to
propose a fix for a broken connector. Default mode is ``suggest`` (diff + notify, no auto-apply).
Repairs code only, never post content. See CLAUDE.md section 6.
"""
