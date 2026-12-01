# Presenting AIMA on Kubernetes

A step-by-step script for showing AIMA running on Google Kubernetes Engine (GKE), about
8 minutes. Each step shows one feature and why a trading firm would care about it.

Run every command in **PowerShell** from `C:\Dev\first_ai_agents`. How the cloud setup works is
in [k8s/README.md](../k8s/README.md).

---

## Before class (10 minutes, at home)

1. **Check that everything is up.** You should see one dashboard pod `1/1 Running`, the CronJob
   with `SUSPEND False`, and the disk `Bound`.

   ```bash
   kubectl get pods,cronjob,pvc
   ```

2. **Open the dashboard** and leave this window open for the whole presentation:

   ```bash
   kubectl port-forward service/aima-dashboard 8501:80
   ```

   Open http://localhost:8501 and check that the latest run shows. The first load warms it up.

3. **Open the Cloud Run demo** (https://aima-demo-403905416537.us-central1.run.app) in another
   browser tab and sign in, so you don't have to sign in live.

4. **Have screenshots ready in your slides** in case the classroom Wi-Fi blocks the connection.

---

## In class

### 1. "This is where AIMA lives"

```bash
kubectl get nodes
```

```bash
kubectl get pods -o wide
```

> "AIMA runs on Google Kubernetes Engine. This pod is the dashboard, running the container image
> we built from our code."

### 2. "Keys are never in the code"

```bash
kubectl describe secret aima-env
```

> "Our OpenAI and Alpaca keys live in a Kubernetes Secret. This shows the key names and sizes,
> never the values. Firms are audited on exactly this."

⚠️ **Never run `kubectl get secret aima-env -o yaml` on the projector.** It prints the keys
(base64-encoded, which anyone can decode).

### 3. "The records survive anything"

```bash
kubectl get pvc
```

> "The trade database lives on a persistent disk, separate from the app: every signal, order, and
> risk block. That's our audit trail."

### 4. Live run in the browser

At http://localhost:8501:

1. Type a question **without a ticker**, for example *"Should I buy Microsoft right now?"*, and
   leave the Stock box blank.
2. Click **Run agents**. AIMA reads the company from the question and asks you to confirm it.
   > "A beginner doesn't need to know that Microsoft is MSFT. AIMA finds it, and we confirm the
   > stock before anything runs, because researching the wrong stock is a real mistake."
3. Click **Run agents on MSFT**. Point out the six steps lighting up as each agent works.
4. When it finishes, walk through the **"Why the Advisor said …"** card: the four kinds of
   evidence, how they add up to the confidence score, and what happened next.

If the confidence clears your threshold, this places a real **paper** order. To make sure no
order is placed, move the threshold slider to 1.00 first.

### 5. "It heals itself"

```bash
kubectl delete pod -l component=dashboard
```

```bash
kubectl get pods -w
```

> "I just killed the app. Kubernetes notices and starts a replacement by itself."

Press **Ctrl+C** once the new pod shows `1/1 Running` (30 to 60 seconds). The port-forward window
will have stopped, so run the port-forward command from "Before class" again, then refresh the
browser. All the history is still there, because it lives on the disk, not in the pod.

### 6. "It runs every trading day on its own"

```bash
kubectl get cronjob aima-watchlist
```

```bash
kubectl get jobs
```

> "This CronJob runs our watchlist at 9:45 a.m. Central every weekday, with no laptop involved.
> These are its recent runs. It never retries automatically, because a retry could place an
> order twice."

**Don't trigger it live:** a run goes through the whole watchlist and places paper orders.

### 7. "Why only one copy?"

> "SQLite allows only one writer, and the disk attaches to one machine, so we run exactly one
> dashboard. To scale out, we'd move to a database like Postgres. That's on our future-work list."

### 8. The public demo on Cloud Run

Switch to the demo tab.

> "For sharing, we deploy a read-only copy to Cloud Run behind Google sign-in. It holds no API
> keys, so nobody can spend our credit or place trades through it."

---

## If something goes wrong

| Problem | Fix |
|---|---|
| The page stops loading | The port-forward window closed. Run the port-forward command again. |
| `kubectl` says it can't connect | Check the Wi-Fi, then try again. Use your screenshots if it keeps failing. |
| The pod shows `Pending` or `ContainerCreating` | Wait a minute: Autopilot may be starting a node. |
| The demo asks you to sign in | Sign in with an account on the allowlist. |
