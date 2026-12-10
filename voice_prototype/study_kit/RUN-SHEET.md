# Five-minute run sheet (end-semester)

Brackets mark numbers that only real participants can supply. Leave them as "not yet measured" until then. Put verified individual contributions on a slide in the submitted deck; do not speak them.

| Time | Rubric | Slide | Say (short) | Evidence to point at |
|---|---|---|---|---|
| 0:00–0:20 | Background 5 | 1 | "An ASHA worker records medicines from a household visit by hand. A wrong or missing antibiotic name reaches the doctor unnoticed. We test whether a reviewed voice draft is easier." Label what is an assumption until a worker interview confirms it. | `TEAM-TASKS.md` task 4 (interview), not yet done |
| 0:20–0:30 | Hypothesis 5 | 2 | H1: assisted review reaches a correct draft faster, without more wrong medicines. H2: the combination-name rule removes the wrong prefill and keeps correct ones. | `PROTOCOL.md` (frozen 10 Dec) |
| 0:30–1:15 | Data 10 | 3 | 80 scripted visits, synthetic Kannada TTS, clean plus 10 dB white noise = 160 recordings, family-level split. Real noise, accents and phone mics are not covered. Fresh human-reviewed examples are kept separate: [count, not yet collected]. | Handoff `REPORT.md`; `EVIDENCE-2026-12-10.md` §1 |
| 1:15–2:00 | Methodology 10 | 4 | IndicConformer transcript → medicine-biased second decode + spelling match → prefill only when they agree → second model re-listens to doubtful excerpts → worker reviews → doctor approves. Why each piece: the earlier Qwen, Whisper and FastConformer comparisons. Scoring: WER/CER on original and TTS-input text, strict medicine identity counts. Human comparison: matched pairs, alternating order, the same correctness check. | Pipeline figure; `study_kit/PROTOCOL.md` |
| 2:00–3:30 | Results + demo 10 | 5–6 | Counts with denominators: prefills 17 → 94/200 on the M1 (team); on our PC 91/200 with wrong prefills 1 → 0 after the change. Remaining: 68 missed, 5 wrong suggestions. Live trace: m1-c3-007 → the worker chooses → the doctor approves. Participants: [individual outcomes table, or "not yet measured"]. | `EVIDENCE-2026-12-10.md` §2–§5, demo `/app` |
| 3:30–5:00 | Q&A | – | Likely questions: why synthetic audio; why the numbers differ between machines; what an ASHA worker said. | `EVIDENCE` §1 and §6 |

Presentation (10) is judged on the whole. Rehearse to 3:30 for the talk and demo; Q&A takes the last 90 seconds.
