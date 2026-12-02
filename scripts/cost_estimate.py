# PLACEHOLDERS: replace from the provider's pricing page before presenting.
PRICE_IN_PER_M = 0.75      # USD per 1M input tokens (introductory price through 31 Dec 2026; 1.50 from 1 Jan 2027)
PRICE_OUT_PER_M = 3.75     # USD per 1M output tokens (7.50 from 1 Jan 2027)
TOOL_MONTHLY_USD = 0.0     # LinkedIn automation tool subscription (fill from vendor page)
ROLE_CALENDAR_DAYS = 12    # ~6 active days of invites + follow-up window

N = 50
BATCH = 10


def cost(tin, tout):
    return tin / 1e6 * PRICE_IN_PER_M + tout / 1e6 * PRICE_OUT_PER_M


# This project: LLM only for intake (1 call) and batched one-line reasons.
# Messages are templates, scoring is a rubric, reply handling is rules.
batches = -(-N // BATCH)
hybrid_in = 900 + batches * 1750
hybrid_out = 450 + batches * 400

# Alternative: an LLM call for every step of every candidate.
per_in = 1200 + 900 + 900 + 700 + 500     # score, note, job msg, follow-up, reply class
per_out = 120 + 80 + 200 + 100 + 60
llm_in = 900 + N * per_in
llm_out = 450 + N * per_out

tool = TOOL_MONTHLY_USD * ROLE_CALENDAR_DAYS / 30
print(f"Estimate for {N} candidates (tokens are rough, excluding retries)\n")
print(f"{'Design':32}{'in tokens':>11}{'out tokens':>12}{'AI cost':>10}")
for name, a, b in (("This project (hybrid)", hybrid_in, hybrid_out),
                   ("LLM for every step", llm_in, llm_out)):
    print(f"{name:32}{a:>11,}{b:>12,}{cost(a, b):>9.3f}$")
print(f"\nLinkedIn tool share for the role: {tool:.2f}$ (placeholder)")
print("Prototype as built: 0$ (free Gemini tier, SQLite, Streamlit, Google Sheets, mock LinkedIn)")
print("Human time per role: one template approval (about 10 minutes)")