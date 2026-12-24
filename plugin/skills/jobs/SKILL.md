---
name: jobs
description: >
  Opens and changes jobs in Van Tassel: works out what the job truly needs, writes the posting, plans the interviews and
  their questions, sets a work sample, and makes the careers page, job feed and application form questions. Use when the
  user says "we need to hire a", "write a job description", "open a role", "post this job", "get it on Indeed", "make a
  careers page", "job feed", "what should the application form ask", "what should we ask in interviews", "add a work
  sample", "close the role", "past candidates", "has anyone applied before who could do this".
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

- `country` is two letters, and the place this job is in, whatever the example says. Google's job search leaves out a posting without one. Pay is in the team's currency, or that country's if the job is abroad; `"currency": "EUR"` in `pay` says otherwise. Look up today's minimum wage there (in the UK it [changes every April](https://www.gov.uk/national-minimum-wage-rates)) before the posting opens.
- Fully remote: `"remote": true, "countries": ["USA"]`. Hybrid is a `place`.
- `stages` starts as new, screen, interviews, offer. Change it only if they work differently: `[{"name": "work sample", "days": 5}]`, where `days` is how long someone may wait there.
- **The plan.** Each must is tested by at least one interview, the important ones by two different people, and no interview tests more than three. Everyone gets the same questions. Ask for something that happened or something to do, not for an opinion of themselves. Four interviews are usually one too many.
- **A work sample** says more than any interview. Offer one when a must can be shown on paper: a small made-up task like the job itself, an hour or less, paid if it is over two. In the job, `sample` beside `plan`:
  `"sample": {"task": "The whole task as they will get it, and whether AI tools are allowed", "covers": ["calm"], "minutes": 60, "days": 7, "good": {"calm": "Says what they would find out first"}, "who": ["Priya Nair", "Omar Bell"], "stage": "interviews", "pay": 100}`
  `pay` is for the whole of it; leave it out if unpaid. `who` judges it, two people if you can. Settle `good` before anyone starts, and don't change the task once somebody has it. Never use the company's own open problem.
- **Questions to applicants** (up to three, better one or two), each about one must, answered in their own words with the application: `"questions": [{"ask": "Tell us about the biggest desk you have run live. Who was on it?", "must": "dispatch"}]`. The careers page asks them, and the answers are read like a resume. A yes or no only for what the law asks for, like a license, with `"plain": true`; a person checks it, and nothing turns anyone away by itself.
- `CHECK` lines are what is missing or badly put. Fix what you can, ask about the rest. Never invent pay, benefits or facts about the company.

Read the posting back to the user before it opens. Then `H status dispatch open`.

## The careers page

`H site` writes `site/`: a list, and a page for each open job in the form Google's job search reads. It holds nothing about candidates. It isn't online until someone puts it on a host. Use whatever is connected (their website, Netlify, Cloudflare, GitHub Pages), and ask before publishing. Run `H site` and publish again whenever a job opens, changes or closes: Google penalizes dead postings.
Know the pages' address? `H config site=https://jobs.company.com`. `H site` then adds a sitemap and a feed for Indeed, and tags each link so that `report` says where people came from. It always writes `adverts/`: words to paste on LinkedIn, in a Facebook group or on a notice board. It ends with what is left to do by hand and what costs money. Tell the user that: Van Tassel posts nothing, and no board promises to list a job.

**Applying by form.** `H form dispatch` says what to ask, word for word. If a form connector is there (Google Forms, Tally, Typeform), offer to make it, show it before it goes live, and set its link as the job's `apply`; otherwise give the user the list. Keep the box for no AI and the one for being kept, both unticked, and never score answers or end the form early on one. Download the answers as a spreadsheet and file them with `H inbox answers.csv`, as in the candidates skill.

## People who applied before

When a job opens, offer to look back: `H again dispatch`. It lists everyone who applied for something else and may still be kept, by the day they applied, names covered, with the words on file that touch on each must. The words may be about something else: read them, and quote rather than judge. Go to the end (`MORE`), or let the user narrow it (`--was "Night clerk"`, `--since 2026-06-01`, `--words "911, night desk"`), and say who that leaves out and why. Never say who is best or hand over a shortlist. The user says whom to ask, by code; `--open` shows names.

Then draft each a short message: what the job is, where you know them from, that no is fine, and that you'll stop writing if they'd rather. Anyone never told no hears that first. Heed the `CHECK` about agreement. Once the user has said yes and it is sent: `H again dispatch --asked <code> "what was sent" --by Dana`. **That is not an application.** Only when they say yes: keep their answer (`H note renata "..." --kind received`), then `H add "Renata Oduya" --job dispatch --same-as renata-oduya`, with a new resume if they send one, and read them like everyone else.

## Closing one

`H status dispatch filled` (or `closed`, `paused`). It lists everyone still waiting. Each is owed an answer: go to the decide skill.
