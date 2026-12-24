---
name: interviews
description: >
  Runs interviews and work samples in Van Tassel: finds times that suit everyone, books them, prepares each interviewer,
  sends out and takes in work samples, takes scorecards, and lays them side by side once everyone has written theirs. Use
  when the user says "schedule an interview", "find a time", "when is everyone free", "send the work sample", "take-home
  task", "she needs an interpreter", "prep me for my interview with", "interview
  questions for", "here's my feedback on", "I just interviewed", "submit my scorecard", "debrief", "what did everyone think".
---

# Interviews

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`.

## Book

`H interview renata --name "Desk exercise" --at "2027-01-18 13:00" --by Dana` takes the interviewer, length and musts from the job's plan. `--with` and `--covers` change them. It prints an id.

With a calendar connector, don't work out times yourself:
1. `H times renata` says what is left to book and whose calendars to fetch, for which days. `--name "Desk exercise"` picks one, `--name` twice puts two in a row on one day, `--with dana,priya` puts both in the room (book it once for each).
2. Save each answer untouched, then add `--busy <folder>`, `--zone Europe/London` if the candidate is elsewhere, and what they said about when they are free as `--also "mon-wed 9:00-12:00, 2027-01-21 after 15:00"`, on their clock.
3. Show the user the choices and any CHECK you can't settle yourself. Somebody whose calendar is missing isn't free: ask. `H times --hours "dana=mon-thu 10:00-16:00 Europe/Berlin"` keeps someone's working hours.

Create the event only once the user says so, because it emails the candidate. Put the candidate's time zone in the invitation. The invitation holds the time, the place and who they will meet, never your notes. No connector? Draft the message for them to send.
`H interview --id <id> --at "..."` moves it, `--cancel` cancels it. Change the calendar too.
Booking here only writes it down: nobody has been invited until the user sends it. Once the candidate agrees, `H move` them to the interview's stage.

**They ask for something to be different:** say yes if you can, then `H adjust hannah "BSL interpreter; contact by email, not phone"`. Write what to do, **never why**, here or in a note. Follow it yourself in every message and invitation. It shows when you book, in `today` and on the interviewer's kit, never where people are judged. `--done` once it is arranged, `--clear` when it no longer holds. Offer it to everyone in the invitation: "Tell us if anything would make this easier. You don't have to say why."

Interviewers who would rather write their own scorecard, on a phone: `${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md`. Bring that page up to date after booking.

## Prepare

`H kit <id>`: what this person is testing, what good looks like, what the papers say on it, and the questions. Give it as it is, a page at most. It doesn't say what other interviewers thought; don't tell them either.

## Work samples

The job's `sample` (jobs skill) goes to everyone at the same stage, not only to some. It needs no booking.

1. `H sample renata --by Dana` writes down that it is going out and prints the message. Send it as any other, after a yes. `today` shows who has it and who is late.
2. They ask for more time or another way of doing it: say yes if you can. `H sample renata --due 2027-01-25 --format "talks it through on the phone"`. Write down what changes, **never why**, here or in a note. `--cancel` calls it off.
3. It is in: `H sample renata --back answer.pdf`, or `--back work-1` when it came by mail and is on file. It gets a code, and an entry for each person judging it. **From then on, never tell a judge whose it is**, that it was late, or what another judge thinks, even if they ask.
4. `H read c-71404 --sample`, then `H found c-71404 found.json --sample`: as with applications, the words that show each must it covers, and no marks. `H read --next dispatch --sample` goes through them all.
5. Each judge: `H kit <id>` (`today` lists the ids), then `H card`, as below. Give them the task and the answer whole, not your summary. The debrief opens once every scorecard is in, interviews too.
6. Paid? `H sample renata --paid today`, whatever was decided.

Asked for no AI: don't open what they send. Someone who isn't judging hands the judges a copy without the name.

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
