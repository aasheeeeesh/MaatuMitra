# Facilitator script (about 15 minutes per participant)

You need a laptop running the Voice demo, headphones, a printed observation sheet, and this script. One teammate facilitates. A second teammate, if available, only writes notes.

## Before the participant arrives

1. Start the demo using the command in `README.md`, and open `http://127.0.0.1:8331/study`.
2. Choose the next unused ID (P01, P02 …) from the ID list. Never write a name anywhere.
3. Choose the participant's **actual** role. A teammate is "Team member", even if they speak Kannada.

## Say this (read it aloud)

> "Thank you for helping. Everything you will hear is a made-up visit spoken by a computer voice. No real patient is involved, and we will not record your name or your voice. We are testing the app, not you. There are eight short tasks. In some you type the medicines yourself; in others the app has filled in what it heard and you check it. For each visit, write down every medicine, whether it was NOT taken, and the dose if one was said. Press 'Check draft' when you think it is right. You can check three times. You can stop any task or the whole session at any time."

Ask: "Is it OK to continue?" If they say no, stop. Do not record anything.

## During each task

1. Press **Start task** together with the participant. The timer starts.
2. Do not help with the content. If they ask "is this right?", say: "Do what you would do at a real visit."
3. Only help with mechanics (volume, how to open a dropdown). Note each time you help on the sheet.
4. Watch for these and write them down with the time shown:
   - they replay the whole visit or a part of it;
   - they hesitate over a name;
   - they accept a name the app proposed without listening;
   - they notice two names on the same words (task with m1-c3-007);
   - they look for a field that is not there.
5. When the task ends, type a short note in the "Facilitator note" box, then press **Save and go to the next task**.

## After the eighth task: three questions (2 minutes)

1. "Which way was easier for you, and why?"
2. "Was there a moment where the app made you do extra work?"
3. "Was there anything you needed to write that had no place in the form?"

Write their answers in their own words on the sheet. Then download `/api/study/observations.csv` and keep it with the sheets.

## Extra steps for an ASHA worker (only if one agrees to take part)

Before the tasks, ask them to walk you through how they record a fictional household visit today: what they write, where (register, phone app), and in what order. Ask which fields matter most to them and their supervisor. Do not ask about real patients. After the tasks, ask: "Where did this prototype add work compared with what you do now?"

Record **one concrete observation**, the **design decision** it motivated, and **what changed when you retested**, on `DESIGN-CHANGE-LOG.md`.
