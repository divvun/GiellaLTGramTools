"""Check that the installed divvun-runtime is recent enough."""

import re
import subprocess
from datetime import date

MINIMUM_RUNTIME_DATE = date(2026, 12, 14)

VERSION_DATE_RE = re.compile(r"\((\d{4}-\d{2}-\d{2})\b")


class RuntimeVersionError(Exception):
    """Raised when divvun-runtime is missing or too old."""


def parse_runtime_date(version_output: str) -> date:
    """Extract the build date from `divvun-runtime --version` output.

    Example input: `Divvun Runtime v0.4.0 (2026-12-14, d5ee8bc)`
    """
    match = VERSION_DATE_RE.search(version_output)
    if match is None:
        raise RuntimeVersionError(
            f"Could not find a date in divvun-runtime version: {version_output.strip()}"
        )
    return date.fromisoformat(match.group(1))


def check_runtime_version(minimum: date = MINIMUM_RUNTIME_DATE) -> None:
    """Raise RuntimeVersionError if divvun-runtime is missing or older than minimum."""
    try:
        result = subprocess.run(
            ["divvun-runtime", "--version"],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError as error:
        raise RuntimeVersionError("divvun-runtime is not installed") from error
    except subprocess.CalledProcessError as error:
        raise RuntimeVersionError(
            f"divvun-runtime --version failed: {error.stderr.strip()}"
        ) from error

    runtime_date = parse_runtime_date(result.stdout)
    if runtime_date < minimum:
        raise RuntimeVersionError(
            f"divvun-runtime is too old: {result.stdout.strip()}\n"
            f"Need a version built on {minimum.isoformat()} or later. "
            "Upgrade divvun-runtime, or use --no-runtime to use divvun-checker."
        )
