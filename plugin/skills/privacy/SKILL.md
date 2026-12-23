---
name: privacy
description: >
  Looks after candidates' details in Van Tassel: erasing someone who asks, clearing out old applications, exporting, and
  what to tell candidates about AI. Use when the user says "delete this candidate", "a candidate asked for their data",
  "GDPR request", "how long do we keep resumes", "do we have to disclose AI", "is this legal", "export our candidates".
---

# Privacy

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`. You aren't their lawyer. Say so once, then be useful.

- **Someone asks what you hold on them:** `H show <name>`, plus their files in `papers/`. Interviewers' notes may count too; that is a question for whoever advises them.
- **Someone asks to be erased:** `H forget <name>`. It stops if they aren't past the date you keep people to, because employers often have to keep applications: a year under US federal rules, four in California, and until the end of any complaint. Tell the user that, and only go on with `--why` once they have checked. Without `--yes` it only says what it would erase. There is no undo.
- **Clearing out:** `H forget --expired`, after the user has seen the names. `H config keep_months=48` changes how long.
- Then say what it can't reach: the inbox, old exports, pages already shared, backups, and a shared drive's own history. Draw the hiring page again.
- `H export candidates.csv` opens in any spreadsheet or another hiring system. Delete it afterwards.

## Telling candidates about AI

The careers page carries a plain notice, `notice` in `H config`: an assistant keeps track and finds the relevant parts, and people decide. Keep it true. The inbox catches most requests for no AI in a message or cover letter, not all: tell the user to pass on any it missed. If someone asks for their application to be handled without AI, do: `H by-hand <name>`, and a person reads it.

Rules differ and are changing. New York City, Illinois, California, Colorado, Connecticut and the EU have rules on software in hiring, some about notice, some about audits, and several turn on whether it scores, ranks or decides. That is one reason this doesn't. It lowers the risk and doesn't remove it. **Look up the current rule where they hire before answering**, link the source, and send anything close to a lawyer.

## The team

Anyone who can open the folder can read all of it, scorecards included; hiding them until everyone has written theirs is a habit the tools keep, not a lock. Share it with the hiring team only.
