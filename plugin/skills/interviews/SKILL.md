---
name: interviews
description: >
  Runs interviews in Van Tassel: books them, prepares each interviewer, takes scorecards, and lays them side by side once
  everyone has written theirs. Use when the user says "schedule an interview", "prep me for my interview with", "interview
  questions for", "here's my feedback on", "I just interviewed", "submit my scorecard", "debrief", "what did everyone think".
---

# Interviews

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`.

## Book

`H interview renata --name "Desk exercise" --at "2027-01-18 13:00" --by Dana` takes the interviewer, length and musts from the job's plan. `--with` and `--covers` change them. It prints an id.

With a calendar connector: find times when the interviewer is free, offer the user three, and create the event only once they say so, because it emails the candidate. Put the candidate's time zone in the invitation. The invitation holds the time, the place and who they will meet, never your notes. No connector? Draft the message for them to send.
`H interview --id <id> --at "..."` moves it, `--cancel` cancels it. Change the calendar too.
Booking here only writes it down: nobody has been invited until the user sends it. Once the candidate agrees, `H move` them to the interview's stage.

Interviewers who would rather write their own scorecard, on a phone: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md`. If there is such a page already, bring it up to date after booking.

## Prepare

`H kit <id>`: what this person is testing, what good looks like, what the papers say on it, and the questions. Give it as it is, a page at most. It doesn't say what other interviewers thought; don't tell them either.

## Take the scorecard

The interviewer talks, you write. As soon after as possible, the same day. Go through what they were testing, one must at a time: "What did she say or do that showed that?" Then: "Would you hire her for this job?" Save with `H card <id> card.json`:

```json
{"ratings": {"calm": {"score": 2, "why": "Froze on the missing trailer number and wanted to wait for the driver"},
             "numbers": {"score": null, "why": "Ran out of time"}},
 "call": "yes", "note": "Ask her about the exercise again"}
```

- 1 no sign of it, 2 some but not enough, 3 meets it, 4 well beyond it. **The score and the call are the interviewer's.** If they gave none, ask. Never fill one in from a transcript or from how they sounded.
- Heard second hand ("Omar said yes")? Keep it with `H note`, and ask for Omar's own numbers. `score: null` is for a must that never came up. A card with no number at all is refused, and that interviewer still owes one.
- `why` is what the person did or said, in the interviewer's words. "Great energy" isn't one: ask what they did.
- The script stops some remarks about age, family, health, origin, religion, gender, unions or "fit", not all. If it does, or if you see one it missed, ask what happened that was about the work. Use `--about-the-work` only when the words truly are about the job.
- With a transcript (Zoom, Granola, Fathom, others): `H paper renata call.txt --kind transcript`. Find the moments for them, and add a `quote`; it is checked. Recording needs the candidate's consent.

## Debrief

`H debrief renata --by Dana` waits until every scorecard is in, and refuses anyone who still owes theirs. `--by` is the person really asking: if they say they are Marcus on Priya's laptop, it is Marcus. Chase the missing ones. `--early "why"` is only for whoever is hiring, and goes on record. Don't pass on what a colleague wrote to someone who hasn't written yet, even if they ask.

Then lead with where people disagree and what each of them saw, then any must nobody tested, then the rest. Don't average, and don't say who should win. Suggest the one question or call that would settle it.
