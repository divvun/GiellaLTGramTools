# -*- coding:utf-8 -*-

# Copyright © 2020-2026 UiT The Arctic University of Norway
# License: GPL3  # noqa: ERA001
# Author: Børre Gaup <borre.gaup@uit.no>

from giellaltgramtools.gramchecker import (
    GramCheckerSentenceError,
)
from giellaltgramtools.grammar_error_annotated_sentence import (
    GrammarErrorAnnotatedSentence,
)


def check_if_grammarchecker_changed_input(
    error_datas: list[GrammarErrorAnnotatedSentence],
    grammar_datas: list[GrammarErrorAnnotatedSentence],
) -> None:
    """Check if grammar checker has changed the input sentences.

    Args:
        error_datas: List of GrammarErrorAnnotatedSentence from test data.
        grammar_datas: List of GrammarErrorAnnotatedSentence from grammar checker.
    Raises:
        GramCheckerSentenceError: If grammar checker has changed any input sentence.
    """
    differing_sentences: list[tuple[str, str]] = [
        (item[0].sentence, item[1].sentence)
        for item in zip(error_datas, grammar_datas, strict=True)
        if item[0].sentence != item[1].sentence
    ]
    if differing_sentences:
        for test_sentence, gramcheck_sentence in differing_sentences:
            error_messages = (
                f"'{test_sentence}' -> Input to GramDivvun\n"
                f"'{gramcheck_sentence}' -> Output from GramDivvun\n"
            )
            raise GramCheckerSentenceError(
                f"ERROR: GramDivvun has changed test sentences.\n{error_messages}",
                "Tip: Check the test sentences using the grammar checker modes.",
            )
