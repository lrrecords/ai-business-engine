param(
  [string]$BaseUrl = "http://127.0.0.1:8787"
)

$ErrorActionPreference = "Stop"

function Invoke-Json {
  param(
    [string]$Method,
    [string]$Url,
    [object]$Body = $null
  )

  if ($null -eq $Body) {
    return Invoke-RestMethod -Method $Method -Uri $Url -ContentType "application/json"
  }

  $json = $Body | ConvertTo-Json -Depth 10
  return Invoke-RestMethod -Method $Method -Uri $Url -Body $json -ContentType "application/json"
}

$create = Invoke-Json -Method "POST" -Url "$BaseUrl/api/approvals" -Body @{
  channel = @("telegram", "whatsapp")
  actionType = "repo_integration_batch"
  risk = "medium"
  message = "Approve integrating 3 repositories"
  metadata = @{
    reportPath = "docs/REPO-TRIAGE-REPORT.md"
    integrateCount = 3
  }
}

if (-not $create.requestId) {
  throw "requestId was not returned by create approval endpoint"
}

$statusPending = Invoke-Json -Method "GET" -Url "$BaseUrl/api/approvals/status?requestId=$($create.requestId)"
if ($statusPending.status -ne "pending") {
  throw "Expected pending status but got '$($statusPending.status)'"
}

$decide = Invoke-Json -Method "POST" -Url "$BaseUrl/api/approvals/$($create.requestId)/decision" -Body @{
  decision = "approved"
  reviewer = "local-test"
}

if ($decide.status -ne "approved") {
  throw "Expected approved status but got '$($decide.status)'"
}

$statusApproved = Invoke-Json -Method "GET" -Url "$BaseUrl/api/approvals/status?requestId=$($create.requestId)"
if ($statusApproved.status -ne "approved") {
  throw "Expected approved status but got '$($statusApproved.status)'"
}

Write-Output "Approval gateway smoke test passed. requestId=$($create.requestId)"
