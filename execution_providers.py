from dataclasses import dataclass

import requests


@dataclass
class ExecutionRequest:
    run_id: int
    repository_url: str
    commit_sha: str
    test_ids: list[int]


class LocalExecutionProvider:
    name = "local"
    asynchronous = False

    def __init__(self, executor):
        self.executor = executor

    def execute(self, request_data, test_cases):
        return self.executor(
            request_data.repository_url,
            request_data.commit_sha,
            test_cases,
        )


class TektonExecutionProvider:
    name = "tekton"
    asynchronous = True

    def __init__(self, config):
        self.event_url = config.get("TEKTON_EVENT_URL", "").strip()
        self.event_token = config.get("TEKTON_EVENT_TOKEN", "").strip()
        self.public_api_url = config.get("PUBLIC_API_URL", "").rstrip("/")
        self.callback_token = config.get("CI_CALLBACK_TOKEN", "").strip()
        self.dashboard_url = config.get("TEKTON_DASHBOARD_URL", "").rstrip("/")
        self.namespace = config.get("TEKTON_NAMESPACE", "default").strip()

    def trigger(self, request_data):
        missing = []
        if not self.event_url:
            missing.append("TEKTON_EVENT_URL")
        if not self.public_api_url:
            missing.append("PUBLIC_API_URL")
        if not self.callback_token:
            missing.append("CI_CALLBACK_TOKEN")
        if missing:
            raise RuntimeError(
                "Tekton configuration is incomplete: " + ", ".join(missing)
            )

        pipeline_run_name = f"srija-run-{request_data.run_id}"
        payload = {
            "run_id": str(request_data.run_id),
            "pipeline_run_name": pipeline_run_name,
            "repository_url": request_data.repository_url,
            "commit_sha": request_data.commit_sha,
            "bundle_url": (
                f"{self.public_api_url}/api/ci/runs/{request_data.run_id}/bundle"
            ),
            "callback_url": (
                f"{self.public_api_url}/api/ci/runs/{request_data.run_id}/callback"
            ),
        }
        headers = {"Content-Type": "application/json"}
        if self.event_token:
            headers["Authorization"] = f"Bearer {self.event_token}"

        try:
            response = requests.post(
                self.event_url,
                json=payload,
                headers=headers,
                timeout=20,
            )
            response.raise_for_status()
        except requests.RequestException as error:
            raise RuntimeError(f"Could not trigger Tekton: {error}") from error

        external_url = ""
        if self.dashboard_url:
            external_url = (
                f"{self.dashboard_url}/#/namespaces/{self.namespace}"
                f"/pipelineruns/{pipeline_run_name}"
            )
        return {
            "external_run_id": pipeline_run_name,
            "external_run_url": external_url,
        }


def get_execution_provider(config, local_executor):
    provider_name = config.get("EXECUTION_PROVIDER", "local").strip().lower()
    if provider_name == "local":
        return LocalExecutionProvider(local_executor)
    if provider_name == "tekton":
        return TektonExecutionProvider(config)
    raise ValueError(f"Unsupported execution provider: {provider_name}")
