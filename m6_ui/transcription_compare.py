"""Optional comparison of a protected transcript with a user's reference script."""

from __future__ import annotations

import difflib
import json

import streamlit as st

from m6_ui import i18n


def clear_widgets() -> None:
    """A different login must not inherit another person's reference text."""
    for key in list(st.session_state):
        if key.startswith("compare_"):
            del st.session_state[key]


def render(record_id: str, transcript: str, work: dict, gate, lang: str) -> None:
    def t(key: str, **fmt) -> str:
        return i18n.t(key, lang, **fmt)

    with st.expander(t("compare.title")):
        st.caption(t("compare.note"))
        with st.form(f"compare_form_{record_id}"):
            left, right = st.columns(2)
            reference = left.text_area(
                t("compare.reference"),
                value=work.get("comparison_reference", ""),
                key=f"compare_ref_{record_id}",
                height=180,
                max_chars=4000,
            )
            right.text_area(
                t("compare.recognized"),
                value=transcript,
                key=f"compare_asr_{record_id}",
                height=180,
                disabled=True,
            )
            submitted = st.form_submit_button(t("compare.button"))
        if submitted:
            work["comparison_reference"] = reference
            compared = gate.compare_transcript(record_id, reference)
            work["comparison_result"] = compared.data if compared.ok else None
            work["comparison_error"] = None if compared.ok else compared.result
        if work.get("comparison_error"):
            error = work["comparison_error"]
            st.error(t("compare.failed", reason=t(f"gate.code.{error.code}")))
        result = work.get("comparison_result")
        if not result:
            return
        st.caption(t("compare.last_result"))
        metrics = result["metrics"]
        cols = st.columns(3)
        cols[0].metric(t("compare.cer"), f"{metrics['cer']:.1%}")
        cols[1].metric(t("compare.wer"), f"{metrics['wer']:.1%}")
        cols[2].metric(t("compare.edits"), f"{metrics['char_edits']} / {metrics['ref_chars']}")
        st.caption(t("compare.metrics_note"))
        st.markdown(t("compare.diff"))
        st.caption(t("compare.diff_legend"))
        diff = difflib.ndiff(result["reference_text"].split(), result["recognized_text"].split())
        st.code("\n".join(diff), language="diff", wrap_lines=True)
        st.download_button(
            t("compare.download"),
            json.dumps(result, ensure_ascii=False, indent=2),
            file_name="maatumitra-transcription-comparison.json",
            mime="application/json",
            key=f"compare_download_{record_id}",
        )
