# ai-customer-support

An email support bot for a made-up store called Harbor & Pine (paddle boards and flat-pack shelving). Customers email a Gmail inbox, and the bot either answers from the store's knowledge base or hands the email to a human.

I built this to learn how agentic AI actually works in a real setup: tools, structured outputs, guardrails, and evals. Not just a chatbot in a notebook, but something that reads real email and sends real replies. I followed Datalumina's customer support automation course as a base and changed things along the way, mainly running it on Groq's free models instead of a paid API.

## How it works

1. A poller checks the inbox every 30 seconds.
2. Guards skip anything the bot should never reply to: its own mail, out-of-office auto-replies, newsletters. Without these, two bots can end up emailing each other forever.
3. Each email is claimed in Postgres first, so it never gets processed twice, even if the poller crashes halfway.
4. A small model classifies the email (which product, and does a human need to see it: refunds, angry customers, "call me", etc).
5. A bigger model reads the relevant knowledge base sections through tools and drafts a reply as structured output.
6. Plain Python makes the final call. The model only reports facts like "damaged panels, order number given, 1 part". The code decides what that means (ship panels, ask for details, escalate). The model never decides to ship anything or promise a refund.
7. The reply goes out in the same Gmail thread. Escalated threads get a `needs-human` label and a short "a colleague will get back to you" note.

Everything (events, tickets, messages, knowledge base) is stored in Supabase.

## Stack

- Python 3.13, uv
- Gmail API (OAuth refresh token)
- Supabase Postgres, psycopg
- Pydantic AI for the agent, tools and structured output
- Groq: `openai/gpt-oss-20b` as the classifier, `openai/gpt-oss-120b` as the agent
- pydantic-evals for the eval set
- FastAPI (only a health check for now)

## Project layout

```
app/
  poller.py       loop that checks Gmail
  pipeline.py     what happens to one email
  guards.py       mail the bot must never answer
  gmail.py        Gmail client and helpers
  db.py           all the SQL
  ai/
    classifier.py small model, triage
    agent.py      big model + knowledge base tools
    rules.py      replacement rules in plain Python
    decide.py     classifier -> agent -> rules
knowledge_base/   the store's info as markdown, seeded into Supabase
evals/            18 test emails with the expected answer
playground/       try the AI without sending email
supabase/         migration
scripts/          OAuth token, Gmail check, knowledge base seeding
```

## Evals

18 realistic emails, each with the section and action a person would pick (reply or escalate). Latest run on Groq: 35 of 36 checks passed. The one miss was a "wrong colour delivered" email that got filed under returns instead of shelving, but it still escalated to a human, so the customer outcome was right.

The free tier only allows 8k tokens a minute on the small model, so the eval runner goes one email at a time and waits and retries when it gets rate limited.

## Things that went wrong (and what I learned)

- **Gmail API 403**: OAuth worked fine but the Gmail API itself wasn't enabled in the Google Cloud project. Two separate steps.
- **My test replied to a no-reply address**: the newest email in the inbox was an automated one from Google. Good reminder of why the guards exist.
- **Database URL broke**: my password had an `@` in it, so the URL parser read half the password as the hostname. URL-encode your passwords.
- **Playground script hung forever**: no error, no output. Ran the classifier alone (fine), then the agent alone (fine), then removed `nest_asyncio.apply()` and it worked. Now it only applies when there's already an event loop running (interactive window).
- **Rate limits**: first eval run with 4 at a time, 16 of 18 cases errored out on Groq's free tier.
- **Same email, different answer**: the cracked panel email got classified as shelving once and returns another time. That's why every risky path ends with a human and the business rules live in code, not in the prompt.

## Running it

```bash
uv sync
cp .env.example .env    # fill in your own keys

supabase link --project-ref <your-ref>
supabase db push --remote
uv run python -m scripts.seed_knowledge_base

uv run watchfiles "python -m app.poller" app .env   # the bot
uv run python playground/try_pipeline.py            # test without email
uv run python -m evals.run_evals                    # run the evals
```

You need a Google Cloud project with the Gmail API enabled and an OAuth client (`scripts/get_refresh_token.py` gets the refresh token), a Supabase project, and a Groq API key.

## Next

- Admin dashboard to see tickets and approve the proposed actions
- Deploy with Docker
- Evals for reply quality, not just section and action
