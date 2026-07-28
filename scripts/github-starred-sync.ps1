param(
    [string]$Owner = "lrrecords",
    [string]$OutputPath = "docs/starred-repos.json"
)

$ErrorActionPreference = 'Stop'

Write-Host "Fetching starred repositories for $Owner..."
$repos = gh api "users/$Owner/starred?per_page=100" | ConvertFrom-Json

$mapped = $repos | ForEach-Object {
    [PSCustomObject]@{
        full_name = $_.full_name
        html_url = $_.html_url
        description = $_.description
        language = $_.language
        stargazers_count = $_.stargazers_count
        updated_at = $_.updated_at
        license = if ($_.license) { $_.license.spdx_id } else { $null }
    }
}

$mapped | ConvertTo-Json -Depth 4 | Set-Content -Path $OutputPath -Encoding UTF8
Write-Host "Saved $($mapped.Count) repos to $OutputPath"
