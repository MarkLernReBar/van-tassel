---
name: today
description: >
  Says who is waiting on whom in hiring, shows the pipeline, and gives the numbers. Use when the user says "who's waiting
  on me", "where are we with hiring", "hiring update", "show the pipeline", "which interviews are today", "who hasn't sent
  feedback", "time to hire", "where do our best candidates come from", or wants a hiring brief every morning.
---

# Today

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`.

- If the team uses the scorecard page, bring in what came (live skill) first.
- `H today` is everything somebody is waiting for. Say it as what to do, the most overdue first, at most five things: an offer about to lapse, a candidate who wrote and got no answer (it quotes them, so look for a deadline; it stays until `H note <name> "..." --kind sent` or `call`), a scorecard owed, someone who was turned down and not told, someone kept waiting. Offer to do the first one. "Brought over" lists people imported from another system who were still in the running: someone has to say whether each still is.
- `H view <the hiring folder>/hiring.html` draws it all on one page: today, a board for each job, each person, the numbers. Scorecards stay closed on it until everyone has written theirs. Share it as a private page, only with the hiring team. It is a snapshot: draw it again after changes.
- `H report` or `H report dispatch --since 2027-01-01` gives how many got how far, how long each stage takes, where people came from, how long hiring takes, and what people were turned down over. With few candidates, tell it as a story. Say which stage is slow and whose it is, not only the figure.
- `H jobs` lists the jobs, `H history` says who changed what.

It doesn't collect race, gender or age, so it can't say whether the process is even-handed. If they need that, it takes a voluntary survey kept apart from hiring, and a lawyer's advice.

## Every morning

Offer it once there is something in it: a scheduled task that sorts the jobs inbox, files what is plainly an application, reads it (candidates skill), and reports `today`. It must name the folder and the inbox. Unattended, it may file, read, and prepare kits for the day's interviews. ASKs wait for the user. It must not move, turn down, message or book anyone.
