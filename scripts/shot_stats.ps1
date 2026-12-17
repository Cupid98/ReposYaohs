# ============================================================================
# 体检康 P2-1 报表统计页截图验收（Edge headless，串行 + 独立 profile + 轮询/重试）
# 用法：pwsh -File scripts/shot_stats.ps1
# 前置：前端 dev server 5173、后端 8000 运行，统计接口已验证
# ============================================================================
$ErrorActionPreference = 'Continue'
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$docs = "F:\DouBao\health-check-system\docs"
$base = "http://127.0.0.1:5173/__shot.html?to="

$shots = @(
  @{ n = 'preview-p2-stats-overview.png'; to = '/report' },
  @{ n = 'preview-p2-stats-workload.png';  to = '/report?tab=workload' },
  @{ n = 'preview-p2-stats-arrival.png';   to = '/report?tab=arrival' }
)

function Wait-Shot($out, $timeoutSec = 25) {
  $deadline = (Get-Date).AddSeconds($timeoutSec)
  $last = -1
  while ((Get-Date) -lt $deadline) {
    if (Test-Path $out) {
      $len = (Get-Item $out).Length
      if ($len -gt 10000 -and $len -eq $last) { return $len }
      $last = $len
    }
    Start-Sleep -Milliseconds 800
  }
  return 0
}

$i = 0
foreach ($s in $shots) {
  $i++
  $enc = [uri]::EscapeDataString($s.to)
  $url = $base + $enc
  $prof = "F:\DouBao\health-check-system\scripts\.edge-prof-stats-$i"
  $out = Join-Path $docs $s.n
  if (Test-Path $out) { Remove-Item $out -Force }
  $ok = $false
  for ($try = 1; $try -le 2 -and -not $ok; $try++) {
    & $edge --headless=new --disable-gpu --no-sandbox --user-data-dir="$prof" --no-first-run --no-default-browser-check `
      --disable-dev-shm-usage --hide-scrollbars --window-size=1600,1450 --virtual-time-budget=18000 `
      --screenshot="$out" "$url" 2>$null
    $len = Wait-Shot $out
    if ($len -gt 0) {
      $ok = $true
      Write-Output ("OK   {0}  {1} bytes (try {2})" -f $s.n, $len, $try)
    } else {
      Write-Output ("RETRY {0} try {1}" -f $s.n, $try)
      Start-Sleep -Seconds 2
    }
  }
  if (-not $ok) { Write-Output ("FAIL {0}" -f $s.n) }
  Start-Sleep -Seconds 1
}
Write-Output "SHOT DONE"
