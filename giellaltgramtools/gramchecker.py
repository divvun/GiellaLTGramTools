# -*- coding:utf-8 -*-

# Copyright © 2020-2026 UiT The Arctic University of Norway
# License: GPL3  # noqa: ERA001
# Author: Børre Gaup <borre.gaup@uit.no>
import multiprocessing
import subprocess
import sys
from functools import partial
from typing import Iterable, Iterator

from giellaltgramtools.errordata import ErrorData
from giellaltgramtools.grammar_error_annotated_sentence import (
    GrammarErrorAnnotatedSentence,
    divvun_checker_to_grammar_error_annotated_sentences,
    from_test_sentence,
)
from giellaltgramtools.runtime_parser import (
    runtime_to_grammar_error_annotated_sentences,
)
from giellaltgramtools.testdata import TestData


class GrammarCheckerCommandError(Exception):
    """Exception for grammar checker command failures.

    This exception is intentionally simple so it can be sent safely from
    multiprocessing worker processes back to the parent process.
    """

    def __init__(self, command: str, returncode: int, stderr: str):
        self.command = command
        self.returncode = returncode
        self.stderr = stderr
        # Keep the original constructor args in Exception.args so the
        # exception can be serialized/deserialized across multiprocessing.
        super().__init__(command, returncode, stderr)

    def __str__(self) -> str:
        return (
            f"Error running command: {self.command}\n"
            f"Return code: {self.returncode}\n"
            f"Stderr: {self.stderr}"
        )


def check_paragraphs(
    command: str, paragraphs: list[str]
) -> list[GrammarErrorAnnotatedSentence]:
    """Check grammar of paragraphs.

    Args:
        command: Command to run (divvun-checker or divvun-runtime)
        paragraphs: Lines split by newlines.
            The grammarchecker checks each line separately.
    Returns:
        str: String version of grammarchecker output in divvun-checker format.
    """
    result = subprocess.run(
        command.split(),
        input="\n".join(paragraphs).encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise GrammarCheckerCommandError(
            command=command,
            returncode=result.returncode,
            stderr=result.stderr.decode("utf-8"),
        )
    output = result.stdout.decode("utf-8")
    # If using divvun-runtime, convert output to divvun-checker format
    return (
        runtime_to_grammar_error_annotated_sentences(output)
        if "divvun-runtime" in command
        else divvun_checker_to_grammar_error_annotated_sentences(output)
    )


def split_evenly(lst: list[str], parts: int) -> Iterator[list[str]]:
    """Split lst into at most `parts` consecutive chunks of nearly equal size.

    Chunk sizes differ by at most one, and no chunk is empty.
    """
    parts = max(1, min(parts, len(lst)))
    size, remainder = divmod(len(lst), parts)
    start = 0
    for index in range(parts):
        end = start + size + (1 if index < remainder else 0)
        if end > start:
            yield lst[start:end]
        start = end


def check_paragraphs_in_parallel(
    command: str, paragraphs: list[str], num_processes: int | None = None
) -> list[GrammarErrorAnnotatedSentence]:
    """Check grammar of paragraphs in parallel.

    Args:
        command: Command to run (divvun-checker or divvun-runtime)
        paragraphs: List of paragraphs.
        num_processes: Number of processes to use.
            If None, uses all CPU cores but one.
    Returns:
        str: String version of grammarchecker outputs in divvun-checker format.
    """
    if not paragraphs:
        return []

    with_command = partial(check_paragraphs, command)
    num_processes = num_processes or max(1, multiprocessing.cpu_count() - 1)
    # One chunk per process, so each process starts the checker only once.
    chunked_data = list(split_evenly(paragraphs, num_processes))
    num_processes = len(chunked_data)

    with multiprocessing.Pool(processes=num_processes) as pool:
        grammar_chunks = pool.map(with_command, chunked_data)

    return [item for sublist in grammar_chunks for item in sublist]


class GramCheckerSentenceError(Exception):
    """Exception for errors in grammar checker sentence processing."""

    pass


class GramChecker:
    def __init__(
        self,
        checker_command: str,
        ignore_typos: bool = False,
        num_processes: int | None = None,
    ):
        self.ignore_typos = ignore_typos
        self.num_processes = num_processes
        self.checker = checker_command

    def remove_foreign(
        self,
        marked_errors: tuple[ErrorData, ...],
        found_errors: tuple[ErrorData, ...],
    ) -> tuple[tuple[ErrorData, ...], tuple[ErrorData, ...]]:
        """Remove foreign language error elements."""
        foreign_ranges = [
            (marked_error.start, marked_error.end)
            for marked_error in marked_errors
            if marked_error.error_type == "errorlang"
        ]
        return (
            tuple(
                marked_error
                for marked_error in marked_errors
                if marked_error.error_type != "errorlang"
            ),
            tuple(
                found_error
                for found_error in found_errors
                if not any(
                    foreign_range[0] <= found_error.start < foreign_range[1]
                    and found_error.end <= foreign_range[1]
                    for foreign_range in foreign_ranges
                )
            ),
        )

    def remove_typo(
        self,
        marked_errors: tuple[ErrorData, ...],
        found_errors: tuple[ErrorData, ...],
    ) -> tuple[tuple[ErrorData, ...], tuple[ErrorData, ...]]:
        """Remove typos from test material."""
        return (
            tuple(
                marked_error
                for marked_error in marked_errors
                if marked_error.error_type != "errorort"
            ),
            tuple(
                found_error
                for found_error in found_errors
                if found_error.error_type != "typo"
            ),
        )

    def clean_data(
        self,
        sentence: str,
        expected_errors: tuple[ErrorData, ...],
        gramcheck_errors: tuple[ErrorData, ...],
        filename: str,
    ) -> TestData:
        """Extract data for reporting from a paragraph."""
        expected_errors, gramcheck_errors = self.remove_foreign(
            expected_errors, gramcheck_errors
        )
        if self.ignore_typos:
            expected_errors, gramcheck_errors = self.remove_typo(
                expected_errors, gramcheck_errors
            )

        return TestData(
            uncorrected=sentence,
            expected_errors=expected_errors,
            gramcheck_errors=gramcheck_errors,
            filename=filename,
        )

    def make_error_datas(self, tests: list[str]) -> list[GrammarErrorAnnotatedSentence]:
        """Make GrammarErrorAnnotatedSentence from the test sentences."""
        invalid_tests: dict[int, str] = {}
        valid_tests: list[GrammarErrorAnnotatedSentence] = []
        for index, text in enumerate(tests):
            if text.strip():
                try:
                    valid_tests.append(from_test_sentence(text))
                except ValueError:
                    invalid_tests[index + 1] = text
        if invalid_tests:
            error_messages = "\n".join(
                f"  Line {line}: {test}" for line, test in invalid_tests.items()
            )
            raise GramCheckerSentenceError(
                "Error: The following test sentences have invalid markup:\n"
                f"{error_messages}",
                "Please fix the markup and try again.",
            )
        return valid_tests

    def make_test_results(self, tests: list[str], filename: str) -> Iterable[TestData]:
        return self.make_test_results_for_files({filename: tests})

    def make_test_results_for_files(
        self, tests_by_file: dict[str, list[str]]
    ) -> Iterable[TestData]:
        """Check the tests from several files in one go.

        Args:
            tests_by_file: Test sentences keyed by the file they come from.
        Returns:
            Test results in the same order as the tests, each tagged with
            the file it comes from.
        """
        error_datas: list[GrammarErrorAnnotatedSentence] = []
        filenames: list[str] = []
        for filename, tests in tests_by_file.items():
            try:
                file_error_datas = self.make_error_datas(tests)
            except GramCheckerSentenceError as error:
                print(f"Error in {filename}:", file=sys.stderr)
                for message in error.args:
                    print(message, file=sys.stderr)
                raise SystemExit() from error
            error_datas.extend(file_error_datas)
            filenames.extend([filename] * len(file_error_datas))

        grammar_datas = check_paragraphs_in_parallel(
            self.checker,
            [error_data.sentence for error_data in error_datas],
            num_processes=self.num_processes,
        )

        for error_data, grammar_data, filename in zip(
            error_datas, grammar_datas, filenames, strict=True
        ):
            if error_data.sentence != grammar_data.sentence:
                raise GramCheckerSentenceError(
                    "ERROR: GramDivvun has changed test sentences.\n"
                    f"In {filename}:\n"
                    f"'{error_data.sentence}' -> Input to GramDivvun\n"
                    f"'{grammar_data.sentence}' -> Output from GramDivvun\n",
                    "Tip: Check the test sentences using the grammar checker modes.",
                )

        return (
            self.clean_data(
                sentence=error_data.sentence,
                expected_errors=error_data.errors,
                gramcheck_errors=grammar_data.errors,
                filename=filename,
            )
            for error_data, grammar_data, filename in zip(
                error_datas, grammar_datas, filenames, strict=True
            )
        )
