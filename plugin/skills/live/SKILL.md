---
name: live
description: >
  Gives interviewers a private page where they see who they are meeting and write their scorecard on a phone, without the
  hiring folder, and brings those scorecards in. Use when the user says "let my interviewers fill in feedback themselves",
  "scorecards on their phone", "share the interview page", "have the scorecards come in", "update the scorecard page".
---

# The scorecard page

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`. The folder stays the record. The page shows interviews and collects scorecards, and you carry between the two.

It needs Claude artifacts with a database: tools named like `publish_files`, `declare_capabilities`, `db_list`, `db_write_files`. Without them, say so, and take scorecards by talking (interviews skill).

## Make it, once

1. The user's address for it is in `<hiring>/page.json` as `{"slug": "...", "url": "..."}` if there is one already. Never make a second.
2. Copy `${CLAUDE_PLUGIN_ROOT}/app/index.html` and `${CLAUDE_PLUGIN_ROOT}/scripts/look.css` into a working folder and publish both, as `index.html` and `look.css`, titled "Interview scorecards". No candidate is in those files.
3. `H live rules` prints what the page may use. Declare exactly that: its rules are what stops one interviewer opening another's scorecard.
   `sample` is what sorts an interviewer's own words under each must, using Claude, when they press Sort my words. `dictation` is the Talk button. Tell the user both; either can be left unused.
4. Save `page.json`, then send the interviews out (below).
5. The user shares it from the page's Share menu, with the interviewers by name, as **Contributors**. Viewers see nothing. **Editors can open every scorecard**, so make nobody an Editor. Never share it by public link: it names candidates. You can't share it for them.
   Say plainly: only scorecards are locked. Any Contributor who looks in the page's data can read every interview on it: names, questions, quotes, and a work sample's task and answer. The page shows each person theirs, and that is a courtesy, not a lock. If that won't do, keep those interviews off it and take scorecards by talking.

Each interviewer needs a Claude account. It shows them their own interviews if their name in Claude matches the team list, and asks who they are if it doesn't.

## Send interviews out

After booking, moving or cancelling one, closing someone, or erasing someone:

1. `db_list` with `as_file` and limit 1000, for `meta`, `kits` and `cards`.
2. Bring scorecards in first (below), or clearing could remove one you haven't kept.
3. `H live out <working folder> --have <meta file> --have <kits file> --have <cards file>`. It writes only what changed and prints the calls to make: `db_write_files` for the documents, `db_write` for what has to go. Make them as printed.
4. Delete the working files. They name candidates.

## Bring scorecards in

Before `today`, before a debrief, or when the user asks:

1. `db_list` the collection `cards`, with `as_file` and limit 1000. **Don't open, print or summarise that file**: until everyone has written theirs, nobody should hear what is in it, and that includes the person you are talking to.
2. `H live in <file>`. It lists the viewer ids behind new scorecards. Look them up with `db_profiles`, and run it again with `--name <id>=<name>` for each. This is how you know that a scorecard signed Marcus came from Marcus.
3. An ASK about a different name is for the user: a married name or a second account is fine, and then `--trust <id>`. Never decide that yourself.
4. Send interviews out again, so the page shows what is in.

If someone says theirs won't send, the page tells them why. "Only look" means they were shared in as a Viewer: they need Contributor. What they wrote stays on their device meanwhile.

An interviewer can change theirs until the application closes. The next time you bring them in, the change comes too, and is marked if it was made after everyone's were in.
