# Design change log (filled in by the team after real sessions)

Each entry needs a real participant. Leave it empty until then.

| Date | Participant ID and role | Concrete observation (what they did or said) | Design decision it motivated | What changed when retested (who, result) |
|---|---|---|---|---|
| | | | | |

## Changes made before any participant (engineering, for context only)

| Date | Evidence | Change |
|---|---|---|
| 10 Dec 2026 | On recording m1-c3-007, the app put "amoxicillin" in a field while the reference said amoxicillin-clavulanate. The same words had also been heard as the combination. | A single-drug name is held back when a combination containing it was heard on the same words. The worker sees both names and chooses. |
| 10 Dec 2026 | Code trace of the worker screen: possible medicine names were shown only as text saying "awaiting doctor review". The worker could not keep, correct, mark unclear or add a missed name, and the doctor could not see what the worker had changed. | Added worker controls to keep, choose, rename, set status and dose, set whose medicine it is, mark unclear, remove, and add a missed name. Each action is logged and shown to the doctor. |
| 23 Dec 2026 | Request from the project owner to improve the look of the prototype. No participant feedback was involved. | New look for the home, worker and doctor screens: progress steps, larger bilingual answer buttons, the recording shown as a waveform with each item marked, and drawn icons in place of emoji. What is recognized, asked, logged and saved is unchanged. The study page (`/study`) keeps its earlier look. |
