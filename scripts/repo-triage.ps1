param(
    [string]$InputPath = "docs/starred-repos.json",
    [string]$OutputPath = "docs/REPO-TRIAGE-REPORT.md"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $InputPath)) {
    throw "Input not found: $InputPath"
}

$repos = Get-Content $InputPath -Raw | ConvertFrom-Json

$integrateKeywords = @(
    "agent", "manus", "workflow", "orchestr", "mcp", "browser", "automation", "n8n", "repo", "coding"
)
$watchKeywords = @(
    "awesome", "guide", "skills", "prompt", "research", "knowledge", "platform"
)
$highRiskKeywords = @(
    "trading", "hedge", "binance", "exchange", "crypto", "autofi"
)

function Test-Keyword {
    param([string]$Text, [string[]]$Keywords)
    if ([string]::IsNullOrWhiteSpace($Text)) { return $false }
    $lower = $Text.ToLowerInvariant()
    foreach ($k in $Keywords) {
        if ($lower.Contains($k)) { return $true }
    }
    return $false
}

$rows = foreach ($r in $repos) {
    $name = [string]$r.full_name
    $desc = [string]$r.description
    $lang = if ($r.language) { [string]$r.language } else { "-" }
    $stars = [int]$r.stargazers_count
    $license = if ($r.license) { [string]$r.license } else { "NOASSERTION" }

    $blob = "$name $desc"
    $isIntegrate = Test-Keyword -Text $blob -Keywords $integrateKeywords
    $isWatch = Test-Keyword -Text $blob -Keywords $watchKeywords
    $isHighRisk = Test-Keyword -Text $blob -Keywords $highRiskKeywords

    $decision = "watch"
    $reason = "Potentially useful, needs deeper evaluation"

    if ($isHighRisk -and $stars -lt 1000) {
        $decision = "discard"
        $reason = "High-risk domain with limited maturity signal"
    } elseif ($isHighRisk) {
        $decision = "watch"
        $reason = "High-risk domain; keep paper/sim mode only"
    } elseif ($isIntegrate -and $stars -ge 1000 -and $license -ne "NOASSERTION") {
        $decision = "integrate"
        $reason = "Strong mission fit and maturity signal"
    } elseif ($isIntegrate -and $stars -ge 500) {
        $decision = "watch"
        $reason = "Mission fit, but needs license/maintainer review"
    } elseif ($isWatch -and $stars -ge 1000) {
        $decision = "watch"
        $reason = "Useful reference material"
    } elseif ($stars -lt 20 -and $license -eq "NOASSERTION") {
        $decision = "discard"
        $reason = "Low maturity and unclear licensing"
    }

    [PSCustomObject]@{
        Repo = $name
        Stars = $stars
        Language = $lang
        License = $license
        Decision = $decision
        Reason = $reason
        Url = [string]$r.html_url
    }
}

$integrate = $rows | Where-Object { $_.Decision -eq "integrate" } | Sort-Object Stars -Descending
$watch = $rows | Where-Object { $_.Decision -eq "watch" } | Sort-Object Stars -Descending
$discard = $rows | Where-Object { $_.Decision -eq "discard" } | Sort-Object Stars -Descending

$sb = New-Object System.Text.StringBuilder
$null = $sb.AppendLine("# Repo Triage Report")
$null = $sb.AppendLine("")
$null = $sb.AppendLine("Generated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')")
$null = $sb.AppendLine("")
$null = $sb.AppendLine("## Summary")
$null = $sb.AppendLine("- Total analyzed: $($rows.Count)")
$null = $sb.AppendLine("- Integrate now: $($integrate.Count)")
$null = $sb.AppendLine("- Watchlist: $($watch.Count)")
$null = $sb.AppendLine("- Discard for now: $($discard.Count)")
$null = $sb.AppendLine("")

function Add-Table {
    param($Title, $Items)
    $null = $sb.AppendLine("## $Title")
    $null = $sb.AppendLine("| Repo | Stars | License | Decision Reason |")
    $null = $sb.AppendLine("|------|------:|---------|------------------|")
    foreach ($i in $Items) {
        $repoLink = "[$($i.Repo)]($($i.Url))"
        $null = $sb.AppendLine("| $repoLink | $($i.Stars) | $($i.License) | $($i.Reason) |")
    }
    $null = $sb.AppendLine("")
}

Add-Table -Title "Integrate Now" -Items $integrate
Add-Table -Title "Watchlist" -Items $watch
Add-Table -Title "Discard For Now" -Items $discard

$sb.ToString() | Set-Content -Path $OutputPath -Encoding UTF8
Write-Host "Wrote triage report to $OutputPath"
