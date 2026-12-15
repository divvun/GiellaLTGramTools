# -*- coding: utf-8 -*-
#
#   This program is free software: you can redistribute it and/or modify
#   it under the terms of the GNU General Public License as published by
#   the Free Software Foundation, either version 3 of the License, or
#   (at your option) any later version.
#
#   This program is distributed in the hope that it will be useful,
#   but WITHOUT ANY WARRANTY; without even the implied warranty of
#   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#   GNU General Public License for more details.
#
#   You should have received a copy of the GNU General Public License
#   along with this file. If not, see <http://www.gnu.org/licenses/>.
#
#   Copyright © 2024-2026 The University of Tromsø
#   http://giellatekno.uit.no & http://divvun.no
#
"""GiellaLT tools for grammarchecker needs."""

import multiprocessing
import os
import sys
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from subprocess import CalledProcessError

import click
import yaml as yaml_parser

from giellaltgramtools.asr_gramcheck import asr_output_checker
from giellaltgramtools.candidates import create_yaml_candidates
from giellaltgramtools.check_all_gramtest import CheckAllGramTest
from giellaltgramtools.corpus_gramtest import CorpusGramTest
from giellaltgramtools.count_tests import report_test_counts
from giellaltgramtools.gramchecker import GrammarCheckerCommandError
from giellaltgramtools.make_grammarchecker_zip import make_archive
from giellaltgramtools.runtime_version import RuntimeVersionError, check_runtime_version
from giellaltgramtools.yaml_gramchecker import GramCheckerSentenceError
from giellaltgramtools.yaml_gramtest import YamlDuplicateError, YamlGramTest
from giellaltgramtools.yaml_test_file import YamlTestFileError

CPU_CHOICES = ["single", "half", "three-quarters", "full"]


def cpu_profile_to_processes(cpu_profile: str) -> int:
    total_cpus = multiprocessing.cpu_count()
    if cpu_profile == "single":
        return 1
    if cpu_profile == "half":
        return max(1, total_cpus // 2)
    if cpu_profile == "three-quarters":
        return max(1, (total_cpus * 3) // 4)
    # Leave one core free so the machine stays responsive.
    return max(1, total_cpus - 1)


def ensure_runtime_version() -> None:
    """Exit with an error if divvun-runtime is missing or too old."""
    try:
        check_runtime_version()
    except RuntimeVersionError as error:
        print(error, file=sys.stderr)
        sys.exit(1)


@click.group()
@click.version_option()
@click.pass_context
def main(ctx: click.Context):
    """Tool for working with GiellaLT grammars."""
    pass


@main.group()
@click.option("-c", "--colour", is_flag=True, help="Colours the output")
@click.option(
    "-p",
    "--hide-passes",
    help="Suppresses passes to make finding fails easier",
    is_flag=True,
)
@click.option(
    "-s",
    "--spec",
    help="""Path to the pipespec.xml spec, .zcheck file, .drb bundle, or .ts pipeline. 
    Necessary argument for the xml command, useful for the yaml command when doing out 
    of tree builds.""",
    type=click.Path(exists=True),
)
@click.option(
    "-V",
    "--variant",
    help="""Which variant should be used.""",
)
@click.option(
    "--no-runtime",
    is_flag=True,
    help="Use divvun-checker instead of divvun-runtime (the default)",
)
@click.option(
    "--cpus",
    default="full",
    type=click.Choice(CPU_CHOICES),
    show_default=True,
    help="How many CPU cores to use: single, half, three-quarters, "
    "or full (all but one)",
)
@click.pass_context
def test(  # noqa: PLR0913
    ctx: click.Context,
    colour: bool,
    hide_passes: bool,
    spec: str,
    variant: str,
    no_runtime: bool,
    cpus: str,
):
    """Test the grammars."""
    ctx.ensure_object(dict)
    ctx.obj = {
        "colour": colour,
        "hide_passes": hide_passes,
        "spec": spec,
        "variant": variant,
        "use_runtime": not no_runtime,
        "cpus": cpus,
        "num_processes": cpu_profile_to_processes(cpus),
    }
    if not no_runtime:
        ensure_runtime_version()


@test.command()
@click.argument("yaml_file", type=click.Path(exists=True))
@click.option(
    "-q",
    "--silent",
    help="Hide all output; exit code only",
    is_flag=True,
)
@click.option(
    "-o",
    "--output",
    default="normal",
    type=click.Choice(["normal", "final"]),
    help="Output style for the results",
)
@click.option(
    "--move-tests",
    is_flag=True,
    help="Move passing tests from FAIL files to PASS files",
)
@click.option(
    "--remove-dupes",
    is_flag=True,
    help="Remove duplicate tests from test files",
)
@click.pass_context
def yaml(  # noqa: PLR0913
    ctx: click.Context,
    silent: bool,
    output: str,
    move_tests: bool,
    remove_dupes: bool,
    yaml_file: str,
):
    """Test a YAML file."""
    ctx.ensure_object(dict)
    ctx.obj["output"] = "silent" if silent else output
    ctx.obj["move_tests"] = move_tests
    ctx.obj["remove_dupes"] = remove_dupes
    try:
        tester = YamlGramTest(ctx, Path(yaml_file))
        ret = tester.run()
        sys.stdout.write(str(tester))
        sys.exit(ret)
    except (
        GramCheckerSentenceError,
        YamlTestFileError,
        YamlDuplicateError,
        GrammarCheckerCommandError,
    ) as error:
        print(
            f"{error}",
            file=sys.stderr,
        )
        sys.exit(99)
    except KeyboardInterrupt:
        sys.exit(130)


@test.command()
@click.argument("targets", type=click.Path(exists=True), nargs=-1)
@click.option(
    "-t",
    "--count_typos",
    help="Also count typos as errors",
    default=True,
    is_flag=True,
)
@click.pass_context
def xml(ctx: click.Context, count_typos: bool, targets: list[str]):
    """Test XML files."""
    try:
        tester = CorpusGramTest(ctx, count_typos, targets)
        ret = tester.run()
        sys.stdout.write(str(tester))
        sys.exit(ret)
    except KeyboardInterrupt:
        sys.exit(130)
    except (GrammarCheckerCommandError, GramCheckerSentenceError) as error:
        print(
            str(error),
            file=sys.stderr,
        )
        sys.exit(1)


@main.command()
@click.argument("pipe_spec", type=click.Path(exists=True))
@click.argument("archive_name", type=click.Path())
def build_archive(pipe_spec: str, archive_name: str):
    """Build the grammar archive."""
    make_archive(pipe_spec, archive_name)


@main.command()
@click.argument("test_directory", type=click.Path(exists=True))
def count_tests(test_directory: str):
    """Count the number of PASS and FAIL tests in a given directory."""
    report_test_counts(test_directory)


def is_yaml_file_valid(file_path: Path) -> bool:
    try:
        yaml_parser.safe_load(file_path.read_text())
        return True
    except yaml_parser.YAMLError:
        return False


def run_grammar_test(
    ctx: click.Context, test_file: str, move_tests: bool = False
) -> None:
    ctx.obj["move_tests"] = move_tests
    try:
        tester = YamlGramTest(ctx, Path(test_file))
        ret = tester.run()
        sys.stdout.write(str(tester))
        if ret and not move_tests:
            sys.exit(ret)
    except (
        GramCheckerSentenceError,
        YamlTestFileError,
        YamlDuplicateError,
        GrammarCheckerCommandError,
    ) as error:
        if move_tests:
            return
        print(str(error), file=sys.stderr)
        sys.exit(99)
    except KeyboardInterrupt:
        sys.exit(130)


def check_pass_files(ctx: click.Context, pass_files: list[Path]) -> None:
    """Check the tests from all PASS files in one go.

    Report the tests that fail, and exit if any did.
    """
    try:
        tester = CheckAllGramTest(
            [pass_file.absolute() for pass_file in pass_files],
            num_processes=ctx.obj["num_processes"],
        )
        print(
            f"Checking {tester.number_of_tests} tests from "
            f"{len(pass_files)} PASS files."
        )
        ret = tester.run()
        sys.stdout.write(str(tester))
    except (
        GramCheckerSentenceError,
        YamlTestFileError,
        YamlDuplicateError,
        GrammarCheckerCommandError,
    ) as error:
        message = (
            "\n".join(str(arg) for arg in error.args)
            if isinstance(error, GramCheckerSentenceError)
            else str(error)
        )
        print(message, file=sys.stderr)
        sys.exit(99)
    except KeyboardInterrupt:
        sys.exit(130)

    if ret:
        sys.exit(ret)


@main.command("check-all")
@click.argument("language_code")
@click.option(
    "--continue-after",
    type=str,
    default=None,
    help="Continue from a specific test file.",
)
@click.option(
    "--check-only",
    is_flag=True,
    help="Run PASS tests only; do not move tests or write a test report.",
)
@click.pass_context
def check_all(  # noqa: C901
    ctx: click.Context,
    language_code: str,
    continue_after: str,
    check_only: bool,
):
    """Run all grammar-checker test files for a language."""
    ctx.ensure_object(dict)
    ctx.obj = {
        "colour": True,
        "hide_passes": True,
        "spec": None,
        "variant": None,
        "use_runtime": True,
        "cpus": "full",
        "num_processes": cpu_profile_to_processes("full"),
        "output": "normal",
        "move_tests": False,
        "remove_dupes": False,
    }
    ensure_runtime_version()

    gtlangs = os.getenv("GTLANGS")
    if gtlangs is None:
        print("GTLANGS environment variable is not set.")
        sys.exit(1)

    test_directory = Path(gtlangs).joinpath(
        f"lang-{language_code}/tools/grammarcheckers/tests"
    )
    all_files = sorted(test_directory.glob("*.yaml"))
    failing_files = [
        file_path for file_path in all_files if not is_yaml_file_valid(file_path)
    ]
    if failing_files:
        print("The following test files are invalid YAML:")
        for file_path in failing_files:
            print(f" - {file_path}")
        sys.exit(1)

    pass_files = sorted(test_directory.glob("*PASS.yaml"))
    total_tests = len(pass_files)
    if not pass_files:
        print(
            f"No PASS test files found for language '{language_code}'",
            file=sys.stderr,
        )
        sys.exit(1)

    continue_index = -1
    if continue_after:
        try:
            continue_index = next(
                index
                for index, file_path in enumerate(pass_files)
                if file_path.name == continue_after
            )
            pass_files = pass_files[continue_index + 1 :]
            if pass_files:
                print(f"Starting at {continue_index + 2} of {total_tests} tests.")
            else:
                print(f"No PASS tests remaining after {continue_after}.")
        except StopIteration:
            print(f"File '{continue_after}' not found in the list of test files.")
            sys.exit(1)

    check_pass_files(ctx, pass_files)

    if check_only:
        return

    fail_files = sorted(test_directory.glob("*-FAIL.yaml"))
    for index, test_file in enumerate(fail_files, start=1):
        print(f"{index}/{len(fail_files)} Moving {test_file}")
        run_grammar_test(ctx, test_file.absolute().as_posix(), move_tests=True)

    test_report = StringIO()
    with redirect_stdout(test_report):
        report_test_counts(test_directory.as_posix())
    test_directory.joinpath("test_report.json").write_text(test_report.getvalue())


@main.command()
@click.argument("archive_path", type=click.Path(exists=True))
@click.option(
    "--candidate_prefix",
    type=str,
    default=date.today().strftime("%Y-%m-%d"),
    help="Prefix for the candidates file (default: today's date in YYYY-mm-dd)",
)
@click.option(
    "--cpus",
    default="full",
    type=click.Choice(CPU_CHOICES),
    show_default=True,
    help="How many CPU cores to use: single, half, three-quarters, "
    "or full (all but one)",
)
def create_candidates(
    archive_path: str,
    candidate_prefix: str,
    cpus: str,
):
    """Create candidate files for testing from stdin input only."""
    try:
        create_yaml_candidates(
            candidate_prefix,
            Path(archive_path),
            num_processes=cpu_profile_to_processes(cpus),
        )
    except (FileNotFoundError, CalledProcessError, GrammarCheckerCommandError) as error:
        print(
            f"Error creating candidates: {error}",
            file=sys.stderr,
        )
        sys.exit(1)


@main.command()
@click.argument("archive_path", type=click.Path(exists=True))
@click.argument("asr_file", type=click.Path(exists=True))
@click.option(
    "--cpus",
    default="full",
    type=click.Choice(CPU_CHOICES),
    show_default=True,
    help="How many CPU cores to use: single, half, three-quarters, "
    "or full (all but one)",
)
def gramcheck_asr_output(
    archive_path: str,
    asr_file: str,
    cpus: str,
):
    """Check ASR output against the grammar archive."""
    try:
        asr_output_checker(
            Path(asr_file),
            Path(archive_path),
            num_processes=cpu_profile_to_processes(cpus),
        )
    except (FileNotFoundError, CalledProcessError, GrammarCheckerCommandError) as error:
        print(
            f"Error checking ASR output: {error}",
            file=sys.stderr,
        )
        sys.exit(1)
