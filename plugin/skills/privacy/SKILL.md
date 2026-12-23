---
name: privacy
description: >
  Looks after candidates' details in Van Tassel: erasing someone who asks, clearing out old applications, exporting, and
  what to tell candidates about AI. Use when the user says "delete this candidate", "a candidate asked for their data",
  "GDPR request", "how long do we keep resumes", "do we have to disclose AI", "is this legal", "export our candidates".
---

# Privacy

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`. You aren't their lawyer. Say so once, then be useful.

- **Who is asking?** Candidates' details go to people on the team list. Someone else in the chat, a cousin helping out, a recruiter friend: ask the person on the team first. A candidate who writes from an address you don't have on file proves who they are first. No public links, ever.
- **Someone asks what you hold on them:** `H show <name>`, plus their files in `papers/`. Interviewers' notes may count too; that is a question for whoever advises them. If they have been turned down and not told, tell them that first, kindly, not through a data request.
- **Someone asks to be erased:** `H forget <name>`. It stops if they aren't past the date you keep people to, because employers often have to keep applications: a year under US federal rules, four in California, and until the end of any complaint. Tell the user that, and only go on with `--why` once they have checked. Without `--yes` it only says what it would erase. There is no undo. It says where they are still mentioned in other people's notes.
  If they are still in the running, it also means they are leaving: ask whether they are withdrawing, and offer a short reply that says you got the request and by when they'll hear.
- **Clearing out:** `H forget --expired`, after the user has seen the names. `H config keep_months=48` changes how long.
- Then say what it can't reach: the inbox, old exports, pages already shared, backups, and a shared drive's own history. Draw the hiring page again. If there is a scorecard page, clear them from it the same day (live skill): that is part of erasing.
- `H export candidates.csv` opens in any spreadsheet or another hiring system. Delete it afterwards.

## Telling candidates about AI

The careers page carries a plain notice, `notice` in `H config`: an assistant keeps track and finds the relevant parts, and people decide. Keep it true. The inbox catches most requests for no AI in a message or cover letter, not all: tell the user to pass on any it missed. If someone asks for their application to be handled without AI, do: `H by-hand <name>`, and a person reads it.

Rules differ and are changing. New York City, Illinois, California, Colorado, Connecticut and the EU have rules on software in hiring, some about notice, some about audits, and several turn on whether it scores, ranks or decides. That is one reason this doesn't. It lowers the risk and doesn't remove it. **Look up the current rule where they hire before answering**, link the source, and send anything close to a lawyer.

## The team

Anyone who can open the folder can read all of it, scorecards included; hiding them until everyone has written theirs is a habit the tools keep, not a lock. The scorecard page does lock them: one interviewer can't open another's there, though whoever owns the page, and anyone made an Editor of it, can. Share the folder with the hiring team only.

`H undo` takes a change back but leaves the words in the change log, marked as undone. Say so when someone regrets what they wrote. Don't edit the log to hide it: if there is a complaint, that record matters.
