import dataclasses
import json

import pytest

from arbiter import templates
from arbiter.parsing import ParseError, parse_pairwise


# --- templates ---------------------------------------------------------------
def test_released_templates_match_lock():
    for ref, t in templates.available().items():
        templates.verify_lock(t)  # fails if someone edited a released template


def test_editing_a_template_changes_its_hash_and_is_detected():
    t = templates.load("pairwise@v1")
    edited = dataclasses.replace(t, system=t.system + " Be brief.")
    assert edited.content_hash != t.content_hash
    with pytest.raises(templates.TemplateDriftError):
        templates.verify_lock(edited)


def test_description_does_not_affect_hash():
    t = templates.load("pairwise@v1")
    assert dataclasses.replace(t, description="different").content_hash == t.content_hash


def test_render_turn1(cases):
    t = templates.load("pairwise@v1")
    c = next(c for c in cases if c.turn == 1)
    system, messages = t.render_pairwise(c)
    text = messages[0]["content"]
    assert "impartial judge" in system
    assert f"Question {c.question_id}" in text
    assert c.answer("A") in text and c.answer("B") in text
    assert text.index(c.answer("A")) < text.index(c.answer("B"))
    assert "Follow-up?" not in text  # turn-1 judging must not show turn 2


def test_render_turn2_shows_both_turns(cases):
    t = templates.load("pairwise@v1")
    c = next(c for c in cases if c.turn == 2)
    _, messages = t.render_pairwise(c)
    text = messages[0]["content"]
    assert "SECOND user question" in text
    assert "Follow-up?" in text and "Second answer." in text


def test_dollar_signs_and_braces_in_content_are_safe(cases):
    t = templates.load("pairwise@v1")
    c = dataclasses.replace(next(c for c in cases if c.turn == 1))
    from arbiter.types import Message

    tricky = (Message("user", "Cost is $5 and {x}?"), Message("assistant", "It is $answer {}"),
              Message("user", "q2"), Message("assistant", "a2"))
    c = dataclasses.replace(c, conversation_a=tricky, conversation_b=tricky)
    _, messages = t.render_pairwise(c)
    assert "Cost is $5 and {x}?" in messages[0]["content"]
    assert "It is $answer {}" in messages[0]["content"]


def test_unknown_template_ref():
    with pytest.raises(KeyError):
        templates.load("pairwise@v99")
    with pytest.raises(ValueError):
        templates.load("pairwise")


# --- parser ------------------------------------------------------------------
def _j(**kw):
    base = {"rationale": "A is more accurate.", "verdict": "A", "confidence": 0.8}
    base.update(kw)
    return json.dumps(base)


def test_parse_valid():
    p = parse_pairwise(_j())
    assert (p.verdict, p.confidence, p.rationale) == ("A", 0.8, "A is more accurate.")


@pytest.mark.parametrize("raw,expected", [("a", "A"), ("B", "B"), ("Tie", "tie"), (" tie ", "tie")])
def test_parse_normalises_verdict_case(raw, expected):
    assert parse_pairwise(_j(verdict=raw)).verdict == expected


def test_parse_accepts_json_fence():
    assert parse_pairwise("```json\n" + _j(verdict="B") + "\n```").verdict == "B"


@pytest.mark.parametrize(
    "text,reason",
    [
        ("I think A is better.", "start with"),
        ('Sure! {"verdict": "A"}', "start with"),
        ("{not json}", "not valid JSON"),
        ("[1, 2]", "start with"),
        (json.dumps({"verdict": "A", "confidence": 0.5}), "missing"),
        (_j(verdict="C"), "verdict"),
        (_j(verdict="both"), "verdict"),
        (_j(confidence=1.5), "between 0 and 1"),
        (_j(confidence=-0.1), "between 0 and 1"),
        (_j(confidence="high"), "must be a number"),
        (_j(confidence=True), "must be a number"),
        (_j(rationale=""), "rationale"),
    ],
)
def test_parse_rejects_bad_replies(text, reason):
    with pytest.raises(ParseError, match=reason):
        parse_pairwise(text)
