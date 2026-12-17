# rebuild-stageA-cleanup.ps1
# 以管理员身份运行：清理损坏的 ORCL19 旧实例（停服务 -> oradim 删服务 -> 删旧数据目录）
# 监听服务保留，供阶段B DBCA 建库复用。
$ErrorActionPreference = 'Continue'
$log  = 'F:\DouBao\health-check-system\scripts\rebuild-stageA.log'
$done = 'F:\DouBao\health-check-system\scripts\stageA.done'
Remove-Item $done -ErrorAction SilentlyContinue
Start-Transcript -Path $log -Force | Out-Null

$oh  = 'F:\WINDOWS.X64_193000_db_home'
$sid = 'ORCL19'

Write-Output "STAGE_A_START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$pr = New-Object Security.Principal.WindowsPrincipal($id)
Write-Output ("IS_ADMIN=" + $pr.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))

# 1) 停止 OracleServiceORCL19
Write-Output "STOP_SERVICE_BEGIN"
try {
    Stop-Service -Name "OracleService$sid" -Force -ErrorAction Stop
    Write-Output "STOP_SERVICE_ISSUED"
} catch {
    Write-Output ("STOP_SERVICE_ERR=" + $_.Exception.Message)
}
for ($i = 0; $i -lt 20; $i++) {
    $s = Get-Service "OracleService$sid" -ErrorAction SilentlyContinue
    if ($s -and $s.Status -eq 'Stopped') { Write-Output "SERVICE_STOPPED"; break }
    Start-Sleep -Seconds 2
}
# 兜底：若服务仍未停，结束该实例的 oracle.exe（本机仅此一个 Oracle 实例）
$s = Get-Service "OracleService$sid" -ErrorAction SilentlyContinue
if ($s -and $s.Status -ne 'Stopped') {
    Write-Output "FORCE_KILL_ORACLE_BEGIN"
    Get-Process oracle -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction Continue
    Start-Sleep -Seconds 3
}
Get-Service "OracleService$sid" -ErrorAction SilentlyContinue | Format-Table Name,Status -AutoSize | Out-String | Write-Output

# 2) oradim 删除实例服务注册
Write-Output "ORADIM_DELETE_BEGIN"
& "$oh\bin\oradim.exe" -delete -sid $sid 2>&1 | Out-String | Write-Output
Write-Output "ORADIM_DELETE_EXIT=$LASTEXITCODE"
Start-Sleep -Seconds 2
$svc = Get-Service "OracleService$sid" -ErrorAction SilentlyContinue
Write-Output ("SERVICE_EXISTS_AFTER_DELETE=" + [bool]$svc)

# 3) 删除旧数据目录
$dir = 'F:\APP\CUPID98\ORADATA\ORCL19'
if (Test-Path $dir) {
    Write-Output "REMOVE_DIR_BEGIN $dir"
    Remove-Item -LiteralPath $dir -Recurse -Force -ErrorAction Continue
    Start-Sleep -Seconds 2
    Write-Output ("DIR_EXISTS_AFTER_REMOVE=" + (Test-Path $dir))
} else {
    Write-Output "DIR_ALREADY_ABSENT"
}

# 4) 监听保留确认
Write-Output "LISTENER_STATUS"
Get-Service OracleOraDB19Home1TNSListener -ErrorAction SilentlyContinue | Format-Table Name,Status -AutoSize | Out-String | Write-Output

Write-Output "STAGE_A_DONE $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Stop-Transcript | Out-Null
"DONE $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -FilePath $done -Encoding ascii
