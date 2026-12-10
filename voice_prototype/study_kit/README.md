# Study kit: manual entry vs voice-assisted review

| File | Use |
|---|---|
| `PROTOCOL.md` | The two hypotheses, the frozen rules, the matched visits and the analysis plan. Read it first. |
| `FACILITATOR-SCRIPT.md` | What to say and do in each session. |
| `OBSERVATION-SHEET.md` | Print one per participant. |
| `TEAM-TASKS.md` | The work only team members can do: recruiting, listening, interviews, fresh audio. |
| `DESIGN-CHANGE-LOG.md` | Observation → decision → retest, filled in after real sessions. |

## Run it

Start the Voice demo (see `../README.md`), then open **http://127.0.0.1:8331/study**. Enter an anonymous ID (P01 …) and the participant's real role, then follow the plan on screen. Download the results from **/api/study/observations.csv**, or **/api/study/observations.jsonl** for every event. Observations are saved under `MAATUMITRA_DATA_DIR/study/`.

## Kannada listening exercise (volunteers hear the clip before any model output)

The blinded exercise from the 9 December research uses 12 clips. Rebuild it from the repository root with the development audio:

```sh
python -m integration.medicine_eval.listening prepare --results <evidence/asr-comparisons> --audio-root <development-audio> --dest <new folder>
```

- Give `01-listen-first` to the volunteer first. They write what they heard, with no model output in front of them.
- Only after collecting their answers, give them `02-review-suggestions`.
- `03-team-only/key.csv` stays with the coordinator.

A ready-made copy is in the team's study-kit ZIP.
