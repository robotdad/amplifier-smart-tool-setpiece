"""Command line entry point for Setpiece."""

from collections.abc import Callable
import io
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
from setpiece.schemas import FormKind, SetpieceError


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
    # `-h` is the terse summary and `--help` is the skill, at both scopes. On the root, the callback's parameter
    # claims `--help` and Click drops a help option name a parameter already took, which leaves the generated
    # summary on `-h`; on a capability, CapabilityCommand splits the two itself.
    context_settings={"help_option_names": ["-h", "--help"]},
)


def _print_skill(value: bool) -> None:
    """Answer the root `--help` with the skill the library composes, leaving `-h` to Typer."""
    if value:
        typer.echo(lib.skill())
        raise typer.Exit()


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"{DISTRIBUTION} {lib.version()}")
        raise typer.Exit()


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
