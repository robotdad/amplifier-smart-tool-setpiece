"""Tests for brief linting (`brief_lint.py`) and workspace-progress stall detection (`amplifier_agent.py`)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, cast

import pytest

from setpiece.capabilities.plan.brief_lint import lint_brief, validate_brief_or_raise
from setpiece.capabilities.plan.plan import plan
from setpiece.intelligence.amplifier_agent import workspace_progress_fingerprint
from setpiece.intelligence.interface import stall_guard_config
from setpiece.schemas import SetpieceError


def test_clean_story_first_brief_has_no_errors_or_warnings() -> None:
    brief = (
        "# How Active Noise-Canceling Headphones Erase Sound\n\n"
        "Explain how a steady low-frequency cabin hum gets sampled by an outer microphone, "
        "inverted in phase into anti-noise, and canceled via destructive interference at the ear, "
        "while sudden unpredictable speech leaks through. Calm, concrete tone; riskiest beat is "
        "the live phase-alignment comparison."
    )
    errors, warnings = lint_brief(brief)
    assert errors == []
    assert warnings == []


def test_brief_lint_rejects_local_paths_qa_hooks_and_cli_flags() -> None:
    for bad, token in [
        ("Explain waves. Put all files under /home/user/work/demo/project.", "/home/user/work/demo/project."),
        ("Explain waves and expose window.__ready and window.__textAt cleanly.", "window.__ready"),
        ("Explain waves with --slice-beats 2 and --max-revisions 1.", "--slice-beats"),
        ("x", "too short"),
    ]:
        errors, _ = lint_brief(bad)
        assert errors, f"Expected hard error for {token!r}"
        with pytest.raises(SetpieceError) as exc:
            validate_brief_or_raise(bad)
        assert exc.value.code == "brief-plumbing-leak"


def test_brief_lint_warns_without_rejecting_on_anti_plate_boilerplate_and_caveats() -> None:
    brief = (
        "Create a study.html deliverable with QA hooks and offline single-file delivery. "
        "Do not request external generated media. "
        "Do not falsely claim total silence; do not claim zero delay; "
        "not a validated acoustic simulation; not guaranteed for every frequency."
    )
    errors, warnings = lint_brief(brief)
    assert errors == []
    assert len(warnings) == 3
    assert any("generated plates" in w for w in warnings)
    assert any("delivery/QA contract" in w for w in warnings)
    assert any("negative disclaimers" in w for w in warnings)


def test_plan_rejects_plumbing_leaked_brief_before_calling_intelligence(tmp_path: Path) -> None:
    called = False

    class BoomIntelligence:
        implementation = "fake"
        steering = "restart"
        model = "openai/gpt-6.2-sol"

        def preflight(self) -> None:
            nonlocal called
            called = True

        async def start(self, request: Any) -> Any:
            nonlocal called
            called = True
            raise AssertionError("Should not invoke intelligence when brief is rejected")

    with pytest.raises(SetpieceError) as exc:
        asyncio.run(
            plan(
                project_dir=tmp_path / "proj",
                form="scroll",
                brief="Explain tides and write everything to /home/user/work/tides.",
                intelligence=cast(Any, BoomIntelligence()),
            )
        )
    assert exc.value.code == "brief-plumbing-leak"
    assert called is False


def test_stall_guard_config_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SETPIECE_STALL_TOOL_CALLS", raising=False)
    monkeypatch.delenv("SETPIECE_STALL_IDLE_SECONDS", raising=False)
    assert stall_guard_config(50, 900) == (50, 900)

    monkeypatch.setenv("SETPIECE_STALL_TOOL_CALLS", "25")
    monkeypatch.setenv("SETPIECE_STALL_IDLE_SECONDS", "0")
    assert stall_guard_config(50, 900) == (25, None)


def test_workspace_progress_fingerprint_tracks_src_and_ignores_review_dirs(tmp_path: Path) -> None:
    src = tmp_path / "src"
    review = tmp_path / "review"
    scratch = tmp_path / "_scratch"
    src.mkdir()
    review.mkdir()
    scratch.mkdir()

    fp0 = workspace_progress_fingerprint(tmp_path, "src")
    assert fp0 == ()

    # Writes outside src/ or inside ignored dirs do not alter the src fingerprint.
    (review / "desktop-00.jpg").write_bytes(b"img")
    (scratch / "probe.png").write_bytes(b"tmp")
    assert workspace_progress_fingerprint(tmp_path, "src") == fp0
    assert workspace_progress_fingerprint(tmp_path) == ()

    # Writing inside src/ changes both root and src fingerprints.
    main_js = src / "main.js"
    main_js.write_text("console.log(1);\n", encoding="utf-8")
    fp1 = workspace_progress_fingerprint(tmp_path, "src")
    assert fp1 != fp0
    assert len(fp1) == 1

    # Modifying the file updates the fingerprint.
    main_js.write_text("console.log(12345);\n", encoding="utf-8")
    fp2 = workspace_progress_fingerprint(tmp_path, "src")
    assert fp2 != fp1


def test_amplifier_agent_stall_detector_trips_on_no_write_tool_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("amplifier_agent")
    from datetime import UTC, datetime

    from amplifier_agent import (
        AgentOptions,
        Event,
        SessionRecord,
        ToolCall,
        ToolCallEvent,
        ToolResolution,
        ToolResultEvent,
        TurnInput,
        TurnResult,
    )

    from setpiece.intelligence import amplifier_agent as adapter
    from setpiece.intelligence.amplifier_agent import AmplifierAgentIntelligence
    from setpiece.intelligence.schemas import AgentRequest, HostWorkspace

    src = tmp_path / "src"
    src.mkdir()
    (src / "main.js").write_text("export const x = 1;\n", encoding="utf-8")

    def _ev(seq: int, payload: Any) -> Event:
        return Event("turn-events/1", "stall-test-session", "turn-1", seq, "event", payload)

    class FakeTurn:
        def __init__(self, *, write_every: int | None = None) -> None:
            self.cancelled = False
            self.write_every = write_every

        async def cancel(self) -> None:
            self.cancelled = True

        async def events(self):
            seq = 0
            for i in range(6):
                if self.cancelled:
                    seq += 1
                    yield _ev(seq, TurnResult(state="cancelled"))
                    return
                seq += 1
                yield _ev(
                    seq,
                    ToolCallEvent(call=ToolCall(call_id=f"c{i}", name="bash", source="built-in", arguments={"cmd": "ls"})),
                )
                if self.write_every and (i + 1) % self.write_every == 0:
                    (src / "main.js").write_text(f"export const x = {i + 2};\n", encoding="utf-8")
                seq += 1
                yield _ev(
                    seq,
                    ToolResultEvent(resolution=ToolResolution(call_id=f"c{i}", outcome="completed", content="ok")),
                )
            seq += 1
            yield _ev(seq, TurnResult(state="success"))

    def _make_fake_create(write_every: int | None):
        class FakeSession:
            now = datetime.now(UTC)
            info = SessionRecord(
                "stall-test-session", "durable", "openai", "gpt-6.2-sol", working_directory=".", created_at=now, updated_at=now
            )

            async def start_turn(self, _turn_input: TurnInput) -> FakeTurn:
                return FakeTurn(write_every=write_every)

            async def close(self) -> None:
                return None

        class FakeAgent:
            async def create_session(self) -> FakeSession:
                return FakeSession()

            async def close(self) -> None:
                return None

        async def fake_create_agent(_options: AgentOptions) -> FakeAgent:
            return FakeAgent()

        return fake_create_agent

    async def _run(write_every: int | None) -> Any:
        monkeypatch.setattr(adapter, "create_agent", _make_fake_create(write_every))
        intel = AmplifierAgentIntelligence("openai/gpt-6.2-sol")
        run = await intel.start(
            AgentRequest(
                model="openai/gpt-6.2-sol",
                initial_message="fix defects",
                workspace=HostWorkspace(path=tmp_path),
                timeout_seconds=None,
                stall_tool_calls=3,
                stall_idle_seconds=None,
                progress_subpath="src",
            )
        )
        return await run.result()

    # Zero writes in src/ -> trips at 3 consecutive no-write tool calls.
    stalled = asyncio.run(_run(write_every=None))
    assert stalled.error is not None
    assert "Stall detected" in stalled.error
    assert "3 consecutive tool calls" in stalled.error

    # Writing to src/ every 2 tool calls resets the counter -> completes cleanly.
    productive = asyncio.run(_run(write_every=2))
    assert productive.error is None
