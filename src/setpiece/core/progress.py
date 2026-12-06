"""Concise stage progress reporting to stderr so long runs never appear hung while stdout stays machine-readable."""

import sys


def emit_progress(stage: str, detail: str = "") -> None:
    """Write one flushed progress line to stderr."""
    line = f"[setpiece] {stage}: {detail}" if detail else f"[setpiece] {stage}"
    print(line, file=sys.stderr, flush=True)
