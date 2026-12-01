# PhD Hunter Platform Architecture

This repository preserves the original Python command-line application and adds a hosted application.

- `web/`: React + Vite frontend for Vercel.
- `api/`: FastAPI service for Render.
- `phd_hunter/`: existing academic and LinkedIn scraper modules.

## Deployments

### Render API
- Repository: `fab-art/PhD-Hunter`
- Branch: `feat/full-platform-vercel-render`
- Build: `pip install -r requirements-api.txt`
- Start: `uvicorn api.main:app --host 0.0.0.0 --port $PORT`
- Health check: `/health`

### Vercel frontend
- Repository: `fab-art/PhD-Hunter`
- Root directory: `web`
- Framework: Vite
- Build: `npm run build`
- Environment: `VITE_API_URL=https://<render-service>.onrender.com`

## Privacy and limitations
Academic profile, saved opportunities, and drafts are kept in browser local storage. The WebLLM application editor runs locally in the browser. No cloud model key or document upload is configured. The current relevance score is an explainable keyword-overlap baseline; it must not be treated as a funding or admissions eligibility decision. Scraping is subject to source availability and each source's terms. LinkedIn credential-based scraping is not enabled in the hosted API.

## License
The upstream GPL-3.0 license and attribution notices remain in force.
