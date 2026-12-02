# Solution design: AI Recruiter Agent

**Tarek Mohamed** · Working prototype for Native's technical task. LinkedIn is simulated and all candidate data is synthetic.

## 1. Summary and design principle

Given a role file (job description, must-haves, nice-to-haves, exclusions, target number, apply method), the agent finds and ranks candidates, sends team-approved outreach, follows up, handles replies and tracks everyone, every day, until the role is Filled or On hold. The only required human step is approving the message templates once per role.

**Principle: the model never decides whether to send.** Caps, de-duplication, the single follow-up, stop-at-"no" and exclusions are rules in code, covered by tests. The LLM only helps with language (intake and score reasons), and the pipeline still runs without it.

## 2. Architecture and tools

Flow: Role file → Intake → Template approval → Search → Filter and score → Connection request → Job message → Follow-up → Reply handling → Tracking. Every send passes a safety layer (caps, pacing, hours, pause switch).

Tools: **Python 3.14**; **Gemini free tier** (`gemini-3.8-flash`, slow at 25 to 80 s per call, so used only for intake and batched score reasons, and cached); **Pydantic** (schema-checked outputs); **SQLite** (statuses, de-duplication, audit log); **YAML** config (roles, limits, templates); **Streamlit** dashboard; **CSV and Google Sheet** (Apps Script webhook); `run_once.py` with **Windows Task Scheduler** (a real daily run, state persists between runs); **pytest**.

## 3. Workflow

1. **Intake:** the role file holds the structured filters; the LLM turns the JD into titles, skills and Boolean queries (a code fallback does it if the model is down).
2. **One-time approval:** the connection note, job message and follow-up (EN/AR, three apply methods) are fixed templates. Approval stores a fingerprint of templates, link, FAQ and client visibility, so any edit cancels it.
3. **Search:** queries go to the LinkedIn adapter (simulated here).
4. **Score and rank:** hard filters in code (exclusions, years, location, degree, title, already contacted for any role), then a 0 to 100 rubric: 50 for meeting the must-haves, +15 target employer, +15 CPA/CMA, +10 ERP, up to +10 skills. A one-line reason is written from the given facts only.
5. **Connection request:** a note of at most 200 characters with the most specific profile detail that fits.
6. **Job message:** after acceptance, matching the apply method (Native link, CV email, or CV in the chat).
7. **Follow-up:** one, if no reply 2 days after the job message; then marked no response.
8. **Reply handling:** "no" always wins and stops everything; simple questions (location, working days, role type) are answered from the approved FAQ; anything else (salary, client name) goes to a human queue.
9. **Tracking:** one status per candidate, an audit log, CSV, Google Sheet and a dashboard (Pause, role status, Resolve, Mark applied).

Roles for the same client share one candidate pool, so nobody is contacted about two roles. Filled or On hold roles send nothing; reopening resumes them.

## 4. LinkedIn approach, risks and mitigations

The options are official APIs (as far as I know, limited to approved partners), third-party cloud tools and browser agents (both break LinkedIn's terms and risk account restrictions; tools add cost), or an agent that prepares while a recruiter sends (safest, but against the minimal-human-time goal). **I built** a `LinkedInAdapter` interface with a simulated implementation for all testing and the demo, and a disabled stub for a real one that refuses to run without an explicit test-account confirmation. No real account is touched. **For production** I would use the official route if available, otherwise a dedicated account with the limits below and a human-send mode, decided with Native's risk owner. **Mitigations in code:** conservative caps, invitation ramp-up, random delays, active hours only, pause switch, no repeat contact. **Not yet built:** automatic pause on a LinkedIn warning or CAPTCHA.

## 5. Rate limits (configurable in `config/limits.yaml`)

| Limit | Default | Reasoning |
|---|---|---|
| Invitations per day | 15, starting at 5 (+2 per day) | Warm-up avoids spikes |
| Invitations per week | 80 | Under commonly reported figures (about 100); not official, so an assumption |
| Profile views per day | 60 | Well below automated-looking levels |
| Messages per day | 30 | Only accepted connections are messaged |
| Delay between actions | random 45 to 180 s | Human-like pacing |
| Active window | Sun to Thu, 9:00 to 18:00 Cairo | Egyptian working week |

A 40-candidate role therefore takes about 4 to 5 active days of invitations plus the follow-up window, as intended.

## 6. Message quality, privacy and tests

Templates are fixed text with merge fields, so nothing about the role or client can be invented; each note mentions something specific from the profile; a confidential client appears as "a Native client"; English by default, Arabic optional. Only fields needed for the role are stored; `.env`, credentials and `data/` are git-ignored, the repository is private, and the Sheet holds synthetic data only. **18 pytest tests pass**, covering duplicates, the single follow-up, stop at "no", exclusions, caps and ramp-up, pause and weekends, On hold and reopen, no candidate in two roles, note length, restart persistence, and FAQ answers and escalation.

## 7. Sample run (synthetic data, simulated LinkedIn)

Test role: Senior Accountant for a fictional client (Delta Foods, confidential), plus a Financial Analyst role for the same client. 34 synthetic profiles; 22 pass the hard filters (the others are too junior, wrong field, wrong city or employed by the client). Ranked list: `samples/ranked_output.csv`. Over 10 active days (6 to 17 December 2026, each day a separate process): 22 invitations (ramp-up 5, 7, 9, 1), 12 accepted, 12 job messages, 7 replies (2 interested, 1 not interested, 2 answered from the FAQ, 2 salary questions escalated), 5 follow-ups, 5 no response, 0 duplicate messages, 0 candidates in two roles, longest note 200 characters. Acceptance and reply behavior come from fixed mock parameters, **not** real-world rates.

## 8. Cost (50 candidates)

The prototype costs $0 (free Gemini tier, SQLite, Streamlit, Google Sheets). On the paid tier, `gemini-3.8-flash` is $0.75 / $3.75 per 1M input / output tokens through 31 December 2026, doubling in January 2027 (Google AI pricing page, December 2026). The LLM is used for 1 intake call and 5 batched reason calls (about 9,650 input and 2,450 output tokens): **about $0.016 per role**; reasoning tokens are billed as output and not counted. A LinkedIn tool, if chosen, is a separate monthly cost, not estimated. Human time per role: one template approval.

## 9. Assumptions

1. The role, client (Delta Foods), links and JD are fictional, based on the brief's example; profiles are synthetic (real company names, invented people).
2. LinkedIn is simulated; accept and reply behavior are mock parameters.
3. Cairo time, working week Sunday to Thursday, note limit 200 characters.
4. Filled or On hold means no outbound messages at all, including follow-ups.
5. The agent cannot see website or email applications, so the team marks them in the dashboard; for the LinkedIn-chat method an "interested" reply simulates receiving a CV.
6. Hard-filter fields are entered in the role file as the structured intake.
7. A candidate pooled for one role is never pooled for another; the role processed first gets first pick.

## 10. Limitations and next steps

- A real adapter or official integration, with automatic pause on warnings or CAPTCHA.
- Pending invitations never expire (10 of 22 stayed pending in the run); a real agent should withdraw them after about two weeks.
- LLM fallback for unclear replies, real CV checking, Arabic detail hooks, data purge when a role is filled.
- **Production:** a small VM or container with a daily scheduler, Postgres, dashboard authentication and a secrets vault. Vercel does not fit (long-running dashboard, persistent state, scheduled jobs).