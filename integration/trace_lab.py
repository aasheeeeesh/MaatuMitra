"""Local teaching view for tracing synthetic DEV inputs through the actual code."""

import difflib
import html
import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from integration.benchmark_v2 import CONFIGS, glossary
from integration.trace_examples import CASES, VARIANTS, audio_path, compare_fields, trace
from m3_extract.rules import extract
from m4_verify.verifier import verify
from m7_eval.asr_metrics import utterance_metrics

st.set_page_config(page_title="MaatuMitra example explorer", layout="wide")
st.title("MaatuMitra example explorer")
st.caption(
    "Synthetic development examples. Saved outputs come from the real Kannada ASR model. References have not received native Kannada review."
)


def display_comparison(rows):
    """Keep mixed clinical values readable without Arrow's implicit type conversion."""
    return [
        {
            **row,
            **{
                key: "(missing)" if row[key] is None else json.dumps(row[key], ensure_ascii=False)
                for key in ("reference", "output")
            },
        }
        for row in rows
    ]


cid = st.sidebar.selectbox(
    "Example", list(CASES), format_func=lambda key: CASES[key], key="trace_case"
)
config = st.sidebar.selectbox("Decoder", list(CONFIGS), index=1, key="trace_decoder")
variant = st.sidebar.selectbox("Audio condition", VARIANTS, key="trace_variant")
st.sidebar.caption(f"Case {cid}")
st.sidebar.caption(
    "These cases illustrate specific behaviours. Use the benchmark tables for aggregate performance."
)
result = trace(cid, config, variant)
st.subheader(CASES[cid])
try:
    recording = audio_path(cid, variant)
    st.audio(str(recording))
except FileNotFoundError:
    recording = None
    st.info("This recording is not on this machine. Run `make data` to rebuild the audio.")
metric = result["metrics"]
cols = st.columns(4)
cols[0].metric("Character error rate", f"{metric['cer']:.1%}")
cols[1].metric("Character edits", f"{metric['char_edits']} / {metric['ref_chars']}")
cols[2].metric("Word error rate", f"{metric['wer']:.1%}")
cols[3].metric("Saved ASR latency", f"{result['transcript']['latency_ms'] / 1000:.2f} s")

transcript_tab, record_tab, checks_tab, comparison_tab, rerun_tab = st.tabs(
    [
        "Transcript",
        "Structured fields",
        "Evidence and checks",
        "Compare decoders",
        "Run and inspect",
    ]
)
with transcript_tab:
    left, right = st.columns(2)
    left.markdown("#### Reference script")
    left.text(result["reference_text"])
    right.markdown("#### Recognized transcript")
    right.text(result["transcript"]["text"])
    rows = [{"term_class": key, **value} for key, value in metric["critical_recall"].items()]
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption(
        "Critical recall counts exact recognized terms. Overall character error can be low while a medication is missing."
    )
    with st.expander("See the text differences"):
        diff = list(
            difflib.ndiff(result["reference_text"].split(), result["transcript"]["text"].split())
        )
        st.code("\n".join(diff), language="diff")
with record_tab:
    st.markdown("#### Symptom and medication values")
    st.caption(
        "Compare these named values here. The JSON below contains the full records and evidence."
    )
    st.dataframe(display_comparison(result["field_comparison"]), hide_index=True, width="stretch")
    left, right = st.columns(2)
    with left:
        with st.expander("Reference clinical labels"):
            st.json(result["gold_record"])
        with st.expander("Extractor output from the reference text"):
            st.json(result["record_from_reference"])
    with right:
        with st.expander("Extractor output from the recognized transcript", expanded=True):
            st.json(result["record"])
with checks_tab:
    items = [
        (kind, index, item)
        for kind in ("symptoms", "medications", "advice")
        for index, item in enumerate(result["record"][kind])
    ]
    if items:
        chosen = st.selectbox(
            "Extracted item",
            range(len(items)),
            format_func=lambda index: f"{items[index][0]}[{items[index][1]}]",
            key="evidence_item",
        )
        kind, number, item = items[chosen]
        ev = item["evidence"]
        text = result["transcript"]["text"]
        a, b = ev["char_start"], ev["char_end"]
        marked = (
            html.escape(text[:a])
            + "<mark>"
            + html.escape(text[a:b])
            + "</mark>"
            + html.escape(text[b:])
        )
        st.markdown(
            f'<div style="font-size:24px;line-height:1.7">{marked}</div>', unsafe_allow_html=True
        )
        st.json(
            {
                "field": f"/{kind}/{number}",
                **ev,
                "exact_slice_matches": text[a:b] == ev["span_text"],
            }
        )
    else:
        st.info(
            "This decoder produced no clinical items. An empty medication list can hide missed speech."
        )
    st.dataframe(result["verdict"]["checks"], hide_index=True, width="stretch")
    st.caption(
        "These are automatic checks against the transcript. The clinical review app separately requires a human to check the source audio."
    )
with comparison_tab:
    rows = []
    for name in CONFIGS:
        compared = trace(cid, name, variant)
        measures = compared["metrics"]
        rows.append(
            {
                "decoder": name,
                "CER": measures["cer"],
                "WER": measures["wer"],
                "drug_hits": measures["critical_recall"]["drug"]["hits"],
                "drug_mentions": measures["critical_recall"]["drug"]["reference_mentions"],
                "symptoms_extracted": len(compared["record"]["symptoms"]),
                "medications_extracted": len(compared["record"]["medications"]),
                "latency_s": compared["transcript"]["latency_ms"] / 1000,
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption(
        "Same case and audio condition across four saved DEV decoder runs. Latency includes decoding for that original run."
    )
with rerun_tab:
    st.markdown("#### Functions used for this example")
    st.code(
        "m2_asr/asr/whisper_ct2.py: FasterWhisperAdapter.transcribe\nm3_extract/rules.py: extract\nm3_extract/evidence.py: evidence_for\nm4_verify/verifier.py: verify\nm7_eval/asr_metrics.py: utterance_metrics",
        language="text",
    )
    st.json(result["source_files"])
    with st.expander("Full trace JSON"):
        st.json(result)
    st.download_button(
        "Download this trace",
        json.dumps(result, ensure_ascii=False, indent=2),
        file_name=f"{cid}-{config}-{variant}.json",
        mime="application/json",
    )
    st.markdown("#### Run the local recognizer again")
    st.caption(
        "Runs only on this synthetic DEV audio, using the selected decoder. It can take about 10–30 seconds on this Mac. Saved benchmark files are preserved."
    )
    if st.button(
        "Run local ASR on this example", key="rerun_trace_asr", disabled=recording is None
    ):
        from m2_asr.asr.models import MODELS
        from m2_asr.asr.whisper_ct2 import FasterWhisperAdapter
        from m5_backend.app.config import read_env_file

        @st.cache_resource(max_entries=1)
        def model(selected_config):
            beam, prompted, vad = CONFIGS[selected_config]
            return FasterWhisperAdapter(
                read_env_file()["MAATUMITRA_ASR_MODEL_DIR"],
                "whisper-small-vaani-kannada",
                MODELS["whisper-small-vaani-kannada"]["revision"] + "+ct2-int8",
                beam_size=beam,
                cpu_threads=2,
                word_timestamps=True,
                initial_prompt=glossary() if prompted else None,
                vad_filter=vad,
            )

        with st.spinner("Running local recognition, extraction and checks"):
            fresh = model(config).transcribe(recording, cid + "-manual-rerun", "tts")
            rec, log = extract(
                fresh,
                {key: result["gold_record"][key] for key in ("patient_ref", "encounter_type")},
            )
            fresh_metrics = utterance_metrics(result["reference_text"], fresh["text"])
            st.session_state["fresh_trace"] = {
                "case": cid,
                "config": config,
                "variant": variant,
                "transcript": fresh,
                "record": rec,
                "verdict": verify(rec, fresh),
                "metrics": fresh_metrics,
                "field_comparison": compare_fields(result["gold_record"], rec),
            }
    fresh = st.session_state.get("fresh_trace")
    if fresh and (fresh["case"], fresh["config"], fresh["variant"]) == (cid, config, variant):
        st.metric("New run CER", f"{fresh['metrics']['cer']:.1%}")
        st.text(fresh["transcript"]["text"])
        st.dataframe(
            display_comparison(fresh["field_comparison"]), hide_index=True, width="stretch"
        )
        with st.expander("New run JSON"):
            st.json(fresh)
