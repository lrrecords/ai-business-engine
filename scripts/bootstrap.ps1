param(
    [string]$RepoName = "lrrecords/ai-business-engine",
    [switch]$Public
)

$ErrorActionPreference = 'Stop'

Write-Host "[1/7] Creating folders..."
$folders = @('docs','workflows','agents','.github/ISSUE_TEMPLATE','scripts')
foreach ($f in $folders) {
    New-Item -ItemType Directory -Path $f -Force | Out-Null
}

Write-Host "[2/7] Verifying git repository..."
if (-not (Test-Path '.git')) {
    git init -b main | Out-Null
}

Write-Host "[3/7] Verifying GitHub CLI auth..."
$null = gh auth status

Write-Host "[4/7] Creating remote repository if needed..."
$repoExists = $true
try {
    gh repo view $RepoName --json nameWithOwner | Out-Null
} catch {
    $repoExists = $false
}

if (-not $repoExists) {
    if ($Public) {
        gh repo create $RepoName --public --source . --remote origin
    } else {
        gh repo create $RepoName --private --source . --remote origin
    }
}

Write-Host "[5/7] Staging files..."
git add .

Write-Host "[6/7] Committing if needed..."
$hasChanges = (git status --porcelain)
if ($hasChanges) {
    git commit -m "Bootstrap and issue templates" | Out-Null
}

Write-Host "[7/7] Pushing to GitHub..."
git push -u origin main

Write-Host "Done. Repo URL:"
gh repo view $RepoName --json url --jq .url
