import json
from importlib import resources
from urllib.parse import urlparse

import pytest

from aurora.matcher import assess, detect_status, load_db, tokenize


def ids(text):
    return [c.id for c in assess(text).conditions]


@pytest.mark.parametrize("text, expected", [
    ("I have a fever", ["fever"]),
    ("I've had headaches all week", ["headache"]),            # plural
    ("my throat hurts and I keep coughing", ["cough", "sore_throat"]),  # cough + coughing outrank one hit
    ("Throwing up, diarrhea and I feel dizzy", ["stomach"]),
    ("I'm short of breath and wheezing", ["breath"]),
    ("so tired, no energy", ["fatigue"]),
])
def test_conditions_found(text, expected):
    assert ids(text) == expected


def test_ranked_by_number_of_matches():
    assert ids("headache. fever, chills and I feel feverish")[0] == "fever"


@pytest.mark.parametrize("text", [
    "I don't have a fever",
    "no cough",
    "I am not tired",
    "never had a migraine",
])
def test_negation_ignored(text):
    assert ids(text) == []


def test_negation_stops_at_clause_break():
    assert ids("no fever but a bad cough") == ["cough"]
    assert ids("No fever. Cough.") == ["cough"]


def test_sore_throat_not_double_counted():
    match = assess("sore throat").conditions[0]
    assert match.matched == ("sore throat",)


def test_no_partial_word_matches():
    assert ids("I'm a weakling who likes hotels") == []


@pytest.mark.parametrize("text, flag", [
    ("I have chest pain", "chest_pain"),
    ("I can't breathe", "breathing"),
    ("my friend fainted", "consciousness"),
    ("fever and a stiff neck", "stiff_neck"),
])
def test_red_flags(text, flag):
    result = assess(text)
    assert result.urgent
    assert flag in [f.id for f in result.red_flags]
    assert result.status == "sick"


@pytest.mark.parametrize("text, status", [
    ("I'm feeling healthy", "healthy"),
    ("pretty good actually", "healthy"),
    ("I am sick", "sick"),
    ("not good", "sick"),
    ("not feeling well", "sick"),
    ("I'm not sick", "healthy"),
    ("banana", None),
])
def test_detect_status(text, status):
    assert detect_status(text) == status


def test_tokenize_handles_curly_apostrophes_and_punctuation():
    assert tokenize("I don’t feel well!") == ["i", "don't", "feel", "well", "."]


def test_database_is_well_formed():
    db = load_db()
    seen = set()
    for cond in db["conditions"]:
        assert cond["id"] not in seen
        seen.add(cond["id"])
        assert cond["keywords"]
        assert urlparse(cond["article"]["url"]).scheme == "https"
    for flag in db["red_flags"]:
        assert flag["keywords"] and flag["message"]


def test_web_copy_of_database_matches():
    """The site loads the same file, so there's one source of truth."""
    raw = resources.files("aurora").joinpath("data/symptoms.json").read_text(encoding="utf-8")
    assert json.loads(raw) == load_db()
