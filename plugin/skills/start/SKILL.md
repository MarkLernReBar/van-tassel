---
name: start
description: >
  Sets up Van Tassel, hiring that lives in Claude: the team, the first job, where people apply, and any candidates
  already in Greenhouse, Lever, Ashby, Workable, a spreadsheet or an inbox. Use when the user says "set up Van Tassel",
  "help me hire", "replace Greenhouse", "I need an ATS", "import my candidates", or has no hiring folder yet.
---

# Start

Get from nothing to one open job with its applicants in it. Ask as little as you can.

`H` in every skill here means `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/hire.py" --dir <the folder with hiring.json>`. Lines that begin STOP are refusals: nothing was saved, and the line says what to do. `--by <name>` says who on the team is acting; use the person you are talking to.

1. **Where it lives.** A folder that stays: one the user has connected or is working in, in a subfolder called `hiring`. If a `hiring.json` is already there, use it.
   Nowhere lasting? Say plainly that this disappears with the conversation, and that connecting a folder fixes it. Never put it in a public repository or a folder the whole company can open: it holds people's resumes.
2. **The team.** The user, and anyone who interviews. Take names and addresses from what you can see, and confirm in one line.
   `H init --name "Copper Ridge Haulage" --team "Dana Whitlock <dana@copperridge.example>" --team "..." --apply jobs@copperridge.example --website https://copperridge.example --timezone America/New_York`
   `--apply` is where applications go: an address, or the https link of a form (Tally, Google Forms) if they have one.
   The country sets the money, the words (CV or resume) and the order of dates. It is taken from the time zone; say `--country GB` if that would be wrong, and tell the user what it chose. To change it: `H config country=GB currency=GBP`.
   `--keep` is how many months to keep closed applications. 12 suits most US and UK employers; use 48 if they hire in California. Elsewhere, ask what their lawyer or privacy notice says. It isn't legal advice, and say so once.
3. **The first job.** Follow `${CLAUDE_PLUGIN_ROOT}/skills/jobs/SKILL.md`.
4. **People who already applied.**
   - *An export from another system, or a spreadsheet:* `H import file.csv` shows how it read the file and saves nothing. A heading it left out: `--map applied=Date`. One job under several names, or a home-made status: ask, and fix a copy first. Show the user what it would do, then run it again with `--save`. Greenhouse's essential candidate report has at most 1,000 applications, without resumes, notes or scorecards. Have them download those before they cancel.
   - *A connector for one of those systems:* save the candidates as JSON exactly as it gives them, every page, and import that file the same way. From Greenhouse take the candidates list, not applications; from Ashby, applications. Lever explains its codes in separate lists, so put them together: `{"opportunities": [...], "archive_reasons": [...], "stages": [...], "postings": [...]}`.
   - A job it hadn't seen is made too, paused and without musts. Fill that one in with `H job job.json --id <its id>`; don't add it again. If the export is all the user has given you, do this step before step 3.
   - Nobody brought over counts as read here. Turning one down needs `--read-by`, the person who read them in the old system.
   - Importing the same file twice adds nobody twice. Every CHECK, SKIPPED and "Taken as one person" line is the user's to settle.
   - Nobody brought over has a resume here. Put the downloaded ones in a folder: `H papers <folder>` shows whose each is and asks about the rest, then again with `--save`.
   - *An inbox:* if a mail connector is there, follow "From an inbox" in the candidates skill.
5. **Show it.** `H today`, then `H view <the hiring folder>/hiring.html` and share the page as something only they can open. Lead with who has been waiting longest.

Two people can work in the folder at once, and on a shared drive each has their own log. `today` prints a CHECK if a save was cut short by a crash (that one save didn't happen: do it again), or if one person was filed on two computers.

If other people interview, offer the scorecard page (`${CLAUDE_PLUGIN_ROOT}/skills/live/SKILL.md`): they write theirs on a phone, with no folder to open.

Then say what to try next in one line: "Paste a resume, or say 'who is waiting on me?' any morning."
