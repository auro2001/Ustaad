#!/usr/bin/env bash
# Idempotent deploy of Ustaad to Cloud Run (Vertex AI + ADC via a dedicated service account).
#
#   PROJECT_ID=my-project REGION=us-central1 ./infra/deploy_cloud_run.sh
#
# Re-running is safe: every step either creates or updates. Nothing here contains real identifiers.
# Flags were written from Cloud Run docs knowledge; re-check them (see docs/UNVERIFIED.md).
set -euo pipefail

PROJECT_ID="${PROJECT_ID:?set PROJECT_ID}"
REGION="${REGION:?set REGION (a region that serves the Live model)}"
SERVICE="${SERVICE:-ustaad}"
REPO="${REPO:-ustaad}"
LIVE_MODEL="${LIVE_MODEL:-gemini-3.8-live}"
VERTEX_LOCATION="${VERTEX_LOCATION:-$REGION}"
SA_NAME="${SA_NAME:-ustaad-run}"
SA="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
TAG="${TAG:-$(date +%Y%m%d-%H%M%S)}"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/${SERVICE}:${TAG}"

gcloud config set project "$PROJECT_ID" >/dev/null

echo "== 1. Enable APIs (Vertex AI, Cloud Run, Cloud Build, Artifact Registry, Secret Manager)"
gcloud services enable aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com

echo "== 2. Artifact Registry repository"
gcloud artifacts repositories describe "$REPO" --location "$REGION" >/dev/null 2>&1 || \
  gcloud artifacts repositories create "$REPO" --repository-format docker --location "$REGION"

echo "== 3. Service account with the minimum Vertex AI role"
gcloud iam service-accounts describe "$SA" >/dev/null 2>&1 || \
  gcloud iam service-accounts create "$SA_NAME" --display-name "Ustaad Cloud Run"
gcloud projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$SA" \
  --role roles/aiplatform.user --condition None >/dev/null

echo "== 4. Demo token in Secret Manager (created once; rotate with 'gcloud secrets versions add')"
if ! gcloud secrets describe ustaad-demo-token >/dev/null 2>&1; then
  head -c 24 /dev/urandom | base64 | tr -d '/+=' | gcloud secrets create ustaad-demo-token --data-file=-
fi
gcloud secrets add-iam-policy-binding ustaad-demo-token --member "serviceAccount:$SA" \
  --role roles/secretmanager.secretAccessor >/dev/null

echo "== 5. Build the image (frontend + backend) with Cloud Build"
gcloud builds submit --config infra/cloudbuild.yaml --substitutions "_IMAGE=${IMAGE}" .

echo "== 6. Deploy"
# --timeout 3600: maximum request timeout (keeps WebSocket audio sessions open up to 60 min)
# --min-instances 1: no cold start during the demo (costs money while idle; set 0 afterwards)
# --session-affinity: reconnects land on the same instance (the SQLite file is per instance)
# --concurrency 20: each connection is a long-lived audio stream; keep per-instance load modest
# --max-instances 1: one instance keeps the demo knowledge base consistent (see DECISIONS.md)
gcloud run deploy "$SERVICE" \
  --image "$IMAGE" --region "$REGION" --service-account "$SA" \
  --allow-unauthenticated \
  --timeout 3600 --min-instances 1 --max-instances 1 --concurrency 20 --session-affinity \
  --cpu 1 --memory 1Gi --port 8080 \
  --set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=${PROJECT_ID},GOOGLE_CLOUD_LOCATION=${VERTEX_LOCATION},LIVE_MODEL=${LIVE_MODEL},LOG_LEVEL=INFO,DEBUG_TRANSCRIPTS=false" \
  --set-secrets "DEMO_AUTH_TOKEN=ustaad-demo-token:latest"

URL="$(gcloud run services describe "$SERVICE" --region "$REGION" --format 'value(status.url)')"
echo "== 7. Allow the service's own origin for CORS, then smoke test"
gcloud run services update "$SERVICE" --region "$REGION" --update-env-vars "ALLOWED_ORIGINS=${URL}" >/dev/null
curl -fsS "${URL}/healthz" && echo
echo
echo "Deployed: ${URL}"
echo "Open:     ${URL}/?token=\$(gcloud secrets versions access latest --secret ustaad-demo-token)"
echo "Remember: set --min-instances 0 after the demo to stop idle billing."
