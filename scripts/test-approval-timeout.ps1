param(
  [string]$BaseUrl = "http://127.0.0.1:8787",
  [int]$MaxPollAttempts = 4,
  [int]$BaseDelaySeconds = 1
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

# Create a request that stays pending long enough to force timeout in the poller.
$create = Invoke-Json -Method "POST" -Url "$BaseUrl/api/approvals" -Body @{
  channel = @("telegram", "whatsapp")
  actionType = "pr_or_deploy"
  risk = "medium"
  message = "Timeout simulation request"
  simulateDecision = "approved"
  simulateDelaySeconds = 120
}

if (-not $create.requestId) {
  throw "requestId missing from create response"
}

$requestId = $create.requestId
$attempt = 0
$timedOut = $false

while ($attempt -lt $MaxPollAttempts) {
  $attempt++
  $status = Invoke-Json -Method "GET" -Url "$BaseUrl/api/approvals/status?requestId=$requestId"

  if ($status.status -eq "approved" -or $status.status -eq "rejected") {
    throw "Expected pending during timeout simulation, got '$($status.status)' on attempt $attempt"
  }

  if ($attempt -ge $MaxPollAttempts) {
    $timedOut = $true
    break
  }
}

if (-not $timedOut) {
  throw "Timeout condition was not reached"
}

Write-Output "Approval timeout simulation passed. requestId=$requestId attempts=$MaxPollAttempts"
