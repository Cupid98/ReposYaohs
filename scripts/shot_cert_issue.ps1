# ============================================================================
# 体检康 P3-3 正式发证截图（Edge headless）
#   1) 发证台账 Tab：/business/cert-print?tab=records
#   2) 打印预览 Tab（候选已发证状态）：/business/cert-print
# 用法：pwsh -File scripts/shot_cert_issue.ps1
# 说明：首次冷启动可能截到空态，脚本内置 2 次重试；若仍为空请热启动重跑。
# ============================================================================
$ErrorActionPreference = 'Continue'
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$docs = "F:\DouBao\health-check-system\docs"
$base = "http://127.0.0.1:5173/__shot.html?to="

function Wait-Shot($p, $timeoutSec = 25) {
  $deadline = (Get-Date).AddSeconds($timeoutSec); $last = -1
  while ((Get-Date) -lt $deadline) {
    if (Test-Path $p) { $len = (Get-Item $p).Length; if ($len -gt 10000 -and $len -eq $last) { return $len }; $last = $len }
    Start-Sleep -Milliseconds 800
  }
  return 0
}

function Shoot($to, $outName, $prof, $w, $h) {
  $enc = [uri]::EscapeDataString($to)
  $url = $base + $enc
  $out = Join-Path $docs $outName
  if (Test-Path $out) { Remove-Item $out -Force }
  $ok = $false
  for ($try = 1; $try -le 2 -and -not $ok; $try++) {
    & $edge --headless=new --disable-gpu --no-sandbox --user-data-dir="$prof" --no-first-run --no-default-browser-check `
      --disable-dev-shm-usage --hide-scrollbars --force-prefers-reduced-motion --force-device-scale-factor=1 --high-dpi-support=1 `
      --window-size=${w},${h} --virtual-time-budget=20000 --screenshot="$out" "$url" 2>$null
    $len = Wait-Shot $out
    if ($len -gt 0) { $ok = $true; Write-Output ("OK {0} {1} bytes (try {2})" -f $outName, $len, $try) }
    else { Write-Output ("RETRY {0} try {1}" -f $outName, $try); Start-Sleep -Seconds 2 }
  }
  if (-not $ok) { Write-Output ("FAIL " + $outName) }
}

Shoot '/business/cert-print?tab=records' 'preview-p3-cert-records.png' 'F:\DouBao\health-check-system\scripts\.edge-prof-cert-issue-rec' 1600 1080
Shoot '/business/cert-print' 'preview-p3-cert-issued.png' 'F:\DouBao\health-check-system\scripts\.edge-prof-cert-issue-list' 1600 1180
Write-Output "SHOT DONE"
