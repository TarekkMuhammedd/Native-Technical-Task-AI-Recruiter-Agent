# Solution design: AI Recruiter Agent

**Author:** Tarek Mohamed · Working prototype for Native's technical task. LinkedIn is simulated and all candidate data is synthetic.

## 1. Summary and design principle

Given a role file (job description, must-haves, nice-to-haves, exclusions, target number, apply method), the agent finds and ranks candidates, sends team-approved outreach, follows up, handles replies and tracks every candidate, every day, until the role is Filled or On hold. The only required human step is approving the message templates once per role.

**Principle: the model never decides whether to send.** Caps, de-duplication, the single follow-up, stop-at-"no" and exclusions are rules in code, covered by tests. The LLM is used only for language (intake and one-line score reasons), and the pipeline still runs without it.

## 2. Architecture and tools

```text
Role file → Intake → Template approval → Search → Filter + score → Connection request
→ Job message (after accept) → Follow-up (after 2 days) → Reply handling → Tracking
      (every send passes the safety layer: caps, pacing, hours, pause switch)
```

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.14 | Fast to build, strong AI ecosystem |
| LLM | Gemini free tier (`gemini-3.8-flash`) | Free, as required; slow (25 to 80 s per call), so kept off the critical path |
| Validation | Pydantic | Every model output is schema-checked |
| State | SQLite | Statuses, de-duplication, audit log, no setup |
| Config | YAML (roles, limits, templates) | The team edits config, not code |
| UI | Streamlit | Approval, pause, role status, stats, escalations |
| Tracking | CSV and Google Sheet (Apps Script webhook) | Visible to the team, free |
| Scheduling | `run_once.py` and Windows Task Scheduler | A real daily run; state persists between runs |
| Tests | pytest | Proves the safety rules |

## 3. Workflow

1. **Intake.** The role file holds the structured filters (years, locations, degree, title keywords, exclusions). The LLM turns the JD into titles, skills and three Boolean queries; a code fallback builds them if the model is unavailable.
2. **One-time approval.** Connection note, job message and follow-up (EN/AR, three apply methods) are fixed templates. Approval stores a fingerprint of the templates, apply link, FAQ and client visibility; any edit invalidates it and the agent refuses to send.
3. **Search.** Queries are generated and passed to the LinkedIn adapter (simulated here).
4. **Score and rank.** Hard filters in code (exclusions, years, location, degree, title, already contacted for any role), then a 0 to 100 rubric: 50 for meeting the must-haves, +15 target employer, +15 CPA/CMA (7 if in progress), +10 ERP, up to +10 skills overlap. The LLM writes a one-line reason from the given facts only.
5. **Connection request.** A note personalized from the profile (the most specific hook that fits the 200-character limit).
6. **Job message.** Sent after acceptance, matching the apply method: Native link, CV email address, or "reply here with your CV".
7. **Follow-up.** One follow-up if there is no reply 2 days after the job message; two days later the candidate is marked no response.
8. **Reply handling.** Rule-based: "no" always wins and stops everything; simple questions (location, working days, role type) are answered from a FAQ approved with the templates; anything else (salary, client name, unusual questions) goes to a human queue.
9. **Tracking.** One status per candidate (found, invited, connected, messaged, followed up, replied, applied, not interested, no response), an audit log, CSV export, Google Sheet sync and a dashboard with Pause, role status, Resolve and Mark applied.

The daily run repeats steps 3 to 9 per open role. Filled or On hold roles get no outbound messages; reopening resumes them. Roles for the same client share one candidate pool, so nobody is contacted for two roles.

## 4. LinkedIn approach, risks and mitigations

| Option | Main risk |
|---|---|
| Official APIs | As far as I know, search and messaging access is limited to approved partners |
| Third-party cloud automation tool | Breaks LinkedIn's terms; account-flagging risk; recurring cost |
| Browser agent on a logged-in session | Breaks the terms; fragile; detectable patterns |
| Agent prepares, recruiter sends | Safest, but conflicts with the minimal-human-time goal |

**What I built:** a `LinkedInAdapter` interface with a simulated implementation used for all testing and the demo, and a disabled stub for a real one that refuses to run without an explicit test-account confirmation. No real account is touched and nobody is contacted. **For production**, I would start with the official route if available, otherwise a dedicated account with the limits below and a human-send mode, and decide with Native's risk owner.

**Mitigations in code:** conservative caps, invitation ramp-up, random delays, active hours only, pause switch, no repeat contact, stop at the first "no". **Not yet built:** automatic pause on a LinkedIn warning or CAPTCHA, the first thing to add with a real adapter.

## 5. Rate limits (configurable in `config/limits.yaml`)

| Limit | Default | Reasoning |
|---|---|---|
| Invitations per day | 15, starting at 5 (+2 per day) | Warm-up avoids sudden spikes |
| Invitations per week | 80 | Under commonly reported community figures (about 100); not official numbers, so an assumption |
| Profile views per day | 60 | Well below automated-looking levels |
| Messages per day | 30 | Only accepted connections are messaged |
| Delay between actions | random 45 to 180 s | Human-like pacing |
| Active window | Sun to Thu, 9:00 to 18:00 Cairo | Egyptian working week |
| Connection note | 200 characters (300 with Premium) | Checked before sending |

A 40-candidate role therefore takes about 4 to 5 active days of invitations plus the follow-up window, as intended.

## 6. Message quality and privacy

Templates are fixed text with merge fields, so nothing about the role or client can be invented; role details come only from the approved summary and FAQ. Each connection note mentions something specific from the profile. A confidential client appears as "a Native client". English by default, Arabic optional (profile-detail hooks are English-only for now).

Only the fields needed for the role are stored (name, headline, score, status, timestamps, reply text). `.env`, `credentials*.json` and `data/` are git-ignored, the repository is private, and the Google Sheet is private with synthetic data only.

## 7. Safety tests

18 pytest tests pass. They prove: no duplicate invitation, message or follow-up; follow-up only after 2 days and only once; messaging stops at the first "no"; excluded companies are never contacted; the daily cap and ramp-up hold; weekends and the pause switch send nothing; On hold stops outreach and reopening resumes it; no candidate is pooled for two roles; notes fit the limit; state survives restarts; FAQ answers and escalation work.

## 8. Sample run (synthetic data, simulated LinkedIn)

Test role: Senior Accountant for a fictional client (Delta Foods, confidential), plus a Financial Analyst role for the same client to test cross-role de-duplication. 34 synthetic profiles: 12 strong, 10 medium, 4 too junior, 3 wrong field, 3 wrong city, 2 employed by the client. The ranked list is in `samples/ranked_output.csv`.

Over 10 active days (6 to 17 December 2026, Fridays and Saturdays skipped, each day a separate process): 22 invitations (ramp-up 5, 7, 9, 1), 12 accepted, 12 job messages, 7 replies (2 interested, 1 not interested, 2 questions answered from the FAQ, 2 salary questions escalated), 5 follow-ups, 5 marked no response, 0 duplicate messages, 0 candidates pooled for two roles, longest note 200 characters. Only 22 of the 34 profiles pass the hard filters, so the two roles exhausted the pool and the agent then idled. Acceptance and reply behavior come from fixed mock parameters (50% accept, 60% reply), **not** real-world rates.

## 9. Cost (50 candidates)

The prototype costs $0 (free Gemini tier, SQLite, Streamlit, Google Sheets). On the paid tier, `gemini-3.8-flash` is $0.75 per 1M input and $3.75 per 1M output tokens through 31 December 2026, doubling from 1 January 2027 (Google AI pricing page, December 2026). The LLM is used for 1 intake call and 5 batched reason calls: about 9,650 input and 2,450 output tokens, **about $0.016 per role** (about $0.033 from January). Calling the LLM for every step would cost about $0.27 per role. Reasoning tokens are billed as output and are not counted here; even at ten times the output the hybrid design is near $0.10. A LinkedIn automation tool, if chosen, is a separate monthly cost and is not estimated. Human time per role: one template approval.

## 10. Assumptions

1. The role, client (Delta Foods), links and job description are fictional, based on the brief's example.
2. LinkedIn is simulated; accept and reply behavior are mock parameters.
3. Candidate profiles are synthetic; company names are real, people are not.
4. Cairo time, working week Sunday to Thursday; note limit 200 characters.
5. Filled or On hold means no outbound messages at all, including follow-ups.
6. The agent cannot see website or email applications, so the team marks them in the dashboard; for the LinkedIn-chat method an "interested" reply simulates receiving a CV.
7. Hard-filter fields are entered in the role file as the structured intake.
8. A candidate pooled for one role is never pooled for another; the role processed first (alphabetical order) gets first pick.
9. Templates are fixed text by design; the LLM is optional.

## 11. Limitations and next steps

- A real adapter (or official integration) with automatic pause on warnings or CAPTCHA.
- Pending invitations never expire: 10 of the 22 invitations stayed pending for the whole run. A real agent should withdraw them after about two weeks and count them as no response.
- LLM fallback for unclear replies; real CV checking for the LinkedIn-chat method; Arabic detail hooks and native review of Arabic templates.
- Data retention: purge candidate data when a role is filled; role priorities when roles compete for candidates.
- **Production:** a small VM or container with a daily scheduler, a hosted database such as Postgres, authentication on the dashboard and secrets in a vault. Vercel does not fit this design (long-running dashboard, persistent state, scheduled jobs).