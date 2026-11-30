# Upload webhook URLs from the local .env file to GitHub Actions secrets.
# Requires GitHub CLI: winget install --id GitHub.cli
# Then sign in once with: gh auth login
# Values are piped directly to gh and are never printed.

Set-Location -Path $PSScriptRoot

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    Write-Error "GitHub CLI not found. Install it with: winget install --id GitHub.cli"
    exit 1
}

if (-not (Test-Path .env)) {
    Write-Error ".env not found in this folder. Fill it in first."
    exit 1
}

$values = @{}
foreach ($line in Get-Content .env) {
    if ($line -match '^\s*([A-Z0-9_]+)\s*=\s*(.*)$') {
        $values[$Matches[1]] = $Matches[2].Trim().Trim('"').Trim("'")
    }
}

$keys = @(
    "WEBHOOK_ANUNCIOS", "WEBHOOK_FORTNITE", "WEBHOOK_RUST", "WEBHOOK_FIVEM",
    "WEBHOOK_CS2", "WEBHOOK_ROBLOX", "WEBHOOK_ROBRUN", "WEBHOOK_RETRAC",
    "WEBHOOK_VALORANT", "WEBHOOK_R6"
)

foreach ($key in $keys) {
    $value = $values[$key]
    if (-not $value -or -not $value.StartsWith("http")) {
        Write-Warning "$key is empty in .env - skipped"
        continue
    }
    $value | gh secret set $key
    if ($LASTEXITCODE -eq 0) {
        Write-Host "$key uploaded"
    } else {
        Write-Error "Failed to upload $key - make sure 'gh auth login' was completed in this repository folder"
        exit 1
    }
}

Write-Host "`nDone. Verify in: GitHub repo > Settings > Secrets and variables > Actions"
