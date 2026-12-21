import pytest

from arbiter.data import mtbench
from arbiter.data.mtbench import build_cases, category_for, dev_question_ids, select_cases
from tests.conftest import row


def test_votes_grouped_into_one_case_per_question_turn_pair(cases):
    turn1 = [c for c in cases if c.question_id == 81 and c.turn == 1]
    assert len(turn1) == 1
    assert len(turn1[0].human_votes) == 3


def test_flipped_row_order_maps_to_same_winner(cases):
    # expert_1 saw (gpt-4, llama) and picked model_a = gpt-4.
    # expert_2 saw (llama, gpt-4) and picked model_b = gpt-4. Both must agree.
    c = next(c for c in cases if c.question_id == 81 and c.turn == 1)
    gpt4_label = "A" if c.model_a == "gpt-4" else "B"
    votes = {v.annotator: v.label for v in c.human_votes}
    assert votes["expert_1"] == votes["expert_2"] == gpt4_label


def test_tie_votes_preserved(cases):
    c = next(c for c in cases if c.question_id == 81 and c.turn == 1)  # i == 0 -> expert_3 tie
    assert {v.annotator: v.label for v in c.human_votes}["expert_3"] == "tie"


def test_presentation_order_is_deterministic_and_not_alphabetical():
    rows = [row(q, "alpaca-13b", "gpt-4", "model_b", "e1") for q in range(81, 161)]
    first = build_cases(rows)
    again = build_cases(list(reversed(rows)))
    assert [(c.case_id, c.model_a) for c in first] == [(c.case_id, c.model_a) for c in again]
    shown_first = [c.model_a for c in first]
    # A fixed alphabetical order would always show alpaca-13b first.
    assert 20 < shown_first.count("alpaca-13b") < 60


def test_case_id_is_order_independent():
    assert mtbench.make_case_id(81, 1, "b", "a") == mtbench.make_case_id(81, 1, "a", "b")


def test_answer_picks_the_judged_turn(cases):
    t2 = next(c for c in cases if c.turn == 2)
    assert t2.answer("A") == "Second answer."
    t1 = next(c for c in cases if c.turn == 1)
    assert t1.answer("A").endswith("says hi")


def test_split_is_by_question_and_stratified_by_category():
    dev = dev_question_ids()
    assert len(dev) == 24
    per_cat = {}
    for q in dev:
        per_cat[category_for(q)] = per_cat.get(category_for(q), 0) + 1
    assert set(per_cat.values()) == {3} and len(per_cat) == 8


def test_all_cases_of_a_question_share_a_split(cases):
    by_q = {}
    for c in cases:
        by_q.setdefault(c.question_id, set()).add(c.split)
    assert all(len(s) == 1 for s in by_q.values())


def test_conflicting_conversations_raise():
    r1 = row(81, "gpt-4", "llama-13b", "model_a", "e1", answers={"gpt-4": "one"})
    r2 = row(81, "gpt-4", "llama-13b", "model_a", "e2", answers={"gpt-4": "two"})
    with pytest.raises(ValueError, match="two different conversations"):
        build_cases([r1, r2])


def test_unknown_winner_raises():
    with pytest.raises(ValueError):
        build_cases([row(81, "a", "b", "model_c", "e1")])


def test_select_cases_is_deterministic_and_nested(cases):
    a = select_cases(cases, 10)
    b = select_cases(list(reversed(cases)), 10)
    assert [c.case_id for c in a] == [c.case_id for c in b]
    bigger = select_cases(cases, 20)
    assert {c.case_id for c in a} <= {c.case_id for c in bigger}
    assert len(select_cases(cases, 0)) == len(cases)


def test_round_trip_through_dict(cases):
    from arbiter.types import PairwiseCase

    for c in cases:
        assert PairwiseCase.from_dict(c.to_dict()) == c
