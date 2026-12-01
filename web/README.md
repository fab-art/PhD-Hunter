# PhD Hunter Web

Vite + React frontend. Deploy on Vercel with the project root set to `web`.

Set `VITE_API_URL` to the public Render API URL (for example, `https://phd-hunter-api.onrender.com`).

The academic profile, saved shortlist, and document drafts are browser-local. The Application Studio uses WebLLM in-browser; it does not send documents to the API. Opportunity matching is currently an explainable keyword-overlap baseline, not a verified eligibility decision or a semantic embedding score.
