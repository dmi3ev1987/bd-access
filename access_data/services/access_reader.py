"""Thin wrapper around the `mdbtools` command line utilities.

`mdbtools` can read ACCDB files on Linux without an ODBC driver and without
the Access user/password that is stored in settings. If the ACCDB itself is
encrypted with a database password, it must first be exported from Access to
an unencrypted file.
"""

from __future__ import annotations

import csv
import io
import os
from pathlib import Path
import shutil
import subprocess

from django.conf import settings


class MdbToolsError(RuntimeError):
    """Raised when mdbtools is missing or cannot read the Access file."""


def _run_tool(tool_name: str, args: list[str]) -> str:
    executable = _resolve_tool(tool_name)
    env = os.environ.copy()
    library_dir = getattr(settings, "MDBTOOLS_LIBRARY_DIR", "")
    if library_dir:
        existing = env.get("LD_LIBRARY_PATH", "")
        env["LD_LIBRARY_PATH"] = ":".join(filter(None, [str(library_dir), existing]))

    result = subprocess.run(
        [str(executable), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        raise MdbToolsError(f"{tool_name} failed: {detail or f'exit code {result.returncode}'}")
    return result.stdout


def _resolve_tool(tool_name: str) -> Path:
    configured_dir = getattr(settings, "MDBTOOLS_BIN_DIR", "")
    if configured_dir:
        candidate = Path(configured_dir) / tool_name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate

    executable = shutil.which(tool_name)
    if executable:
        return Path(executable)

    raise MdbToolsError(
        f"Не найдена утилита {tool_name}. Установите mdbtools: "
        "sudo apt-get install mdbtools (или задайте MDBTOOLS_BIN_DIR в .env)."
    )


def list_tables(source: Path) -> list[str]:
    """Return user table names from the ACCDB file."""
    output = _run_tool("mdb-tables", ["-1", str(source)])
    return [line.strip() for line in output.splitlines() if line.strip()]


def export_table(source: Path, table: str) -> tuple[list[str], list[dict[str, str]]]:
    """Export one Access table to in-memory CSV and return headers and rows."""
    output = _run_tool(
        "mdb-export",
        [
            "-D",
            "%Y-%m-%d",
            "-T",
            "%Y-%m-%d %H:%M:%S",
            "-0",
            "",
            str(source),
            table,
        ],
    )

    reader = csv.DictReader(io.StringIO(output, newline=""))
    headers = [name.lstrip("\ufeff") for name in (reader.fieldnames or []) if name]
    if not headers:
        raise MdbToolsError(f"Таблица «{table}» не содержит столбцов")

    rows: list[dict[str, str]] = []
    for raw_row in reader:
        row = {str(key): ("" if value is None else str(value)) for key, value in raw_row.items() if key}
        if any(str(value).strip() for value in row.values()):
            rows.append(row)
    return headers, rows
