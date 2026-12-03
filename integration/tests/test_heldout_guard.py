import pytest

from integration import heldout
from m7_eval.guard import TestSplitRefusedError as FrozenAccessError


def test_heldout_runner_requires_explicit_logged_access(monkeypatch):
    monkeypatch.delenv("ALLOW_TEST", raising=False)
    monkeypatch.delenv("PURPOSE", raising=False)
    with pytest.raises(FrozenAccessError):
        heldout.main()


def test_speech_sample_depends_only_on_ids_and_seed():
    ids = [f"conversation-{i}" for i in range(30)]
    assert heldout.speech_subset(ids) == heldout.speech_subset(list(reversed(ids)))
    assert len(heldout.speech_subset(ids)) == heldout.ASR_N
