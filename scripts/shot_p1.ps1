# ============================================================================
# 体检康 P1 前端页面截图验收（Edge headless，串行 + 独立 profile，避免锁冲突）
# 用法：pwsh -File scripts/shot_p1.ps1
# 前置：前端 dev server 运行于 127.0.0.1:5173，后端 8000 运行，冒烟数据已存在
# ============================================================================
$ErrorActionPreference = 'Continue'
$edge = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
$docs = "F:\DouBao\health-check-system\docs"
$base = "http://127.0.0.1:5173/__shot.html?to="

$shots = @(
  @{ n = 'preview-p1-appointment.png';        to = '/business/appointment' },
  @{ n = 'preview-p1-appointment-detail.png'; to = '/business/appointment?reg_id=1' },
  @{ n = 'preview-p1-charge.png';              to = '/business/charge?tab=records' },
  @{ n = 'preview-p1-triage.png';              to = '/business/triage?tab=queue&status=DONE' },
  @{ n = 'preview-p1-exam.png';                to = '/business/exam?tab=records' },
  @{ n = 'preview-p1-audit.png';               to = '/business/audit?tab=reports' }
)

$i = 0
foreach ($s in $shots) {
  $i++
  $enc = [uri]::EscapeDataString($s.to)
  $url = $base + $enc
  $prof = "F:\DouBao\health-check-system\scripts\.edge-prof-p1-$i"
  $out = Join-Path $docs $s.n
  if (Test-Path $out) { Remove-Item $out -Force }
  & $edge --headless=new --disable-gpu --no-sandbox --user-data-dir="$prof" --no-first-run --no-default-browser-check --disable-dev-shm-usage --hide-scrollbars --window-size=1600,1000 --virtual-time-budget=18000 --screenshot="$out" "$url" 2>$null
  Start-Sleep -Seconds 2
  if (Test-Path $out) { Write-Output ("OK   {0}  {1} bytes" -f $s.n, (Get-Item $out).Length) }
  else { Write-Output ("FAIL {0}" -f $s.n) }
}
Write-Output "SHOT DONE"
