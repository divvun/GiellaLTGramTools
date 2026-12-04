"""Test that --move-tests moves tests between PASS and FAIL yaml files."""

from pathlib import Path

import pytest
import yaml

from giellaltgramtools.yaml_config import YamlConfig
from giellaltgramtools.yaml_gramtest import YamlGramTest

HEADER = "Config:\n  Spec: pipespec.xml\n  Variant: smegram-dev\n\nTests:\n"


def make_tester(
    test_file: Path, tests: list[str], outcomes: list[bool]
) -> YamlGramTest:
    tester = YamlGramTest.__new__(YamlGramTest)
    tester.config = YamlConfig(test_file=test_file, tests=tests, move_tests=True)
    tester.test_outcomes = outcomes
    return tester


def move(tester: YamlGramTest) -> None:
    tester.move_passes_from_fail()
    tester.move_fails_from_pass()


def read_tests(path: Path) -> list[str]:
    return yaml.safe_load(path.read_text())["Tests"] or []


@pytest.mark.parametrize(
    ("outcomes", "moved", "kept"),
    [
        ([False], ["a"], []),
        ([False, False], ["a", "b"], []),
        ([True, False], ["b"], ["a"]),
    ],
)
def test_failing_tests_move_from_pass_to_fail(tmp_path, outcomes, moved, kept):
    tests = ["a", "b"][: len(outcomes)]
    pass_file = tmp_path / "x-PASS.yaml"
    pass_file.write_text(HEADER + "".join(f'  - "{t}"\n' for t in tests))

    move(make_tester(pass_file, tests, outcomes))

    assert read_tests(tmp_path / "x-FAIL.yaml") == moved
    assert read_tests(pass_file) == kept


@pytest.mark.parametrize(
    ("outcomes", "moved", "kept"),
    [
        ([True], ["a"], []),
        ([True, True], ["a", "b"], []),
        ([True, False], ["a"], ["b"]),
    ],
)
def test_passing_tests_move_from_fail_to_pass(tmp_path, outcomes, moved, kept):
    tests = ["a", "b"][: len(outcomes)]
    fail_file = tmp_path / "x-FAIL.yaml"
    fail_file.write_text(HEADER + "".join(f'  - "{t}"\n' for t in tests))

    move(make_tester(fail_file, tests, outcomes))

    assert read_tests(tmp_path / "x-PASS.yaml") == moved
    assert read_tests(fail_file) == kept


def test_nothing_moves_when_outcomes_match_file_kind(tmp_path):
    pass_file = tmp_path / "x-PASS.yaml"
    content = HEADER + '  - "a"\n'
    pass_file.write_text(content)

    move(make_tester(pass_file, ["a"], [True]))

    assert pass_file.read_text() == content
    assert not (tmp_path / "x-FAIL.yaml").exists()
