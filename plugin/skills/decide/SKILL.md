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

The reason is what was missing from the musts, or what someone else showed more of. The script stops reasons about age, family, health, origin, religion, gender or "fit". Don't reword one to get past it: ask what the real reason is. If that is the real reason, say plainly that it may be unlawful and that they should speak to an employment lawyer.

Then draft the message. Two to four sentences, in the user's voice: the answer in the first, thanks for something specific, no false hope. Someone who was interviewed gets a reason or a call; someone who only applied gets a short, kind no. Don't put in writing how they compare with others.
Show the drafts. With a mail connector, save them as drafts, or send only after a clear yes to those messages and those people. Once sent: `H told walter`. Not before.

Someone good, wrong job? `H note walter "Strong on day work; think of him for the regional desk"`, and ask them before keeping them longer than usual.

## Offer

It wants every must tested and every scorecard in. Going ahead anyway takes `--early "why"`.

`H offer renata --pay 88000 --start 2027-02-08 --reply-by 2027-01-22 --by Dana`, then `--sent today` once it has gone.

Draft the letter from what they gave you: title, pay, start, who they report to, hours, benefits, what it depends on, and the date to answer by. Don't invent terms, and leave a marked gap for what you don't know. Say that it needs their own lawyer's or payroll provider's wording before it is binding. For a signature, suggest DocuSign, Dropbox Sign or whatever they have connected.

`H offer renata --answer accepted`, and once it is signed, `H close renata --as hired`. Declined: `--answer declined`, then `H close renata --as withdrew --why "..."` in their words.

When the job is filled, everyone else hears within the week: list them, draft each, and close them as above. Hired people move to payroll or HR software. Van Tassel doesn't do onboarding, taxes or contracts.

`H undo` takes back the last thing you recorded. It doesn't unsend a message.
