param([switch]$DocsOnly)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$names = 'MASTER_SPEC','ARCHITECTURE','DEVELOPMENT_STATUS','DECISIONS','API_CONTRACTS','PRIVACY','TESTING','PROVIDER_MATRIX','KNOWN_ISSUES'
$paths = @('AGENTS.md') + @($names | ForEach-Object { "docs/$_.md" })
foreach ($path in $paths) {
    $file = Join-Path $root $path
    $body = Get-Content -Raw -Encoding UTF8 -LiteralPath $file
    if ($body -notmatch '(?m)^# .+' -or $body.Trim().Length -lt 60) { throw "Missing content in $path" }
    foreach ($link in [regex]::Matches($body, '\]\(([^)]+)\)')) {
        $target = $link.Groups[1].Value
        if ($target -match '^https?://') { continue }
        $resolved = Join-Path (Split-Path -Parent $file) $target
        if (!(Test-Path -LiteralPath $resolved -PathType Leaf)) { throw "Broken link in $path to $target" }
    }
}
Write-Output "PASS: 10 required documents and local links."
$matrix = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'docs/PROVIDER_MATRIX.md')
$decisions = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $root 'docs/DECISIONS.md')
$entries = 'Groq','Wispr','SpeechSynthesis','eSpeak NG','Azure Speech','OpenStreetMap','Overpass','Nominatim','Google Places','Brave Search','Justdial','Reddit','Open-Meteo','Twilio','Exotel','Plivo','Vonage','Docker Compose','Render','Oracle Cloud'
foreach ($entry in $entries) {
    if (!$matrix.Contains($entry)) { throw "Missing Phase 0 research entry: $entry" }
}
foreach ($model in 'openai/gpt-oss-20b','openai/gpt-oss-120b','whisper-large-v3-turbo') {
    if (!$decisions.Contains($model) -or !$matrix.Contains($model)) { throw "Missing model decision or evidence: $model" }
}
Write-Output "PASS: Phase 0 provider coverage and model decisions."
if ($DocsOnly) { return }

function Invoke-Compose {
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "Compose failed (exit $LASTEXITCODE)." }
}

Push-Location $root
try {
    Invoke-Compose config --quiet
    Invoke-Compose up --build --wait --wait-timeout 180
    $composeFiles = '-f','docker-compose.yml','-f','infrastructure/compose.test.yml'
    Invoke-Compose @composeFiles build backend-test frontend-test
    Invoke-Compose @composeFiles run --rm --no-deps backend-test
    Invoke-Compose @composeFiles run --rm --no-deps frontend-test
    & "$PSScriptRoot/smoke-test.ps1"
    Invoke-Compose ps
} finally {
    Pop-Location
}

