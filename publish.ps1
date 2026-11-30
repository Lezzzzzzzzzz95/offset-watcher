# Publish the prepared repository to GitHub and upload webhook secrets.
# Uses GitHub CLI when available (creates the repo, pushes, sets secrets).
# Nothing secret is printed.

Set-Location -Path $PSScriptRoot

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Error "Git is not installed."
    exit 1
}

if (Get-Command gh -ErrorAction SilentlyContinue) {
    $name = Read-Host "GitHub repository name [offset-watcher]"
    if (-not $name) { $name = "offset-watcher" }
    $visibility = Read-Host "Public repo (free unlimited Actions)? (Y/n)"
    $flag = if ($visibility -match '^[Nn]') { "--private" } else { "--public" }

    Write-Host "Creating and pushing the repository..."
    gh repo create $name $flag --source=. --remote=origin --push
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "Could not create the repo (it may already exist, or gh is not signed in)."
        Write-Host "Sign in with 'gh auth login' or use the manual push below."
        Write-Host "  git remote add origin https://github.com/YOUR_USERNAME/$name.git"
        Write-Host "  git push -u origin main"
        exit 1
    }

    Write-Host "Repository created and pushed."
    $doSecrets = Read-Host "Upload webhooks from the local .env to GitHub Secrets now? (Y/n)"
    if ($doSecrets -match '^[Yy]?$') {
        .\set_secrets.ps1
    }
} else {
    Write-Host "GitHub CLI not found. Install it with: winget install --id GitHub.cli"
    Write-Host "Then sign in with 'gh auth login' and run this script again."
    Write-Host "Manual alternative:"
    Write-Host "  git remote add origin https://github.com/YOUR_USERNAME/offset-watcher.git"
    Write-Host "  git push -u origin main"
    Write-Host "  Then add the webhook URLs as Actions secrets in the GitHub web UI."
}
