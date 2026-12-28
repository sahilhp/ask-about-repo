from pathlib import Path
from typing import Annotated

import typer

from .core import LookupFailure, lookup
from .records import CheckoutError, parse_iso_date

app = typer.Typer(add_completion=False)


@app.command()
def ask(
    topic: Annotated[str, typer.Argument(help="Decision topic to look up.")],
    as_of: Annotated[
        str | None,
        typer.Option(help="Date to look up in YYYY-MM-DD format (defaults to today)."),
    ] = None,
) -> None:
    """Look up a decision recorded in the current Git checkout."""
    try:
        query_date = parse_iso_date(as_of) if as_of is not None else None
    except ValueError as exc:
        raise typer.BadParameter(
            "Use a valid calendar date in YYYY-MM-DD format.", param_hint="--as-of"
        ) from exc

    try:
        record = lookup(topic, Path.cwd(), query_date)
    except (CheckoutError, LookupFailure) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc

    typer.echo(f"Decision: {record.decision}")
    typer.echo(f"Effective date: {record.effective_date.isoformat()}")
    typer.echo(f"Reason: {record.reason or 'Reason not recorded'}")
    typer.echo(f"Source: {record.source.as_posix()}")


def main() -> None:
    app()
