param([string]$Frontend = 'http://127.0.0.1:3000', [string]$Backend = 'http://127.0.0.1:8000')
$ErrorActionPreference = 'Stop'
$page = Invoke-WebRequest "$Frontend/" -TimeoutSec 8
if ($page.Content -notmatch '<title>Vaani AI</title>') { throw 'Frontend shell missing' }
$asset = [regex]::Match($page.Content, 'src="(/assets/[^"]+\.js)"').Groups[1].Value
if (!$asset -or (Invoke-WebRequest "$Frontend$asset" -TimeoutSec 8).Headers.'Content-Type' -notmatch 'javascript') {
    throw 'Frontend production bundle missing'
}
if ((Invoke-RestMethod "$Backend/health" -TimeoutSec 8).status -ne 'ok') { throw 'Backend health failed' }
foreach ($address in $Backend,$Frontend) {
    $report = Invoke-RestMethod "$address/api/v1/status" -TimeoutSec 8
    foreach ($service in 'backend','postgres','redis') {
        if ($report.$service -ne 'connected') { throw "$service unavailable via $address" }
    }
}
Write-Output 'PASS: frontend, bundle, backend health, direct and proxied PostgreSQL/Redis status.'
