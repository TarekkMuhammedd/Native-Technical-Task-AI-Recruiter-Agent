# Solution design: AI Recruiter Agent

**Author:** Tarek Mohamed · **Scope:** working prototype for Native's technical task. LinkedIn is simulated and all candidate data is synthetic.

## 1. Summary

The agent takes a role file (job description, must-haves, nice-to-haves, exclusions, target number, apply method), finds and ranks candidates, sends team-approved outreach through a LinkedIn adapter, follows up, handles replies and tracks every candidate. The team's only required step is approving the message templates once per role.

**Core design principle:** the language model never decides whether to send. Hard rules (caps, dedupe, one follow-up, stop at "no", exclusions) live in code and are tested. The model is used only where language helps, and the pipeline still works when it is unavailable.

## 2. Architecture

```mermaid
flowchart TD
  R[Role file + JD] --> I[Intake]
  I --> A{Templates approved?}
  A -- no --> W[Wait for the team]
  A -- yes --> S[Search via adapter]
  S --> F[Hard filters + rubric score]
  F --> C[Connection request]
  C --> J[Job message after accept]
  J --> U[Follow-up after 2 days]
  J --> P[Reply handling]
  U --> P
  P --> T[(SQLite tracking)]
  T --> D[Dashboard / CSV / Google Sheet]
  G[Safety layer: caps, pacing, hours, pause] --- C
  G --- J
  G --- U
```

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.14 | Fast to build, strong AI ecosystem |
| LLM | Gemini free tier (`gemini-3.8-flash`) | Free, as the task requires |
| Validation | Pydantic | Every model output is schema-checked |
| State | SQLite | One status per candidate, dedupe, audit log, zero setup |
| Config | YAML (roles, limits, templates) | The team edits config, not code |
| UI | Streamlit | Approval, pause, role status, stats, escalations |
| Tracking | CSV + Google Sheet (Apps Script webhook) | Visible to the team; free |
| Scheduling | `run_once.py` + Windows Task Scheduler | Real daily runs, state persists between runs |
| Tests | pytest | Proves the safety rules |

The LLM is slow on the free tier (about 25 to 80 s per call), so it is kept off the critical path: it is used for the intake search profile (1 call, cached) and one-line score reasons (batched, 10 candidates per call, cached). If it is down, a code-built search profile and template reasons are used.

## 3. Workflow, step by step

1. **Intake.** The role file holds structured fields (years, locations, degree, title keywords, exclusions). The LLM turns the JD into titles, skills and three Boolean queries; a deterministic fallback builds them from the same fields.
2. **One-time approval.** Connection note, job message and follow-up (EN/AR × 3 apply methods) are fixed templates. Approval is stored with a fingerprint of the templates, apply link, FAQ and client-visibility setting; editing any of them invalidates it and the agent refuses to send.
3. **Search.** Boolean queries are generated and passed to the adapter. The mock adapter ignores the query and returns profiles from a file.
4. **Score and rank.** Hard filters in code (exclusions, years, location, degree, title). Then a 0 to 100 rubric: 50 for meeting must-haves, +15 target employer, +15 CPA/CMA (7 if in progress), +10 ERP, up to +10 skills overlap. A one-line reason is written by the LLM from the given facts only, or by a template. Candidates already pooled for any role are excluded.
5. **Connection request.** A personalized note built from the approved template, using the most specific hook that fits the character limit (a profile detail, then title + company + certification). It never exceeds the limit (default 200).
6. **Job message.** Sent after acceptance, matching the apply method: Native link, CV email address, or "reply here with your CV".
7. **Follow-up.** One follow-up if there is no reply 2 days after the job message. Two days later the candidate is marked no response.
8. **Reply handling.** Rule-based classification (interested, not interested, question, unclear); "no" always wins and stops everything. Simple questions (location, working days, role type) are answered from an approved FAQ written from the JD; anything else (salary, client name, unusual questions) is escalated to a human queue.
9. **Tracking.** One status per candidate (found, invited, connected, messaged, followed up, replied, applied, not interested, no response), an audit log of every action, CSV export, optional Google Sheet sync and a dashboard.

**Daily run.** `run_once.py` repeats steps 3 to 9 for every open role. Filled or On hold roles get no outbound messages; reopening resumes them. Multiple roles for the same client share one candidate pool: nobody is pooled twice.

## 4. LinkedIn approach, risks and mitigations

| Option | Pros | Cons and risks |
|---|---|---|
| Official LinkedIn APIs | Compliant, stable | As far as I know, search, invitation and messaging access is limited to approved partners; needs verification and approval |
| Third-party cloud automation tool | Quick setup, built-in limits | Breaks LinkedIn's terms; shared infrastructure and account-flagging risk; recurring cost |
| Browser agent on a logged-in session | Free, flexible | Breaks the terms; fragile; detectable patterns; session security |
| Agent prepares, recruiter sends | Lowest risk | Conflicts with the "minimal human time" goal |

**What I built.** A `LinkedInAdapter` interface with a mock implementation used for all testing and the demo, and a disabled stub (`real_stub.py`) that refuses to run unless a test-account confirmation variable is set. No real account is touched, and no real person is contacted.

**Recommendation for production.** Decide with Native's risk owner. My suggestion is to start with the official route if available, otherwise a dedicated test or company account with the strict limits below, and to keep a human-send mode available. Every real action must pass through the same safety layer.

**Mitigations in code:** conservative caps; ramp-up of invitations from 5 per day by +2 per day; random 45 to 180 s delays; active hours only (Sun to Thu, 9:00 to 18:00 Cairo); pause switch; no repeat contact; stop at the first "no"; personalized, non-spammy notes. **Not yet built:** automatic pause on any LinkedIn warning or CAPTCHA, which is the first thing to add with a real adapter.

## 5. Rate limits (all configurable in `config/limits.yaml`)

| Limit | Default | Reasoning |
|---|---|---|
| Invitations per day | 15, ramping from 5 (+2 per day) | Warm-up avoids sudden spikes on a quiet account |
| Invitations per week | 80 | Kept below commonly reported community figures (about 100 per week); these are not official numbers, so treat them as assumptions |
| Profile views per day | 60 | Well below levels that look automated |
| Messages per day (job, follow-up, answers) | 30 | Messages only go to accepted connections, so the cap rarely binds |
| Delay between actions | random 45 to 180 s | Human-like pacing |
| Active window | Sun to Thu, 9:00 to 18:00 Cairo | Matches the Egyptian working week |
| Connection note length | 200 characters (300 with Premium) | Free-account limit; checked before sending |

A 40-candidate role therefore takes about 4 to 5 active days of invitations, plus the follow-up window. This is intended.

## 6. Message quality

- Templates are fixed and approved, so nothing about the role or client can be invented. Role details come only from the approved summary and FAQ.
- Each connection note mentions something specific from the candidate's profile.
- Client visibility is a setting: confidential roles say "a Native client".
- English by default, Arabic option (detail hooks are English-only for now).

## 7. Data privacy

Only the fields needed for the role are stored (name, headline, score, status, timestamps, reply text). Secrets and candidate data (`.env`, `credentials*.json`, `data/`) are git-ignored; the repo is private; the Google Sheet is private and holds synthetic data only. A purge of a role's candidate data after it is filled is a planned addition.

## 8. Safety rules and how they are tested

| Rule | Test |
|---|---|
| No duplicate invitation, job message or follow-up | `test_no_duplicate_messages_per_role` |
| Follow-up only after 2 days, once | `test_follow_up_only_after_two_days` |
| Stop at the first "not interested" | `test_stops_messaging_after_not_interested` |
| Exclusions never contacted | `test_excluded_company_never_contacted` |
| Daily cap and ramp-up | `test_daily_invite_cap_and_ramp_up` |
| Weekend or paused sends nothing | `test_weekend_and_pause_send_nothing` |
| On hold stops, reopen resumes | `test_on_hold_stops_outreach_and_reopen_resumes` |
| One candidate, one role | `test_two_roles_never_share_a_candidate` |
| Notes fit the limit | `test_notes_fit_linkedin_limit` |
| State survives restarts | `test_state_survives_restarts` |
| FAQ answers and escalation | `tests/test_replies.py` |

Result: 18 passed.

## 9. Sample run (synthetic data, simulated LinkedIn)

Test role: Senior Accountant for a fictional client (Delta Foods, confidential), plus a second Financial Analyst role for the same client to test cross-role dedupe. 34 synthetic profiles: 12 strong, 10 medium, 4 too junior, 3 wrong field, 3 wrong city, 2 employed by the client. The ranked list is in `samples/ranked_output.csv`. Over 10 active days (6 to 17 December 2026, Fridays and Saturdays skipped, each day a separate process): 22 invitations (10 for Financial Analyst, 12 for Senior Accountant) sent over four days under the ramp-up (5, 7, 9, 1), 12 accepted, 12 job messages, 7 replies (2 interested, 1 not interested, 2 questions answered from the FAQ, 2 salary questions escalated to a human), 5 follow-ups for candidates who did not reply, and 5 marked no response. 2 conversations were escalated, 0 applications were recorded (the team marks website and email applications in the dashboard), and 0 candidates were pooled for two roles. There were 0 duplicate invitations, messages or follow-ups, and the longest connection note was 200 characters. 22 of the 34 profiles pass the hard filters, so the two roles (targets 10 and 20) exhausted the pool and the agent then idled. Acceptance and reply behavior come from fixed mock parameters (50% accept, 60% reply), **not** real-world rates, so these rates say nothing about LinkedIn performance.

## 10. Cost estimate (50 candidates)

The prototype itself costs $0: it uses the Gemini API free tier (rate-limited), SQLite, Streamlit, Google Sheets and a simulated LinkedIn.

On the paid tier, `gemini-3.8-flash` is priced at $0.75 per 1M input tokens and $3.75 per 1M output tokens through 31 December 2026, and $1.50 / $7.50 from 1 January 2027 (Google AI pricing page, December 2026). By design the LLM is used only for the intake search profile (1 call) and batched one-line score reasons (5 calls of 10 candidates), about 9,650 input and 2,450 output tokens per 50-candidate role: **about $0.016 per role** at the introductory price and about $0.033 from January 2027. An alternative that called the LLM for scoring, every message and every reply classification would use about 211k input and 28k output tokens: about $0.27 per role now, about $0.53 from January. Reasoning tokens are billed as output and are not counted in these figures; even at ten times the output, the hybrid design stays near $0.10 per role.

A LinkedIn automation tool, if one is chosen, is a separate monthly subscription and is not estimated here. Human time per role: one template approval (about 10 minutes).

## 11. Assumptions

1. The role, the client (Delta Foods), links and the JD are fictional, based on the example in the brief.
2. LinkedIn is simulated; accept and reply behavior are mock parameters.
3. All candidate profiles are synthetic; company names are real, people are not.
4. Cairo time, working week Sun to Thu.
5. The note limit is 200 characters (free account), configurable.
6. Filled or On hold means no outbound messages at all, including follow-ups.
7. "No response" is set 2 days after the follow-up.
8. The agent cannot see website or email applications, so the team marks them applied in the dashboard. For the LinkedIn-chat method, an "interested" reply simulates receiving a CV.
9. Hard-filter fields (years, locations, degree, title keywords) are entered in the role file as the structured intake, not extracted by the LLM.
10. A candidate pooled for one role is never pooled for another (first role wins).
11. Templates are fixed text with merge fields, by design, so they cannot invent facts.
12. The LLM is optional; without it the system uses code-built queries and template reasons.
13. Pending invitations never expire: 10 of the 22 invitations stayed pending for the whole run. A real agent should withdraw invitations after about two weeks and count them as no response.

## 12. Limitations and next steps

- A real adapter (or official integration) with automatic pause on warnings or CAPTCHA.
- A real CV or attachment check for the LinkedIn-chat method.
- LLM fallback for unclear replies, and replies that arrive after an auto-answer.
- Arabic detail hooks and native-speaker review of Arabic templates.
- Data retention: purge candidate data when a role is filled.
- **Production deployment:** a small VM or container with a daily scheduler, a hosted database such as Postgres, authentication on the dashboard, and secrets in a vault. Vercel does not fit this design (long-running dashboard, persistent state, scheduled long jobs).