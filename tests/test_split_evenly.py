import pytest

from giellaltgramtools.gramchecker import split_evenly


@pytest.mark.parametrize(
    ("length", "parts", "sizes"),
    [
        (10, 4, [3, 3, 2, 2]),
        (8, 4, [2, 2, 2, 2]),
        (3, 8, [1, 1, 1]),
        (1, 1, [1]),
        (0, 4, []),
        (100, 3, [34, 33, 33]),
    ],
)
def test_split_evenly(length, parts, sizes):
    items = [str(number) for number in range(length)]
    chunks = list(split_evenly(items, parts))

    assert [len(chunk) for chunk in chunks] == sizes
    assert [item for chunk in chunks for item in chunk] == items
