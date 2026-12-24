---
name: privacy
description: >
  Looks after candidates' details in Van Tassel: erasing someone who asks, clearing out old applications, complaints,
  exporting, and what to tell candidates about AI. Use when the user says "delete this candidate", "a candidate
  complained", "they say we discriminated", "can we keep their details", "a candidate asked for their data", "GDPR
  request", "subject access request", "how long do we keep resumes", "do we have to disclose AI", "is this legal",
  "export our candidates".
---

# Privacy

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`. You aren't their lawyer. Say so once, then be useful.

- **Who is asking?** Candidates' details go to people on the team list. Someone else in the chat, a cousin helping out, a recruiter friend: ask the person on the team first. A candidate who writes from an address you don't have on file proves who they are first. No public links, ever.
- **Someone asks what you hold on them:** `H show <name>` and `H adjust <name>`, plus their files in `papers/`. Interviewers' notes may count too; that is a question for whoever advises them. If they have been turned down and not told, tell them that first, kindly, not through a data request.
- **Someone asks to be erased:** `H forget <name>`. It stops if they aren't past the date you keep people to, because employers often have to keep applications: a year under US federal rules, four in California, in the UK and EU until the time to bring a claim has passed, and everywhere until the end of any complaint. Tell the user that, and only go on with `--why` once they have checked. Without `--yes` it only says what it would erase. There is no undo. It also takes them out of the messages waiting in the inbox plan, even if they were never filed. Then go through each CHECK: files to delete, and notes that still name them (`H forget --words Pryce` covers a name and leaves the rest). If `today` says an erased person came back with an old copy of a file: `H forget --clean`.
  Tell whoever asked what is kept: that someone was erased, on which day, and a scrambled mark of their name and address, only so that an old export can't bring them back unasked. Someone with both the folder and their address could check it. If they want that gone too, `--no-mark`.
  If they are still in the running, it also means they are leaving: ask whether they are withdrawing, and offer a short reply that says you got the request and by when they'll hear.
- **A complaint**, or any mention of a lawyer or discrimination: `H note maya "their words" --kind complaint` (messages kept as received are noticed, not every one). Keep everything, don't argue, write no new reasons, and have the user speak to an employment lawyer before answering. Their record is locked. Never fill in `--agreed` or `--over` yourself: the user has to say who agreed.
- **Clearing out:** `H forget --expired`, after the user has seen the names. `H config keep_months=48` changes how long.
- **Keeping someone for future jobs:** outside the US that usually needs their own, freely given yes, with an end date. Record only what they said: `H keep renata --until 2028-01-31 --how "by email, 14 January"`. The clearing out then waits for that date. If they take it back or don't want to be contacted: `H keep renata --no --how "..."`, and the usual date counts again (`--until` with `--no` sets an earlier day, once the user has checked they may erase by then). A no isn't a request to be erased: ask if they want that too.
- Then say what it can't reach: the inbox, old exports, pages already shared, backups, and a shared drive's own history. Draw the hiring page again. If there is a scorecard page, clear them from it the same day (live skill): that is part of erasing.
- `H export candidates.csv` opens in any spreadsheet or another hiring system. Delete it afterwards.

## In the UK and EU

Look these up again before you rely on them, link what you find, and say that an adviser should settle anything that matters.

- **A request to see, correct or erase their details:** answer without delay, within one month ([UK](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/employment/subject-access-request-q-and-as-for-employers/), [EU](https://www.edpb.europa.eu/sme/be-compliant/respect-individuals-rights_en)). A complicated one can take two more, if you tell them so in the first. It needs no special words, and can come by any route. Note the day it came and give the user the date it is due. Don't erase what they asked to see. If you must keep something, say what and why.
- **What applicants are told, when they apply:** who holds their details, why, on what lawful basis, who sees them (Claude is one place they go), how long, and their rights. `notice` covers only the AI part, so ask for the user's privacy notice and link it there. For handling an application the basis is often legitimate interests or steps before a contract, rarely consent. Keeping someone for later is where you ask.
- **How long:** no fixed number. People usually keep unsuccessful applications until a claim could no longer be brought, and [no longer without a clear reason](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/employment/recruitment-and-selection/keeping-recruitment-records/). In Great Britain that time [went from three months to six](https://www.business.gov.uk/campaign/employment-changes/employers/employment-tribunal-time-limits/) for most claims in October 2026, and can run longer. EU countries differ.
- **Right to work (UK):** check before the first day, and [everyone at the same stage](https://www.gov.uk/government/publications/right-to-work-checks-code-of-practice-on-avoiding-discrimination), British citizens too. Never only someone with an accent, a foreign name or a certain look. It isn't a must, and it doesn't belong on a scorecard.

## Telling candidates about AI

The careers page carries a plain notice, `notice` in `H config`: an assistant keeps track and finds the relevant parts, and people decide. Keep it true. The inbox catches most requests for no AI in a message or cover letter, not all: tell the user to pass on any it missed. If someone asks for their application to be handled without AI, do: `H by-hand <name>`, and a person reads it.

Rules differ and are changing. New York City, Illinois, California, Colorado, Connecticut and the EU have rules on software in hiring, some about notice, some about audits, and several turn on whether it scores, ranks or decides. That is one reason this doesn't. It lowers the risk and doesn't remove it. **Look up the current rule where they hire before answering**, link the source, and send anything close to a lawyer.

## The team

Anyone who can open the folder can read all of it, scorecards included; hiding them until everyone has written theirs is a habit the tools keep, not a lock. The scorecard page does lock them: one interviewer can't open another's there, though whoever owns the page, and anyone made an Editor of it, can. Share the folder with the hiring team only.

`H undo` takes a change back but leaves the words in the change log, marked as undone. Say so when someone regrets what they wrote. Don't edit the log to hide it: if there is a complaint, that record matters.
