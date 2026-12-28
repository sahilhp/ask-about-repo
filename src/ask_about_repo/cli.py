from pathlib import Path
from typing import Annotated

import typer

from .core import LookupFailure, lookup
from .records import CheckoutError, RecordError

app = typer.Typer(add_completion=False)


@app.command()
def ask(
    topic: Annotated[str, typer.Argument(help="Decision topic to look up.")],
) -> None:
    """Look up a decision recorded in the current Git checkout."""
    try:
        record = lookup(topic, Path.cwd())
    except (CheckoutError, LookupFailure, RecordError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc

    typer.echo(f"Decision: {record.decision}")
    typer.echo(f"Effective date: {record.effective_date.isoformat()}")
    typer.echo(f"Reason: {record.reason or 'Reason not recorded'}")
    typer.echo(f"Source: {record.source.as_posix()}")


def main() -> None:
    app()
