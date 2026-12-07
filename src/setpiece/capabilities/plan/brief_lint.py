"""Lightweight brief linting: reject unmistakable tool-plumbing leakage and warn on style/policy drift."""

from __future__ import annotations

import re

from setpiece.schemas import SetpieceError

# Hard-reject patterns: unmistakable tool/CLI/filesystem plumbing leaked into the creative brief.
_ABS_PATH_RE = re.compile(r"(?:(?<!\w)/(?:home|Users|tmp|var|etc|opt|mnt)/[^\s\"']+|[A-Za-z]:\\[^\s\"']+)")
_QA_HOOK_RE = re.compile(r"\bwindow\.__(?:ready|textAt|seams|film|seek|settle|audioProbe)\b")
_CLI_FLAG_RE = re.compile(
    r"(?<!\w)--(?:slice-beats|max-revisions|brief-file|review-model|target-bytes|approved-study|agent-provider|reasoning-effort)\b"
)

# Soft-warning patterns: steering that fights Setpiece's strengths or duplicates its internal contract.
_ANTI_PLATE_RE = re.compile(
    r"\b(?:do not request external generated media|avoid generated plates|no generated plates|"
    r"use generated plates only if|skip generated plates|procedural[- ]only)\b",
    re.IGNORECASE,
)
_DELIVERY_BOILERPLATE_RE = re.compile(
    r"\b(?:study\.html|qa hooks?|offline single-file|deterministic (?:forward/reverse )?seek(?:ing)?|"
    r"readable reduced-motion state|only one targeted revision pass)\b",
    re.IGNORECASE,
)
_NEGATIVE_DISCLAIMER_RE = re.compile(
    r"\b(?:do not falsely|do not claim|not a validated|not guaranteed|not a universal cure|"
    r"never claim|no fabricated|no unsupported)\b",
    re.IGNORECASE,
)

MIN_BRIEF_CHARS = 3


def lint_brief(brief: str) -> tuple[list[str], list[str]]:
    """Return `(hard_errors, soft_warnings)` for a caller-supplied creative brief."""
    text = brief.strip()
    errors: list[str] = []
    warnings: list[str] = []

    if len(text) < MIN_BRIEF_CHARS:
        errors.append(
            f"Brief is too short ({len(text)} characters) to describe a subject or creative direction."
        )
        return errors, warnings

    path_match = _ABS_PATH_RE.search(text)
    if path_match:
        errors.append(
            f"Brief contains a local filesystem path ({path_match.group(0)!r}); pass project/output paths via CLI arguments, not inside `--brief`."
        )

    hook_match = _QA_HOOK_RE.search(text)
    if hook_match:
        errors.append(
            f"Brief references internal Setpiece QA hook `{hook_match.group(0)}`; Setpiece enforces its capture hooks automatically."
        )

    flag_match = _CLI_FLAG_RE.search(text)
    if flag_match:
        errors.append(
            f"Brief contains raw CLI flag `{flag_match.group(0)}`; pass Setpiece options on the command line rather than inside the creative brief."
        )

    if _ANTI_PLATE_RE.search(text):
        warnings.append(
            "Brief steers Setpiece away from generated plates/media; unless procedural-only art was explicitly requested, let Setpiece use generated plates where they strengthen the visual world (especially for Scroll)."
        )

    boilerplate_hits = {m.group(0).lower() for m in _DELIVERY_BOILERPLATE_RE.finditer(text)}
    if len(boilerplate_hits) >= 2:
        warnings.append(
            "Brief repeats Setpiece's internal delivery/QA contract ("
            + ", ".join(sorted(boilerplate_hits)[:4])
            + "); keep briefs focused on story, intuition, audience, tone, visual world, and riskiest beat."
        )

    disclaimer_hits = _NEGATIVE_DISCLAIMER_RE.findall(text)
    if len(disclaimer_hits) >= 4:
        warnings.append(
            f"Brief contains {len(disclaimer_hits)} defensive negative disclaimers; prefer positive explanatory direction and put factual boundaries in grounding/facts rather than long 'do not claim' checklists."
        )

    return errors, warnings


def validate_brief_or_raise(brief: str, *, has_storyboard: bool = False) -> list[str]:
    """Reject briefs with unmistakable tool-plumbing leakage and return non-blocking warnings."""
    if not brief.strip() and has_storyboard:
        return []
    errors, warnings = lint_brief(brief)
    if errors:
        detail = " ".join(errors)
        raise SetpieceError(
            code="brief-plumbing-leak",
            message=f"Creative brief rejected: {detail}",
            remedy=(
                "Rewrite `--brief` / `--brief-file` as a concise, story-first creative brief covering the subject's "
                "core intuition, audience, tone, visual direction, key facts/excerpts, and riskiest visual moment. "
                "Pass project directories, form, grounding, slice count, and revision limits via CLI flags instead "
                "(see `setpiece plan --help`)."
            ),
        )
    return warnings
