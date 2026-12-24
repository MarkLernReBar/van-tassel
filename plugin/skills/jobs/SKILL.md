---
name: jobs
description: >
  Opens and changes jobs in Van Tassel: works out what the job truly needs, writes the posting, plans the interviews and
  their questions, and makes the careers page. Use when the user says "we need to hire a", "write a job description",
  "open a role", "post this job", "make a careers page", "what should we ask in interviews", "close the role".
---

# Jobs

`H` is explained in `${CLAUDE_PLUGIN_ROOT}/skills/start/SKILL.md`. No hiring folder yet? Use that skill first.

## Agree what the job needs

Everything later hangs on the **musts**: the three to six things they wouldn't hire without. Candidates are read against them, interviews test them, a no has to rest on them. Draft them yourself from what the user said, their website and any old description, then ask:

- "Would you truly turn down someone great who lacked this?" If not, it goes in `good_to_have`.
- "How would you know?" That is `good`: what a strong answer sounds like. It is only for interviewers and never goes on the posting.

Write musts as things a person has done or can do. Not years of experience, not a degree unless the law asks for one, not "culture fit", not "native speaker".

## Save it

`H job job.json --by Dana` (or `-` to read from standard input). Only `title` is needed at first; change it later with `--id`.

```json
{"title": "Dispatch Operations Lead", "place": "Akron, Ohio", "country": "US", "type": "FULL_TIME",
 "pay": {"min": 78000, "max": 94000, "unit": "YEAR"}, "lead": "Dana Whitlock", "openings": 1, "apply_by": "2027-02-15",
 "about": "Two or three plain sentences: what this is and why it matters.",
 "do": ["Run the night desk and its six dispatchers"],
 "musts": [{"key": "dispatch", "what": "Has run live dispatch for 50 or more vehicles", "good": "Names the fleet, the shift, and a night it went wrong"}],
 "good_to_have": [], "benefits": [],
 "plan": [{"name": "First call", "stage": "screen", "who": "Dana Whitlock", "minutes": 30, "covers": ["dispatch"],
           "ask": ["Tell me about the biggest desk you have run. Who was on it?"]}]}
```

- `country` is two letters. Google's job search leaves out a posting without one.
- Fully remote: `"remote": true, "countries": ["USA"]`. Hybrid is a `place`.
- `stages` starts as new, screen, interviews, offer. Change it only if they work differently: `[{"name": "work sample", "days": 5}]`, where `days` is how long someone may wait there.
- **The plan.** Each must is tested by at least one interview, the important ones by two different people, and no interview tests more than three. Everyone gets the same questions. Ask for something that happened or something to do, not for an opinion of themselves. Four interviews are usually one too many.
- `CHECK` lines are what is missing or badly put. Fix what you can, ask about the rest. Never invent pay, benefits or facts about the company.

Read the posting back to the user before it opens. Then `H status dispatch open`.

## The careers page

`H site` writes `site/`: a list, and a page for each open job in the form Google's job search reads. It holds nothing about candidates. It isn't online until someone puts it on a host. Use whatever is connected (their website, Netlify, Cloudflare, GitHub Pages), and ask before publishing. Run `H site` and publish again whenever a job opens, changes or closes: Google penalizes dead postings.
Van Tassel can't post to LinkedIn or Indeed. Write the text for them to paste, link it to the careers page, and say that paid boards still cost money.

## Closing one

`H status dispatch filled` (or `closed`, `paused`). It lists everyone still waiting. Each is owed an answer: go to the decide skill.
