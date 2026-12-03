"""`gftd profile` — asked once, remembered, never guessed."""

from __future__ import annotations

import json

import pytest

from get_fsa_training_done.cli import main
from get_fsa_training_done.errors import UsageError
from get_fsa_training_done.lifecycle.commands import profile


def shown(capsys) -> dict:
    capsys.readouterr()
    assert main(["profile", "--json"]) == 0
    return json.loads(capsys.readouterr().out)


def test_nothing_is_assumed_before_the_user_answers(capsys):
    data = shown(capsys)
    assert data["profile"] == {}
    assert data["missing"] == ["name", "account", "unit"]


def test_an_answer_becomes_the_default(capsys):
    assert main(["profile", "set", "--name", "Nguyễn Văn An", "--account", "AnNV1"]) == 0
    data = shown(capsys)
    assert data["profile"] == {"name": "Nguyễn Văn An", "account": "AnNV1"}
    assert data["missing"] == ["unit"]
    assert profile.path().read_text(encoding="utf-8").count("Nguyễn Văn An") == 1


def test_set_merges_and_overwrites_only_what_it_is_given(capsys):
    main(["profile", "set", "--name", "A", "--account", "AA1", "--unit", "U1"])
    main(["profile", "set", "--unit", "U2"])
    assert shown(capsys)["profile"] == {"name": "A", "account": "AA1", "unit": "U2"}


def test_set_with_nothing_is_refused():
    with pytest.raises(UsageError, match="nothing to set"):
        main(["profile", "set"])


def test_clear_forgets(capsys):
    main(["profile", "set", "--account", "AA1"])
    assert main(["profile", "clear"]) == 0
    assert shown(capsys)["profile"] == {}


def test_it_lives_outside_the_environment_cache(monkeypatch, tmp_path):
    from get_fsa_training_done.lifecycle.envmgr import stamp

    monkeypatch.delenv("GET_FSA_TRAINING_DONE_CONFIG")
    # Windows reads APPDATA, everything else XDG_CONFIG_HOME: point both here.
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "cfg"))
    assert profile.path() == tmp_path / "cfg" / "get-fsa-training-done" / "profile.json"
    assert stamp.home() not in profile.path().parents
