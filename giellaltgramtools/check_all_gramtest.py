"""Check the tests from many YAML test files in one go."""

from collections import defaultdict
from pathlib import Path
from typing import Iterable

from giellaltgramtools.command_builder import to_runtime
from giellaltgramtools.gramchecker import GramChecker
from giellaltgramtools.gramtest import GramTest
from giellaltgramtools.normaloutput import NormalOutput
from giellaltgramtools.testdata import TestData
from giellaltgramtools.yaml_config import YamlConfig
from giellaltgramtools.yaml_gramtest import YamlDuplicateError, has_dupes
from giellaltgramtools.yaml_test_file import load_yaml_file


class CheckAllGramTest(GramTest):
    """Send the tests from all the given files to the grammar checker at once.

    Tests that share spec and variant are checked together. Each result
    keeps the name of the file its test comes from, so failures can be
    traced back to their file.
    """

    def __init__(self, test_files: list[Path], num_processes: int | None) -> None:
        super().__init__()
        self.config = YamlConfig(output=NormalOutput(), hide_passes=True)
        self.num_processes = num_processes
        self.tests_by_checker: dict[tuple[Path, str], dict[str, list[str]]] = (
            defaultdict(dict)
        )
        for test_file in test_files:
            yaml_content = load_yaml_file(test_file)
            if has_dupes(yaml_content.tests):
                raise YamlDuplicateError(
                    f"Error: Duplicate tests found in {test_file}. "
                    "Use gtgramtool test yaml --remove-dupes to remove them.",
                )
            checker_key = (yaml_content.spec.resolve(), yaml_content.variant)
            self.tests_by_checker[checker_key][test_file.as_posix()] = (
                yaml_content.tests
            )

    @property
    def number_of_tests(self) -> int:
        return sum(
            len(tests)
            for tests_by_file in self.tests_by_checker.values()
            for tests in tests_by_file.values()
        )

    def make_test_results(self) -> Iterable[TestData]:
        for (spec, variant), tests_by_file in self.tests_by_checker.items():
            grammarchecker = GramChecker(
                checker_command=to_runtime(spec=spec, variant=variant),
                ignore_typos=False,
                num_processes=self.num_processes,
            )
            yield from grammarchecker.make_test_results_for_files(tests_by_file)
