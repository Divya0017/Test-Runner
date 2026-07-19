# Test Runner

This project accepts a public GitHub repository, discovers pytest tests, lets the
user select tests, executes them, and stores each result in a database.

It is intentionally small: **Streamlit + Flask + SQLAlchemy**. There is no Redis
or application queue. Tests run locally by default, or asynchronously in Tekton
when `EXECUTION_PROVIDER=tekton`.

## What each button does

1. **Scan** clones the current commit and finds pytest test functions using Python's AST.
2. **Generate** sends a bounded, secret-filtered set of repository files to OpenAI
   and stores structured pytest tests after validating their paths and syntax.
3. **Execute** runs selected tests locally or creates an idempotent Tekton PipelineRun.

## Idempotency

Before execution, the API hashes the repository URL, exact commit SHA, sorted test
IDs, execution provider, and pipeline version. `test_run.idempotency_key` has a
database unique constraint. Therefore, the same request triggers only one local
run or Tekton PipelineRun, including when two users click Execute together.

## Run locally

Python 3.11 or newer and Git are recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

In a second terminal:

```bash
source .venv/bin/activate
streamlit run streamlit_app.py
```

Open `http://localhost:8501`. SQLite is used automatically for the easiest demo.
The Flask API runs on `http://127.0.0.1:5050`; port 5050 avoids the macOS
AirPlay Receiver service that often occupies port 5000.

## Two user-facing applications

| Application | URL | Purpose |
|---|---|---|
| Test Runner | `http://localhost:8501` | Scan repositories and execute tests |
| Portal | `http://127.0.0.1:5001` | Flask login and dashboard application |

Port `5050` is an internal API used by Streamlit. It is not a third application.
Opening it in a browser redirects to the Test Runner.

To use PostgreSQL instead:

```bash
export DATABASE_URL='postgresql+psycopg://postgres:password@localhost/test_runner'
python app.py
```

## Tekton execution

The `tekton/` directory contains the Task, Pipeline, Trigger, and RBAC resources.
The Flask application calls a Tekton EventListener; the PipelineRun then downloads
the selected-test bundle, runs each pytest node, and posts results back to Flask.

Apply the resources in this order:

```bash
kubectl apply -f tekton/rbac.yaml
kubectl apply -f tekton/pipeline.yaml
kubectl apply -f tekton/triggers.yaml
```

The example RBAC uses the `default` namespace and the standard EventListener
ClusterRoles installed by Tekton Triggers. Change the namespace in
`tekton/rbac.yaml` when deploying elsewhere.

Create one callback token. Use the same value in the Kubernetes Secret and the
Flask `CI_CALLBACK_TOKEN` environment variable:

```bash
kubectl create secret generic srija-ci-callback --from-literal=token='replace-with-a-long-random-value'
```

Example Flask configuration when Flask and Tekton run in the same Kubernetes
namespace:

```env
EXECUTION_PROVIDER=tekton
PIPELINE_VERSION=v1
TEKTON_EVENT_URL=http://el-srija-test-listener.default.svc.cluster.local:8080
TEKTON_NAMESPACE=default
TEKTON_DASHBOARD_URL=https://tekton.example.com
PUBLIC_API_URL=http://srija-api.default.svc.cluster.local:5050
CI_CALLBACK_TOKEN=replace-with-the-same-long-random-value
```

`PUBLIC_API_URL` must be reachable from the Tekton Task pod; `localhost` will not
work from inside the cluster. Keep the EventListener private or protect it at the
ingress. `TEKTON_EVENT_TOKEN` is optional and is sent as a bearer token when your
ingress validates one.

Tekton execution states are:

```text
queued -> running -> completed
                  -> failed
```

Opening the selected-test bundle changes the run from queued to running. The final
callback is idempotent, so a repeated callback updates the same saved results.

## Demo target project

`sample_flask_project/` is a separate Flask login/dashboard application with a
realistic authentication test suite. Put that folder in its own public GitHub repository, then paste
its URL into Streamlit.

Start the portal in a third terminal:

```bash
source .venv/bin/activate
python sample_flask_project/app.py
```

Then open `http://127.0.0.1:5001`.

You can also run its tests directly:

```bash
cd sample_flask_project
pytest -q
```

## Run with Docker and Tekton locally

Enable Kubernetes in Docker Desktop first. Then install Tekton and expose its
EventListener to the API container:

```powershell
.\tekton\setup-local.ps1
```

In a second terminal, build and start the API and Streamlit containers:

```powershell
docker compose up --build
```

Open `http://localhost:8501`. The API container joins Docker Desktop's `kind`
network and calls the local EventListener through its NodePort. The Compose configuration uses the same local
callback token as `setup-local.ps1`; pass `-CallbackToken` and set the
`CI_CALLBACK_TOKEN` environment variable to the same value to override it.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Health check |
| POST | `/api/scan` | Scan a GitHub repository |
| POST | `/api/generate` | Generate and save validated AI tests |
| GET | `/api/generator-status` | Check whether AI generation is configured |
| POST | `/api/execute` | Execute selected tests once |
| GET | `/api/dashboard` | Read dashboard totals and recent runs |
| GET | `/api/projects` | List scanned repositories |
| GET | `/api/runs` | List saved execution history |
| GET | `/api/runs/<id>` | Read a saved run |
| GET | `/api/tests/<id>` | Read the stored source code for a test case |
| GET | `/api/database` | Read all database tables for the local viewer |
| GET | `/api/ci/runs/<id>/bundle` | Protected test bundle for Tekton |
| POST | `/api/ci/runs/<id>/callback` | Protected Tekton status/result callback |

## Streamlit views

- **Dashboard** shows project, run, pass, and failure counts.
- **New Test Run** supports test search, source filtering, and selected execution.
- **Run History** filters saved runs, opens full logs, and exports CSV reports.
- **Projects** summarizes every scanned repository and its latest result.
- **Database** displays every table, row, generated test, and execution output.

## Deliberate limitations

- Public GitHub repositories only.
- Local execution uses dependencies installed in the Flask environment.
- Tekton installs the target repository's root `requirements.txt` before pytest.
- The supplied Tekton task uses a general Python image for clarity; production
  environments should replace it with an approved, prebuilt runner image.
- Only run repositories you trust. Production execution should use an isolated container.
