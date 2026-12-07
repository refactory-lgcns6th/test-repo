#Requires -Version 7
<#
로컬 kind 클러스터 mock-erp 에 두 mock ERP 를 Argo CD 로 띄운다. mock_companies 어디서 실행해도 된다.
  .\deploy\local-up.ps1                       클러스터 + Argo CD + 앱 2개 (빈 ERP: 회사 + 관리자 계정)
  .\deploy\local-up.ps1 -Demo                 시연 데이터를 넣어 시작 (서비스 PVC 가 비어 있을 때만 들어감)
  .\deploy\local-up.ps1 -Revision feature/x   Argo CD 가 볼 브랜치 (기본 feature/mock-erp-companies)
  .\deploy\local-up.ps1 -ImagesOnly           코드를 고친 뒤: 이미지 다시 빌드·load, 파드 재시작
  지우기: kind delete cluster --name mock-erp
주소는 compose·run.py 와 같다: 가람 8100(직원)/8101(Ven:Fit), 도담 8200/8201.
#>
param([switch]$Demo, [switch]$ImagesOnly, [string]$Revision = "feature/mock-erp-companies")
$ErrorActionPreference = "Stop"
$PSNativeCommandUseErrorActionPreference = $true
Set-Location (Split-Path $PSScriptRoot)
$cluster = "mock-erp"
$argocd = "v3.6.4"  # argocd CLI 와 같은 버전으로 고정
$services = "garam-master garam-purchase garam-mail garam-gateway garam-web dodam-master dodam-purchase dodam-receiving dodam-gateway dodam-web".Split(" ")

if ((kind get clusters) -notcontains $cluster) { kind create cluster --config deploy/kind/cluster.yaml }
docker compose build
kind load docker-image --name $cluster apache/kafka:3.9.1 @($services | ForEach-Object { "mock-erp/${_}:dev" })

if ($ImagesOnly) {
    foreach ($ns in "mock-garam", "mock-dodam") { kubectl -n $ns rollout restart deployment }
    return
}

kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -n argocd --server-side --force-conflicts -f "https://raw.githubusercontent.com/argoproj/argo-cd/$argocd/manifests/install.yaml"
kubectl -n argocd rollout status deployment/argocd-server --timeout=600s
kubectl -n argocd rollout status statefulset/argocd-application-controller --timeout=600s
kubectl apply -f deploy/argocd/

# 브랜치와 시연 데이터는 Application 에 적는다(selfHeal 이 클러스터 안 ConfigMap 수정을 되돌리므로)
$patch = Join-Path ([IO.Path]::GetTempPath()) "mock-erp-app-patch.json"
foreach ($c in "garam", "dodam") {
    $kustomize = $null
    if ($Demo) { $kustomize = @{ patches = @(@{ target = @{ kind = "ConfigMap"; name = "erp-env" }; patch = "- {op: replace, path: /data/$($c.ToUpper())_SEED, value: '1'}" }) } }
    @{ spec = @{ source = @{ targetRevision = $Revision; kustomize = $kustomize } } } | ConvertTo-Json -Depth 8 | Set-Content -Encoding utf8 $patch
    kubectl -n argocd patch application "mock-$c" --type merge --patch-file $patch
}
foreach ($c in "garam", "dodam") {
    kubectl -n argocd wait "application/mock-$c" --for=jsonpath='{.status.health.status}'=Healthy --timeout=900s
}

$pw = kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}"
Write-Host ""
Write-Host "가람디스플레이  직원용 http://127.0.0.1:8100   Ven:Fit http://127.0.0.1:8101/api"
Write-Host "도담푸드        직원용 http://127.0.0.1:8200   Ven:Fit http://127.0.0.1:8201/erp"
Write-Host "Argo CD         kubectl -n argocd port-forward svc/argocd-server 8080:443  ->  https://localhost:8080"
Write-Host "                admin / $([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($pw)))"
