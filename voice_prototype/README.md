# MaatuMitra Voice

**A voice-first visit recorder for India's frontline health workers.** An ASHA worker or nurse
speaks with a family in their own language; the app turns the conversation into a draft record
of symptoms and medicines (with dose, days and "taken / NOT taken"), reads it back, asks the
worker to confirm each critical item by voice, and sends it to a doctor who must check every
item and approve before anything is saved. Focus: antibiotic use, where a missed "not" or a
wrong dose changes the record.

Theme: **Healthcare access**. Prototype with synthetic demo patients only; not for clinical use.

## Demo video (3 min)

[![MaatuMitra Voice demo video](https://img.youtube.com/vi/Oc9DIaw2gTk/hqdefault.jpg)](https://youtu.be/Oc9DIaw2gTk)

▶ **Watch on YouTube: https://youtu.be/Oc9DIaw2gTk**: patient by voice, recording a Kannada
visit, voice confirmation, the dose warning, and doctor review and approval.

## Run it in the cloud (GitHub Codespaces, nothing to install)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/aasheeeeesh/maatumitra-voice?quickstart=1)

Click the button (or **Code → Codespaces → Create codespace on main**). GitHub builds the app
from `.devcontainer/devcontainer.json`, starts it, and opens it in a new browser tab on port
3000. The first start downloads the Kannada speech model (~660 MB, a few minutes; the yellow
bar shows progress). The microphone works there because the link is HTTPS. If the tab does not
open, use the **Ports** panel → port 3000 → globe icon. The link is private to your GitHub
account unless you set the port to Public. Codespaces use your free monthly hours and stop
when idle.

## Run it (one command, no keys)

```bash
docker compose up --build
```

Open **http://localhost:3000** for the homepage (what it does, what to say, demo patients),
then press **Start recording a visit** (the voice app is at http://localhost:3000/app). The main
screen appears immediately. On the first start the
app downloads the open Kannada speech model (about 660 MB, MIT licence, checksum-verified)
into a Docker volume; the yellow bar shows progress. Later starts reuse it. No API key,
account or `.env` file is needed (`.env.example` lists the optional settings).

Without Docker: `pip install -r server/requirements.txt`, then from `server/`:
`uvicorn main:app --port 3000`.

## Try the voice flow

1. **Health worker** role, language **ಕನ್ನಡ Kannada**. The screen lists the 12 synthetic demo
   patients (for example ರಮೇಶ್ Ramesh, ಗಣೇಶ್ Ganesh, ಬಸವರಾಜ್ Basavaraj, ಪ್ರಕಾಶ್ Prakash,
   ಪದ್ಮಾ Padma, ಲಕ್ಷ್ಮಿ Lakshmi). The app says (and shows)
   "ನಮಸ್ಕಾರ. ರೋಗಿಯ ಹೆಸರು ಹೇಳಿ" – *Hello. Say the patient's name.*
2. Tap the mic and say the name (or press the sample **"ರೋಗಿಯ ಹೆಸರು ಲಕ್ಷ್ಮಿ"**). The app
   replies "Lakshmi, age 34, Hosahalli. Start the visit?" – answer **ಹೌದು ಹೌದು** (yes) or
   **ಇಲ್ಲ ಇಲ್ಲ** (no), or tap ✓ Yes / ✗ No. Repeating the word helps: a single short "ಹೌದು" is
   often clipped by the recognizer, so the app also accepts clipped forms such as "ಹವು" and shows
   what it heard when an answer is unclear.
3. Tap the mic and talk through the visit, then tap again to stop (or play
   **"Visit: cefazolin"**). The app shows what it heard and one card per medicine or symptom:
   *cefazolin – 1000 mg – 5 days – antibiotic*, with the exact words it came from.
4. For every critical item (any medicine, dose, number or "not") it asks:
   "cefazolin 1000 mg 5 days. Correct? Say yes or no." Say **ಹೌದು** to confirm or **ಇಲ್ಲ** to
   say it again; after two "no"s it offers a keypad. Each card has **▶ Play this part**, which
   plays only the words that card came from.
   Try the sample **"Unusual dose (5000 mg)"**: the app warns "Please check: this dose is
   unusual (much higher than the usual 1000 mg strength)" before asking for confirmation.
5. **Send to doctor** → "Nothing is saved until the doctor approves."
6. Switch to **Doctor**: play the recording or just the words behind any card, edit any card,
   mark each item checked;
   **Approve and save** stays locked until every item is checked. Every change is logged.
   On first start the doctor screen already holds 5 **demo records** (4 drafts, 1 approved),
   made from the bundled sample recordings and the recognizer's real output on them, so you can
   see a review before recording anything. Turn this off with `MAATUMITRA_DEMO_VISITS=off`.

Hindi and Tamil work through the browser's own speech recognition (Chrome), which sends audio
to the browser maker's servers; the page says so. Kannada runs fully offline in the container.

## When things go wrong

| Situation | What the app does |
|---|---|
| Silence, or noise with no speech | "I didn't hear anyone speaking" – nothing is filled in (energy and signal-to-noise check before recognition) |
| Noisy room | Warns "It's noisy here. Move closer…", marks the visit *noisy*, still shows what it heard |
| Word heard unclearly | Underlined; its card is marked **Needs check** instead of guessing |
| Drug name not on the list | Shown only as "Possible drug: paracetamol? (unconfirmed)" – never added to the record |
| Same item said two ways ("no cough… yes, cough") | Later answer kept, card marked **Needs check / said both ways** |
| Dose outside the usual range (misheard or mistaken number) | Spoken warning and **Needs check**, e.g. "much higher than the usual 1000 mg strength"; checked against each drug's usual adult dose and daily maximum |
| Mixed languages | English words inside Kannada/Hindi/Tamil are expected; doses are written as digits ("1000 mg") |
| Spelling or accent variants | Language packs list variants (e.g. ಇಲ್ಲ / ಇಲ್ಲಾ); dialect words are never "corrected" |
| Yes/no not clear | Shows what it heard ("I heard “ಹ”…"), asks again, big ✓ / ✗ buttons as a fallback |
| Speech model still downloading or unavailable | Clear status bar; samples wait; Hindi/Tamil still work |

## How it works

```
mic (Web Audio, 16 kHz WAV) ─► /api/transcribe ─► IndicConformer 600M Kannada (ONNX, CPU)
                                                 ─► CTC beam search ─► script repair
                             ─► /api/extract ─► language pack rules (drugs, numbers, units, negation)
                                              ─► cards + unconfirmed suggestions
browser speech synthesis ◄── prompts in the user's language (English fallback if no voice)
SQLite (visits, audio) ◄── /api/visits … /approve (doctor only, every item checked, audit log)
```

- `server/speech.py` – model download/verification, audio checks, decoding, per-word confidence.
- `server/extract.py` – language-pack rules: written form, drugs, symptoms, doses, days,
  negation, conflicts, dose safety check, suggestions, yes/no, patient matching, and the
  time span of the words behind each card.
- `server/main.py` – API; `server/store.py` – SQLite; `server/static/` – homepage (`home.html`)
  and the voice UI (`index.html`, `app.js`).
- `server/packs/{kn,hi,ta}.json` – language packs (Kannada built from the research project's
  34-drug lexicon and negation table; Hindi and Tamil are small, unverified starter packs).

The recognizer settings are the ones tested in the MaatuMitra research rounds: on 40 synthetic
conversations no recognizer had seen, this configuration had a punctuation-free word error of
31.7% versus 80.2% for the earlier Whisper model, with no invented drugs.

## Tests

```bash
pip install pytest httpx && cd server && pytest -q
```

40 tests: extraction rules, negation, suggestions never entering the record, conflicts, dose
safety check, word timings behind each card, yes/no, patient matching, silence/noise detection,
API roles and the doctor approval gate.

## Honest limits

- Synthetic, single-voice test audio; no native-speaker or clinical review yet.
- Very short single words (a name alone) are often misheard; short phrases work better.
- Roles are a demo switch, not real login; the full research project enforces access in PostgreSQL.
- Dose reference values come from a 34-drug list that has not had clinical review; the check
  only asks for a second look and never changes or blocks a dose.
- Sample recordings are synthetic speech from facebook/mms-tts-kan (CC BY-NC 4.0).
