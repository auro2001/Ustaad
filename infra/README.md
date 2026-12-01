# Deploying Ustaad to Cloud Run

One container serves the API, the `/ws` WebSocket and the built React app. Cloud Run gives HTTPS and
WSS, which the browser needs for microphone access.

## Prerequisites

- A Google Cloud project with billing enabled, and the `gcloud` CLI logged in (`gcloud auth login`).
- A region that serves `gemini-3.8-live` on Vertex AI. I could not verify the region list; check the
  Vertex AI Live API page before deploying (see `docs/UNVERIFIED.md`).

## Deploy

```bash
PROJECT_ID=your-project REGION=us-central1 ./infra/deploy_cloud_run.sh
```

The script is idempotent. It:

1. enables the Vertex AI, Cloud Run, Cloud Build, Artifact Registry and Secret Manager APIs;
2. creates an Artifact Registry repo;
3. creates a service account that has only `roles/aiplatform.user`. The app uses Application Default Credentials, so no key file is involved;
4. creates the `ustaad-demo-token` secret and grants the service account access to it;
5. builds `backend/Dockerfile` with Cloud Build (`infra/cloudbuild.yaml`);
6. deploys with a 3600 s request timeout, 1 minimum instance, session affinity and concurrency 20, and reads secrets from Secret Manager;
7. sets `ALLOWED_ORIGINS` to the service URL and runs a smoke test against `/healthz`.

Open `https://<service-url>/?token=<demo token>`. The page stores the token in localStorage.

## Smoke test on the deployed URL

1. `curl https://<url>/healthz` should return `{"ok": true, ...}`.
2. Open the page on a phone, press Start and allow the microphone. Say "Printer LP-50 ka label blank aa raha hai". You should see the sources and the latency badge update.
3. Run the 7 steps in `docs/DEMO_SCRIPT.md`.

## Notes and limits

- **State is per instance and ephemeral.** SQLite lives in `/tmp`, which is in-memory on Cloud Run.
  A new revision or instance starts from the seed graph, so `--max-instances 1` keeps the demo
  consistent. For production, move the graph to Cloud SQL (Postgres) or AlloyDB. The `Store`
  class is the only module to change.
- Set `--min-instances 0` after the demo to stop idle billing.
- Logs are JSON on stdout (Cloud Logging parses `severity`). They carry a session id on each line and
  contain no audio or transcripts unless `DEBUG_TRANSCRIPTS=true`.
