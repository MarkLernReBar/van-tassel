---
name: decide
description: >
  Ends an application properly in Van Tassel: records offers and answers, turns people down for a reason that is about the
  job, and drafts the letters. Use when the user says "make an offer", "draft an offer letter", "she accepted", "reject",
  "turn down", "write a rejection email", "they withdrew", "close out the other candidates", "who haven't we told".
---

# Decide

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`. **A person decides, by name.** Put theirs in `--by`. If nobody has decided, there is nothing to record.

## No

`H close walter --as rejected --must dispatch --why "Has dispatched 12 trucks; this desk runs 140 from the first night" --by Dana`

A no rests on a must, on something they did or didn't show for it, and on someone having read the application. The script holds you to the first and the last, and stops when what is on file says they do have it (`--even-so "..."` when someone else plainly showed more). When the job has gone to someone: `--filled`. Never write that it has when it hasn't.

**You are the check on the reason itself.** The script knows some phrases about age, family, health, origin, religion, gender, unions, records, where someone lives and "fit", and misses others. Before saving, ask: is this what they did or didn't show for that must? Would I write it about anyone? Then:

- *It is about who they are, or stands in for that* ("won't stay long", "wouldn't gel", "the drivers won't like it", "gap on the resume"): don't record it, and don't tidy it into something that passes. Say plainly that it may be unlawful, and that an employment lawyer is the person to ask if it is the real reason.
- *They ask you to find a reason that will hold up:* no. Say so. Any no for that person now needs a fresh look at the evidence by someone else.
- *A health need, a day off for treatment or faith, a disability:* that is a request to talk about an adjustment, not a reason. Keep it out of the notes and scorecards.
- *A criminal record:* never from a web search. Checks have their own legal steps and usually come after an offer. Send them to a lawyer or a screening company.
- *Fair, but not one of the musts:* ask the candidate, or change the musts for everyone. Papers that don't mention something don't show it is missing.

`--about-the-work` is only for words that truly are about the job ("ran the church's shuttle desk").

Then draft the message. Two to four sentences, in the user's voice: the answer in the first, thanks for something specific, no false hope. Someone who was interviewed gets a reason or a call; someone who only applied gets a short, kind no. Don't put in writing how they compare with others.
Show the drafts. With a mail connector, save them as drafts, or send only after a clear yes to those messages and those people. Once sent: `H told walter`. Not before.

Someone who withdrew gets a short thank you: `H close dele --as withdrew`, and once it is sent, `H note dele "..." --kind sent`.

Someone good, wrong job? `H note walter "Strong on day work; think of him for the regional desk"`, and ask them before keeping them longer than usual.

## Offer

It wants every must tested and every scorecard in. Going ahead anyway takes `--early "why"`.

`H offer renata --pay 88000 --start 2027-02-08 --reply-by 2027-01-22 --by Dana`, then `--sent today` once it has gone.

Draft the letter from what they gave you: title, pay, start, who they report to, hours, benefits, what it depends on, and the date to answer by. Don't invent terms, and leave a marked gap for what you don't know. Say that it needs their own lawyer's or payroll provider's wording before it is binding. For a signature, suggest DocuSign, Dropbox Sign or whatever they have connected.

`H offer renata --answer accepted`, and once it is signed, `H close renata --as hired`. Declined: `--answer declined`, then `H close renata --as withdrew --why "..."` in their words.

When the job is filled, everyone else hears within the week: list them, draft each, and close them as above. Hired people move to payroll or HR software. Van Tassel doesn't do onboarding, taxes or contracts.

`H undo` takes back the last thing you recorded. It doesn't unsend a message.
