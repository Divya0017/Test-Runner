param(
    [string]$CallbackToken = "local-tekton-development-token"
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

if (-not (kubectl config current-context 2>$null)) {
    throw "No Kubernetes context is configured. Enable Kubernetes in Docker Desktop, then rerun this script."
}

kubectl apply --filename https://infra.tekton.dev/tekton-releases/pipeline/latest/release.yaml
kubectl wait --namespace tekton-pipelines --for=condition=Available deployment/tekton-pipelines-controller --timeout=300s
kubectl wait --namespace tekton-pipelines --for=condition=Available deployment/tekton-pipelines-webhook --timeout=300s

# Docker Desktop may be unable to pull the default Chainguard shell image.
kubectl patch deployment tekton-pipelines-controller `
    --namespace tekton-pipelines `
    --type=json `
    --patch-file (Join-Path $repoRoot "tekton/controller-local-patch.json")
kubectl rollout status deployment/tekton-pipelines-controller `
    --namespace tekton-pipelines `
    --timeout=300s

kubectl apply --filename https://storage.googleapis.com/tekton-releases/triggers/latest/release.yaml
kubectl apply --filename https://storage.googleapis.com/tekton-releases/triggers/latest/interceptors.yaml
kubectl wait --namespace tekton-pipelines --for=condition=Available deployment/tekton-triggers-controller --timeout=300s
kubectl wait --namespace tekton-pipelines --for=condition=Available deployment/tekton-triggers-webhook --timeout=300s

kubectl create secret generic srija-ci-callback `
    --from-literal="token=$CallbackToken" `
    --dry-run=client `
    --output=yaml | kubectl apply --filename=-

kubectl apply --filename (Join-Path $repoRoot "tekton/rbac.yaml")
kubectl apply --filename (Join-Path $repoRoot "tekton/pipeline.yaml")
kubectl apply --filename (Join-Path $repoRoot "tekton/triggers.yaml")
kubectl wait --for=condition=Available deployment/el-srija-test-listener --timeout=180s
kubectl apply --filename (Join-Path $repoRoot "tekton/local-service.yaml")

Write-Host "Tekton is ready on the local Kubernetes node at port 30080."
