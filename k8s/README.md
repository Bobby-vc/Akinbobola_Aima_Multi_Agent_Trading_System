# Running AIMA on Google Cloud

AIMA runs in the Google Cloud project `aima-itai3378`, region `us-central1`, in two places:

| | Kubernetes (GKE Autopilot) | Cloud Run |
|---|---|---|
| What | The real app: dashboard + daily watchlist | A read-only demo |
| Data | `trading.db` and the filings index on a 10 GB persistent disk | A snapshot of `trading.db` copied into the image |
| API keys | Kubernetes Secret `aima-env`, made from `.env` | None |
| Who can open it | Only you, through `kubectl port-forward` | Google accounts on the allowlist (IAP) |

The dashboard and the database need a disk that lasts, which is why the real app runs on
Kubernetes. Cloud Run containers have no lasting disk, so Cloud Run hosts the read-only demo,
which needs no keys and changes nothing.

## Files

- `storage.yaml`: the persistent disk (PersistentVolumeClaim, ReadWriteOnce).
- `dashboard.yaml`: the dashboard Deployment (one replica, non-root, health checks) and a private Service.
- `watchlist.yaml`: the daily watchlist CronJob, weekdays at 9:45 a.m. Central. It shares the
  disk by running on the dashboard's node and never retries automatically (a retry could place
  orders twice). Active since December 1, 2026; the laptop's scheduled task is disabled.
- `kustomization.yaml`: the image to deploy. `kubectl apply -k k8s` applies everything.

## Everyday commands

Open the real dashboard (then go to http://localhost:8501):

```bash
kubectl port-forward service/aima-dashboard 8501:80
```

See what is running, and the watchlist's recent runs:

```bash
kubectl get pods,cronjob,jobs
```

Read the dashboard's or a watchlist run's output:

```bash
kubectl logs deployment/aima-dashboard
```

## Deploying a code change

Build the image in Cloud Build (`.gcloudignore` keeps `.env` and the database on your computer),
then restart the dashboard so it pulls the new image:

```bash
gcloud builds submit . --tag us-central1-docker.pkg.dev/aima-itai3378/aima/aima:latest --project aima-itai3378 --region us-central1
```

```bash
kubectl rollout restart deployment/aima-dashboard
```

The watchlist CronJob uses the new image on its next run.

## The daily watchlist runs in the cloud

Since December 1, 2026 the watchlist runs as the CronJob, and the laptop's Task Scheduler task
("AIMA daily watchlist") is disabled. The two must never both be on, or every ticker runs twice
and orders are placed twice. The cloud database is the record; the laptop's `trading.db` no longer
gets new runs.

To move it back to the laptop, pause the CronJob first, then turn the laptop task back on:

```bash
kubectl patch cronjob aima-watchlist --type=merge -p "{\"spec\":{\"suspend\":true}}"
```

```powershell
Enable-ScheduledTask -TaskName "AIMA daily watchlist"
```

To copy the cloud database to the laptop (for example, to look at it locally):

```bash
kubectl cp <dashboard pod>:/app/data/trading.db trading-cloud.db
```

Find the pod name with `kubectl get pods`.

## The read-only demo (Cloud Run)

URL: https://aima-demo-403905416537.us-central1.run.app

To refresh it with newer data, rebuild it from a folder holding only a copy of the database and
the demo Dockerfile (see `demo.Dockerfile`), then redeploy the `aima-demo` service.

To let someone in, add their Google account to IAP, and to the test users under
Google Auth Platform → Audience while the app is in Testing mode:

```bash
gcloud iap web add-iam-policy-binding --resource-type=cloud-run --service=aima-demo --region=us-central1 --project aima-itai3378 --member="user:THEIR_EMAIL" --role=roles/iap.httpsResourceAccessor
```

## Cost and shutting down

GKE Autopilot waives the cluster fee for one cluster, but the pods' CPU, memory, and disk are
billed (roughly $20 to $30 a month for the dashboard). Cloud Run scales to zero when nobody is
using the demo. To stop all charges after the semester:

```bash
gcloud container clusters delete aima --region us-central1 --project aima-itai3378
```

```bash
gcloud run services delete aima-demo --region us-central1 --project aima-itai3378
```

Deleting the cluster also deletes its disk and the database on it. Copy `trading.db` off first:
`kubectl cp <dashboard pod>:/app/data/trading.db trading-cloud.db`.
