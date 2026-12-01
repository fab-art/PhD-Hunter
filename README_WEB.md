# PhD Hunter — Opportunity Intelligence

A Next.js application alongside the original Python CLI. The web application contains a dashboard, opportunity discovery interface, editable academic profile, transparent relevance hints, saved listings, application tracker, local WebLLM document editor and email OTP entry point.

## Frontend

Set Vercel Root Directory to `web`. Copy `web/.env.example` to `.env.local`, then run:

```sh
cd web && npm install && npm run dev
```

The current dashboard data is explicitly illustrative. Do not treat sample listings or dates as live opportunities. Local WebLLM requires WebGPU and downloads model files to the browser cache on first use. CV/document text is passed only to the local model, with no cloud fallback.

## API

```sh
cd api && pip install -r requirements.txt && uvicorn main:app --reload
pytest
```

Deploy `api/Dockerfile` as a separate persistent service (e.g. Railway), set CORS_ORIGINS to the deployed frontend origin. Public-page HTML and availability change over time; source scraping is best-effort and must respect each source's terms. LinkedIn authenticated scraping is deliberately excluded from hosted search.

## Supabase

Create a dedicated project for PhD Hunter and apply `supabase/migrations/202612010001_initial_schema.sql`. Configure email OTP in Supabase Auth and set the public URL and anon key in Vercel. Never expose a service-role key in browser code. The migration enables RLS and restricts records to their owner.

## Matching and privacy

The current sample match indicator is a lightweight lexical/funding relevance hint, not an embedding model, admissions probability or formal eligibility decision. Add explicit degree, GPA, citizenship and language checks only from verified official listing requirements. User profile currently remains in browser memory until persistence is wired. Preserve GPL-3.0 licensing and attribution for original project components.