# Launch the listener from the project's private .env even in a shell with stale exports.
[CmdletBinding()]
param([switch]$Build, [switch]$Recreate)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$file = Join-Path $root '.env'
if (!(Test-Path -LiteralPath $file)) { throw 'Configure the private project .env first.' }
$original = @{}
$composeArgs = @('compose','--project-directory',$root,'--env-file',$file,'-f',
    (Join-Path $root 'docker-compose.yml'),'--profile','telephone')
try {
    $yaml = Get-Content -Raw -LiteralPath (Join-Path $root 'docker-compose.yml')
    foreach ($match in [regex]::Matches($yaml,'\$\{([A-Z][A-Z0-9_]*)')) {
        $key = $match.Groups[1].Value
        $value = [Environment]::GetEnvironmentVariable($key,'Process')
        if ($null -ne $value) {
            $original[$key] = $value
            Remove-Item -LiteralPath "Env:$key"
        }
    }
    $plan = & docker @composeArgs config --format json | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw 'Compose configuration is invalid.' }
    $settings = $plan.services.telephone.environment
    if ($settings.EXOTEL_MODE -ne 'ai' -or $settings.TELEPHONY_PROVIDER -ne 'exotel' -or
        $settings.EXOTEL_WS_SECRET.Length -lt 32 -or !$settings.GROQ_API_KEY) {
        throw 'Private .env requires AI mode, Exotel, a WebSocket secret and Groq credentials.'
    }
    if ($settings.EXOTEL_TRANSFER_ALLOWLIST) { throw 'This inbound-only launcher requires forwarding disabled.' }
    $targets = @('up','--wait','-d')
    if ($Build) { $targets += '--build' }
    if ($Recreate) {
        # Only replace the listener, never its database or the tunnel.
        $targets += '--no-deps','--force-recreate'
    }
    & docker @composeArgs @targets telephone
    if ($LASTEXITCODE -ne 0) { throw 'Telephone startup failed.' }
} finally {
    foreach ($key in $original.Keys) { [Environment]::SetEnvironmentVariable($key,$original[$key],'Process') }
}
