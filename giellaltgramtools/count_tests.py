from json import dumps
from pathlib import Path
from typing import Iterable

from giellaltgramtools.yaml_test_file import YamlTestFileError, load_yaml_file


def count_test_cases(test_directory: str, filter_string: str) -> Iterable[int]:
    """Count the number of test cases in a given directory.:"""
    for yaml_file in Path(test_directory).glob(f"*{filter_string}.yaml"):
        try:
            loaded_yaml = load_yaml_file(yaml_file)
            yield len(loaded_yaml.tests)
        except YamlTestFileError:
            continue


def report_test_counts(test_directory: str) -> None:
    """Count and report the number of PASS and FAIL tests in a given directory."""
    pass_count = sum(count_test_cases(test_directory, "PASS"))
    fail_count = sum(count_test_cases(test_directory, "FAIL"))
    print(
        dumps(
            {
                "pass": pass_count,
                "fail": fail_count,
                "total": pass_count + fail_count,
                "percent": round(100 * pass_count / (pass_count + fail_count), 1)
                if (pass_count + fail_count) > 0
                else 0,
            },
            indent=4,
        )
    )
