"""A second offline recognizer listens only to a candidate's short audio interval."""

import hashlib
from pathlib import Path

import extract
from medicine_agreement import add_prefill
from medicine_context import span_proposals

HASHES = {
    "encoder-model.int8.onnx": "b253e7db1da04e5bdb81ded429aa913d9cd811b5c6c78dd45a7c7fd041de41bc",
    "decoder_joint-model.int8.onnx": "cdda4692333a2b2fa0bec70724e14212fb3c424d09ba07ac58ecb8b7e379602a",
    "vocab.txt": "af387dc4c87fe96a12cbed1a253d17c2aca478b4564b25c6f4e14152cf30c6e1",
    "config.json": "d51be81274f26192984c20c34be84f4c6213769ee16068da1d077ca5fb019f56",
}


def load_model(directory, threads=2):
    import onnx_asr
    import onnxruntime

    directory = Path(directory)
    for filename, expected in HASHES.items():
        with (directory / filename).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected second recognizer file: {filename}")
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    return onnx_asr.load_model(
        "nemo-conformer-tdt",
        directory,
        quantization="int8",
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )


def eligible(c, words, candidates, pack):
    a, b = c.get("audio_start"), c.get("audio_end")
    if c.get("alternatives"):  # two names on the same words: a person chooses
        return False
    if a is None or b is None or not 0 < b - a <= 3:
        return False
    if any(
        p["drug"] != c["drug"]
        and p.get("audio_start") is not None
        and p.get("audio_end") is not None
        and p["audio_start"] < b
        and a < p["audio_end"]
        for p in candidates
    ):
        return False
    terms = c["heard"].split()
    if not 1 <= len(terms) <= 3:
        return False
    protected = set(pack["number_words"]) | {
        extract.norm(n) for aliases in pack["units"].values() for n in aliases
    }
    if any(
        extract.norm(t) in protected
        or extract._is_negation(extract.norm(t), pack)
        or any(ch.isdigit() for ch in t)
        for t in terms
    ):
        return False
    local = [
        w["text"]
        for w in words
        if w.get("start") is not None
        and w.get("end") is not None
        and w["start"] >= a - 0.011
        and w["end"] <= b + 0.011
    ]
    return any(local[i : i + len(terms)] == terms for i in range(len(local)))


def check_audio(out, raw, samples, model):
    pack = extract.pack("kn")
    drugs = {d["id"]: d for d in pack["drugs"]}
    unchecked = []
    trace = []
    for c in out["suggestions"]:
        if not eligible(c, raw["words"], raw["medicine_candidates"] + out["suggestions"], pack):
            unchecked.append(c)
            continue
        start = max(0, round((c["audio_start"] - 0.25) * 16000))
        end = min(len(samples), round((c["audio_end"] + 0.25) * 16000))
        if end <= start:
            unchecked.append(c)
            continue
        try:
            text = model.recognize(samples[start:end], sample_rate=16000)
            exact = {
                f["name"] for f in extract.extract(text, "kn")["fields"] if f["type"] == "medicine"
            }
            spell = {s["drug"] for s in span_proposals([{"text": t} for t in text.split()])}
        except Exception as exc:
            trace.append(dict(drug=c["drug"], error=type(exc).__name__, promoted=False))
            unchecked.append(c)
            continue
        promote = (exact | spell) == {c["drug"]}
        trace.append(
            dict(
                drug=c["drug"],
                start=start / 16000,
                end=end / 16000,
                second_text=text,
                promoted=promote,
            )
        )
        if promote:
            add_prefill(out, c, drugs[c["drug"]], "confirmed_on_audio_excerpt")
            field = out["fields"][-1]
            field["second_transcript"] = text
            field["second_audio_start"] = start / 16000
            field["second_audio_end"] = end / 16000
            field["sentence"] = extract.item_sentence(field, "kn")
            field["sentence_en"] = extract.item_sentence(field, "en")
        else:
            unchecked.append(c)
    out["suggestions"] = unchecked
    return trace
