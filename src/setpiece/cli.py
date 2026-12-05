"""Command line entry point for Setpiece."""

import asyncio
from collections.abc import Callable
import io
import json
from pathlib import Path
import sys
from typing import Annotated, Any

import typer

# Typer 0.27 vendors Click, so a command that overrides Click's own hooks has to speak the vendored types.
from typer._click import Context, Parameter
from typer._coercion import bool_flag_type_descriptor
from typer.core import TyperCommand, TyperOption
from typer.models import CommandFunctionType

from setpiece import lib
from setpiece.core.skill import DISTRIBUTION
from setpiece.schemas import (
    AgentProvider,
    FormKind,
    GroundingMode,
    PregateReport,
    ReasoningEffort,
    ReviewReport,
    SetpieceError,
    StoryboardHandoff,
)


class CapabilityCommand(TyperCommand):
    """Every capability answers `-h` with the generated summary and `--help` with its skill from the library."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["add_help_option"] = False
        super().__init__(*args, **kwargs)

    def get_params(self, ctx: Context) -> list[Parameter]:
        def short(ctx: Context, param: Parameter, value: bool) -> None:
            if value and not ctx.resilient_parsing:
                typer.echo(ctx.get_help())
                ctx.exit()

        def capability_skill(ctx: Context, param: Parameter, value: bool) -> None:
            if value and not ctx.resilient_parsing:
                typer.echo(lib.skill(self.name))
                ctx.exit()

        return [
            *super().get_params(ctx),
            TyperOption(
                param_decls=["-h"],
                type_descriptor=bool_flag_type_descriptor(),
                is_flag=True,
                is_eager=True,
                expose_value=False,
                callback=short,
                help="Terse summary of this capability.",
            ),
            TyperOption(
                param_decls=["--help"],
                type_descriptor=bool_flag_type_descriptor(),
                is_flag=True,
                is_eager=True,
                expose_value=False,
                callback=capability_skill,
                help="This capability's skill, for an agent about to call it.",
            ),
        ]


class SmartToolTyper(typer.Typer):
    """A Typer whose commands are CapabilityCommand by default, so a capability added later inherits the help split."""

    def command(
        self, *args: Any, cls: type[TyperCommand] | None = None, **kwargs: Any
    ) -> Callable[[CommandFunctionType], CommandFunctionType]:
        return super().command(*args, cls=cls or CapabilityCommand, **kwargs)


app = SmartToolTyper(
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _print_skill(value: bool) -> None:
    if value:
        typer.echo(lib.skill())
        raise typer.Exit()


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"{DISTRIBUTION} {lib.version()}")
        raise typer.Exit()


def _load_brief_and_storyboard(
    brief: str,
    brief_file: Path | None,
    storyboard_path: Path | None,
) -> tuple[str, StoryboardHandoff | None]:
    resolved_brief = brief
    if brief_file is not None:
        if not brief_file.is_file():
            raise SetpieceError(
                code="brief-file-not-found",
                message=f"Brief file does not exist: {brief_file}.",
                remedy="Pass a valid path to `--brief-file` or supply `--brief` inline.",
            )
        resolved_brief = brief_file.read_text(encoding="utf-8")
    loaded_sb: StoryboardHandoff | None = None
    if storyboard_path is not None:
        if not storyboard_path.is_file():
            raise SetpieceError(
                code="storyboard-not-found",
                message=f"Storyboard file does not exist: {storyboard_path}.",
                remedy="Pass a valid JSON path to `--storyboard`.",
            )
        loaded_sb = StoryboardHandoff.model_validate(json.loads(storyboard_path.read_text(encoding="utf-8")))
    return resolved_brief, loaded_sb


@app.callback()
def cli(
    version: Annotated[
        bool,
        typer.Option("--version", "-V", is_eager=True, callback=_print_version, help="Print the version and exit."),
    ] = False,
    help: Annotated[
        bool,
        typer.Option(
            "--help", is_eager=True, callback=_print_skill, help="This tool's skill, for an agent driving it."
        ),
    ] = False,
) -> None:
    """Produces self-contained interactive Cinematic presentations and Scroll (scrollytelling) web experiences from a brief or storyboard"""


@app.command()
def manifest() -> None:
    """Print the tool's manifest as JSON. Deterministic."""
    typer.echo(lib.load_manifest().model_dump_json(indent=2))


@app.command()
def list_intelligence_models() -> None:
    """Print the models the model-backed capabilities run on, with their reasoning efforts, as JSON. Deterministic."""
    typer.echo(lib.list_intelligence_models().model_dump_json(indent=2))


@app.command()
def doctor(
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Check local deterministic prerequisites. Deterministic."""
    report = lib.doctor()
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        for check in report.checks:
            state = "OK" if check.available else ("MISSING" if check.required else "OPTIONAL")
            detail = check.version or check.path or ""
            typer.echo(f"[{state:8}] {check.name:16} {detail}")
            if not check.available and check.remedy:
                typer.echo(f"           remedy: {check.remedy}")
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def validate_assets(
    project: Annotated[Path, typer.Argument(help="Path to a Setpiece project directory or assets.json.")],
    require_complete: Annotated[
        bool, typer.Option("--require-complete", help="Fail if any required asset slot has no file on disk.")
    ] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Validate a project's assets.json manifest and files on disk. Deterministic."""
    report = lib.validate_assets(project, require_complete=require_complete)
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        status = "OK" if report.ok else "FAILED"
        typer.echo(
            f"validate-assets: {status} ({report.verified_assets}/{report.total_assets} verified, {report.locked_assets} locked)"
        )
        for issue in report.issues:
            typer.echo(f"  [{issue.severity.upper()}] {issue.asset_id}: {issue.message} {issue.remedy}")
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def build(
    project: Annotated[Path, typer.Argument(help="Path to a Setpiece project directory.")],
    output: Annotated[Path | None, typer.Option("--output", help="Output HTML file path.")] = None,
    form: Annotated[FormKind | None, typer.Option("--form", help="Form override: cinematic or scroll.")] = None,
    target_bytes: Annotated[
        int | None, typer.Option("--target-bytes", help="Optional caller-specified bundle size target in bytes.")
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Bundle a project's src/ into one offline single-file HTML artifact. Deterministic."""
    report = lib.build(project, output_path=output, form=form, target_bytes=target_bytes)
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        typer.echo(
            f"Built {report.output_path} ({report.bytes:,} bytes, form={report.form}, sha256={report.sha256[:12]})"
        )
        for note in report.advisories:
            typer.echo(f"  note: {note}", err=True)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def pregate(
    html_path: Annotated[Path, typer.Argument(help="Path to the standalone HTML deliverable.")],
    review_dir: Annotated[
        Path | None, typer.Option("--review-dir", help="Directory for contact sheets and pregate-report.json.")
    ] = None,
    form: Annotated[FormKind | None, typer.Option("--form", help="Form override: cinematic or scroll.")] = None,
    fact_sheet: Annotated[
        Path | None, typer.Option("--fact-sheet", help="Optional path to fact-sheet.md for verbatim quote checks.")
    ] = None,
    target_bytes: Annotated[
        int | None, typer.Option("--target-bytes", help="Optional caller-specified bundle size target in bytes.")
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Run deterministic GPU-Chromium pre-gate checks and build multi-lens contact sheets. Deterministic."""
    report = lib.pregate(
        html_path,
        review_dir=review_dir,
        form=form,
        fact_sheet=fact_sheet,
        target_bytes=target_bytes,
    )
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        status = "PASS" if report.ok else "FAIL"
        typer.echo(
            f"pregate [{status}] {report.form} | {report.bytes:,} bytes | det_diff={report.determinism.worst_mean_diff}/255 | review={report.artifacts.review_dir}"
        )
        for failure in report.failures:
            typer.echo(f"  FAIL: {failure}", err=True)
        for note in report.advisories:
            typer.echo(f"  NOTE: {note}", err=True)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def plan(
    project: Annotated[Path, typer.Argument(help="Directory where the Production Study is written.")],
    form: Annotated[FormKind, typer.Option("--form", help="Target form: cinematic or scroll.")],
    brief: Annotated[str, typer.Option("--brief", help="Topic or creative brief text.")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Path to a brief Markdown/text file.")] = None,
    storyboard: Annotated[
        Path | None, typer.Option("--storyboard", help="Path to a StoryboardHandoff JSON file.")
    ] = None,
    grounding: Annotated[GroundingMode, typer.Option("--grounding", help="factual, hybrid, or creative.")] = "factual",
    narration: Annotated[bool, typer.Option("--narration", help="Enable Cinematic narration + subtitles.")] = False,
    slice_beats: Annotated[int, typer.Option("--slice-beats", help="Number of beats in playable vertical slice.")] = 2,
    agent_provider: Annotated[AgentProvider | None, typer.Option("--agent-provider", help="Agent provider.")] = None,
    model: Annotated[str | None, typer.Option("--model", help="Model ID as <provider>/<model>.")] = None,
    review_model: Annotated[
        str | None, typer.Option("--review-model", help="Optional independent review model.")
    ] = None,
    reasoning_effort: Annotated[
        ReasoningEffort | None, typer.Option("--reasoning-effort", help="Reasoning effort.")
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Produce a Gate 0-2 Production Study with playable vertical slice. Model-backed."""
    resolved_brief, loaded_sb = _load_brief_and_storyboard(brief, brief_file, storyboard)
    report = asyncio.run(
        lib.plan(
            project_dir=project,
            form=form,
            brief=resolved_brief,
            storyboard=loaded_sb,
            grounding=grounding,
            narration=narration,
            slice_beats=slice_beats,
            agent_provider=agent_provider,
            model=model,
            review_model=review_model,
            reasoning_effort=reasoning_effort,
        )
    )
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        typer.echo(f"plan [{report.status}] {report.project_dir} (riskiest={report.riskiest_beat})")
        if report.study_html_path:
            typer.echo(f"  study: {report.study_html_path}")
        if report.awaiting_asset_ids:
            typer.echo(f"  awaiting assets: {', '.join(report.awaiting_asset_ids)}")
        typer.echo(f"  next: {report.next_step}")


@app.command()
def review(
    html_path: Annotated[Path, typer.Argument(help="Path to the standalone HTML deliverable.")],
    review_dir: Annotated[
        Path | None, typer.Option("--review-dir", help="Directory holding pregate artifacts.")
    ] = None,
    project: Annotated[
        Path | None, typer.Option("--project", help="Project directory with treatment/fact-sheet.")
    ] = None,
    agent_provider: Annotated[AgentProvider | None, typer.Option("--agent-provider", help="Agent provider.")] = None,
    model: Annotated[str | None, typer.Option("--model", help="Model ID as <provider>/<model>.")] = None,
    review_model: Annotated[
        str | None, typer.Option("--review-model", help="Optional independent review model.")
    ] = None,
    reasoning_effort: Annotated[
        ReasoningEffort | None, typer.Option("--reasoning-effort", help="Reasoning effort.")
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Run independent multi-lens director vision review. Model-backed."""
    rdir = (review_dir or (html_path.resolve().parent / "review")).resolve()
    pregate_json = rdir / "pregate-report.json"
    if pregate_json.is_file():
        pre_rep = PregateReport.model_validate(json.loads(pregate_json.read_text(encoding="utf-8")))
    else:
        pre_rep = lib.pregate(html_path, review_dir=rdir)
    report = asyncio.run(
        lib.review(
            pregate_report=pre_rep,
            project_dir=project or html_path.resolve().parent,
            agent_provider=agent_provider,
            model=model,
            review_model=review_model,
            reasoning_effort=reasoning_effort,
        )
    )
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        typer.echo(f"review ({report.review_model}): {len(report.defects)} defect(s)")
        for d in report.defects:
            typer.echo(f"  #{d.rank} [{d.severity.upper()}] {d.passage} ({d.frame_ref}): {d.flaw}")


@app.command()
def revise(
    project: Annotated[Path, typer.Argument(help="Path to the Setpiece project directory.")],
    deliverable: Annotated[Path, typer.Argument(help="Path to the built HTML deliverable.")],
    review_json: Annotated[Path | None, typer.Option("--review-json", help="Path to saved ReviewReport JSON.")] = None,
    form: Annotated[FormKind | None, typer.Option("--form", help="Optional form override.")] = None,
    target_bytes: Annotated[int | None, typer.Option("--target-bytes", help="Optional target size in bytes.")] = None,
    agent_provider: Annotated[AgentProvider | None, typer.Option("--agent-provider", help="Agent provider.")] = None,
    model: Annotated[str | None, typer.Option("--model", help="Model ID as <provider>/<model>.")] = None,
    review_model: Annotated[
        str | None, typer.Option("--review-model", help="Optional independent review model.")
    ] = None,
    reasoning_effort: Annotated[
        ReasoningEffort | None, typer.Option("--reasoning-effort", help="Reasoning effort.")
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Execute one targeted director polish pass. Model-backed."""
    if review_json is not None and review_json.is_file():
        prev_review = ReviewReport.model_validate(json.loads(review_json.read_text(encoding="utf-8")))
    else:
        pre_rep = lib.pregate(deliverable, review_dir=project.resolve() / "review", form=form)
        prev_review = asyncio.run(
            lib.review(
                pregate_report=pre_rep,
                project_dir=project,
                agent_provider=agent_provider,
                model=model,
                review_model=review_model,
                reasoning_effort=reasoning_effort,
            )
        )
    report = asyncio.run(
        lib.revise(
            project_dir=project,
            deliverable_path=deliverable,
            previous_review=prev_review,
            form=form,
            target_bytes=target_bytes,
            agent_provider=agent_provider,
            model=model,
            review_model=review_model,
            reasoning_effort=reasoning_effort,
        )
    )
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        typer.echo(
            f"revise: {report.deliverable_path} | remaining={len(report.remaining_defects)} | plateau={report.plateau_detected}"
        )


@app.command()
def realize(
    project: Annotated[Path, typer.Argument(help="Path to the Setpiece project directory.")],
    form: Annotated[FormKind | None, typer.Option("--form", help="cinematic or scroll (required if direct).")] = None,
    brief: Annotated[str, typer.Option("--brief", help="Topic or creative brief for direct one-shot.")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Path to a brief Markdown/text file.")] = None,
    storyboard: Annotated[
        Path | None, typer.Option("--storyboard", help="Path to a StoryboardHandoff JSON file.")
    ] = None,
    grounding: Annotated[GroundingMode, typer.Option("--grounding", help="factual, hybrid, or creative.")] = "factual",
    narration: Annotated[bool, typer.Option("--narration", help="Enable Cinematic narration + subtitles.")] = False,
    output: Annotated[Path | None, typer.Option("--output", help="Output HTML file path.")] = None,
    target_bytes: Annotated[int | None, typer.Option("--target-bytes", help="Optional target size in bytes.")] = None,
    max_revisions: Annotated[int, typer.Option("--max-revisions", help="Maximum director polish passes.")] = 1,
    approved_study: Annotated[
        bool, typer.Option("--approved-study", help="Mark existing Production Study as human-approved.")
    ] = False,
    agent_provider: Annotated[AgentProvider | None, typer.Option("--agent-provider", help="Agent provider.")] = None,
    model: Annotated[str | None, typer.Option("--model", help="Model ID as <provider>/<model>.")] = None,
    review_model: Annotated[
        str | None, typer.Option("--review-model", help="Optional independent review model.")
    ] = None,
    reasoning_effort: Annotated[
        ReasoningEffort | None, typer.Option("--reasoning-effort", help="Reasoning effort.")
    ] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Print the report as JSON.")] = False,
) -> None:
    """Realize a complete self-contained Cinematic or Scroll HTML deliverable. Model-backed."""
    resolved_brief, loaded_sb = _load_brief_and_storyboard(brief, brief_file, storyboard)
    report = asyncio.run(
        lib.realize(
            project_dir=project,
            form=form,
            brief=resolved_brief,
            storyboard=loaded_sb,
            grounding=grounding,
            narration=narration,
            output_path=output,
            target_bytes=target_bytes,
            max_revisions=max_revisions,
            human_approved_study=approved_study,
            agent_provider=agent_provider,
            model=model,
            review_model=review_model,
            reasoning_effort=reasoning_effort,
        )
    )
    if json_output:
        typer.echo(report.model_dump_json(indent=2))
    else:
        typer.echo(
            f"realize [{report.form}] {report.deliverable_path} ({report.bytes:,} bytes, revisions={report.revisions_run}, approval={report.study_approval})"
        )


def main() -> int:
    # A Windows console or pipe defaults to a legacy code page, which cannot encode much of what a tool prints.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")
    try:
        app()
    except SetpieceError as error:
        typer.echo(error, err=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
