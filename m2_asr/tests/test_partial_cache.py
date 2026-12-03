import sys
import types

from m2_asr.asr import models


def test_tokenizer_only_cache_does_not_count_as_downloaded_model(tmp_path, monkeypatch):
    partial, complete = tmp_path / "partial", tmp_path / "complete"
    partial.mkdir()
    complete.mkdir()
    (partial / "tokenizer.json").write_text("{}")
    for name in ("model.bin", "config.json", "tokenizer.json"):
        (complete / name).write_text("fixture")
    calls = []

    def download(repo, **kwargs):
        calls.append(kwargs.get("local_files_only", False))
        return str(partial if kwargs.get("local_files_only") else complete)

    monkeypatch.setitem(
        sys.modules, "huggingface_hub", types.SimpleNamespace(snapshot_download=download)
    )
    monkeypatch.setattr(models, "require_free", lambda size: None)
    assert models.fetch("faster-whisper-small", 0.5) == str(complete)
    assert calls == [True, False]
