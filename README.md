# Native AI Recruiter Agent

A working prototype of an AI recruiter that takes a job description, finds and ranks candidates, sends approved outreach, follows up, and tracks every candidate, with safety limits built in.

> **All candidate data is synthetic.** LinkedIn is replaced by a simulated adapter, so no real person is ever contacted. Company names are real; the people are not.

## What it does

1. **Intake:** job description + requirements become a structured search profile and Boolean queries.
2. **One-time approval:** connection note, job message and follow-up (EN/AR, 3 apply methods) are approved once per role. Editing any template or the apply link invalidates the approval.
3. **Search, score, rank:** hard filters (exclusions, years, location, degree, title) in code, then a transparent 0-100 rubric with a one-line reason.
4. **Daily loop:** connection requests, job messages after acceptance, one follow-up after 2 days, reply handling.
5. **Reply handling:** "no" stops everything; simple questions (location, working days, role type) are answered from an approved FAQ; anything else is escalated to a human.
6. **Tracking:** SQLite, CSV export, optional Google Sheet sync, Streamlit dashboard.

## Safety

- Configurable caps and pacing in `config/limits.yaml` (invites ramp up from 5/day to 15/day, weekly cap, profile-view and message caps, 45-180 s random delays, Sun-Thu 9:00-18:00 only).
- Pause switch and role status (Open / Filled / On hold) that the agent obeys.
- Hard rules are enforced in code, not prompts: no repeat messages, one follow-up only, stop at the first "no", exclusions, no candidate contacted for two roles.
- The real LinkedIn adapter is a disabled stub; the agent only runs against the mock.

## Setup (Windows PowerShell)

```powershell
git clone https://github.com/TarekkMuhammedd/Native-Technical-Task-AI-Recruiter-Agent
cd <repo-folder>
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # then add your free Gemini API key (aistudio.google.com)
```

The LLM is optional for the demo: without a key, intake uses a code-built search profile and reasons come from templates.

## Run

```powershell
$env:PYTHONPATH="src"
python scripts\generate_profiles.py                                   # 34 synthetic profiles
python scripts\run_search.py                                          # ranked list -> samples/ranked_output.csv
python scripts\approve_messages.py config\roles\senior_accountant.yaml   # type y (once per role)
python scripts\approve_messages.py config\roles\financial_analyst.yaml
python scripts\run_daily.py --days 14 --roles config\roles\senior_accountant.yaml config\roles\financial_analyst.yaml --target-count 10
streamlit run app\dashboard.py
pytest -q
```

Useful options for `run_daily.py`: `--pause-days 2,3` (pause switch), `--status-schedule "3:on_hold,6:open"` (role status changes), `--live-pacing` (really wait between actions).

## Google Sheets sync (optional)

Set `GOOGLE_SCRIPT_URL` and `GOOGLE_SCRIPT_SECRET` in `.env` (Apps Script web app), or use a service account (`credentials.json` + `GOOGLE_SHEET_ID`). Without either, CSV files are written to `samples/`.


## Run it daily (real clock)

`run_once.py` runs one day of the agent. State lives in `data/recruiter.db`, so separate runs continue where the last one stopped.

```powershell
python scripts\run_once.py --reset --now "2026-12-06 10:00"   # clean start (a Sunday)
python scripts\run_once.py --now "2026-12-07 10:00"           # next day, new process
```

Without `--now` it uses Cairo time and only acts on Sun-Thu, 9:00-18:00. To schedule it on Windows, create the task described in `run_agent.bat`:

```powershell
schtasks /Create /SC DAILY /TN "NativeRecruiterAgent" /ST 10:00 /TR "\"<full path to>\run_agent.bat\""
```

Log: `data/agent.log`. Pause or change a role's status from the dashboard (`streamlit run app\dashboard.py`), where the team also approves templates, resolves escalations and marks applications.

## Project structure

```
config/        limits.yaml, templates.yaml, roles/*.yaml
prompts/       LLM system prompts
src/recruiter/ intake, scoring, messaging, replies, orchestrator, safety, store, sheets, adapters/
scripts/       runners (search, approve, daily simulation, control, cost estimate)
app/           Streamlit dashboard
samples/       synthetic profiles and outputs
docs/          solution design, prompts, message templates
tests/         pytest suite
```

## Notes

- Role, client (Delta Foods), links and the job description are fictional test data.
- Secrets (`.env`, `credentials*.json`) and candidate data (`data/`) are git-ignored.