# rebuild-stageB-create.ps1
# Run as Administrator. Create a fresh non-CDB ORCL19 database via DBCA silent mode.
# Pure ASCII to avoid Windows PowerShell 5.1 UTF-8 decoding issues.
$ErrorActionPreference = 'Continue'
$log  = 'F:\DouBao\health-check-system\scripts\rebuild-stageB.log'
$done = 'F:\DouBao\health-check-system\scripts\stageB.done'
Remove-Item $done -ErrorAction SilentlyContinue
Start-Transcript -Path $log -Force | Out-Null

$oh  = 'F:\WINDOWS.X64_193000_db_home'
$sid = 'ORCL19'

Write-Output "STAGE_B_START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$pr = New-Object Security.Principal.WindowsPrincipal($id)
Write-Output ("IS_ADMIN=" + $pr.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))

# Ensure listener is running (DBCA reuses it)
Write-Output "ENSURE_LISTENER_BEGIN"
$ls = Get-Service OracleOraDB19Home1TNSListener -ErrorAction SilentlyContinue
if ($ls -and $ls.Status -ne 'Running') {
    Start-Service OracleOraDB19Home1TNSListener -ErrorAction Continue
    Start-Sleep -Seconds 3
}
Get-Service OracleOraDB19Home1TNSListener -ErrorAction SilentlyContinue | Format-Table Name,Status -AutoSize | Out-String | Write-Output

# DBCA create database
Write-Output "DBCA_CREATE_BEGIN $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
$dbcaArgs = @(
    '-silent', '-createDatabase',
    '-templateName', 'General_Purpose.dbc',
    '-gdbName', 'ORCL19', '-sid', 'ORCL19',
    '-sysPassword', 'orcl', '-systemPassword', 'orcl',
    '-createAsContainerDatabase', 'false',
    '-characterSet', 'AL32UTF8', '-nationalCharacterSet', 'AL16UTF16',
    '-totalMemory', '2048', '-databaseType', 'OLTP',
    '-storageType', 'FS',
    '-datafileDestination', 'F:\APP\CUPID98\ORADATA',
    '-recoveryAreaDestination', 'F:\APP\CUPID98\FAST_RECOVERY_AREA'
)
& "$oh\bin\dbca.bat" @dbcaArgs 2>&1 | Out-String | Write-Output
$code = $LASTEXITCODE
Write-Output "DBCA_CREATE_EXIT=$code"
Write-Output "DBCA_CREATE_END $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"

# Verify service
Write-Output "VERIFY_SERVICE"
Get-Service "OracleService$sid" -ErrorAction SilentlyContinue | Format-Table Name,Status,StartType -AutoSize | Out-String | Write-Output

# Verify instance open via sqlplus sysdba
$env:NLS_LANG = 'AMERICAN_AMERICA.AL32UTF8'
$verify = @'
SET ECHO OFF
SET FEEDBACK OFF
SET PAGESIZE 100
SELECT 'INSTANCE='||instance_name||'|'||status FROM v$instance;
SELECT 'DB='||name||'|'||open_mode||'|'||log_mode FROM v$database;
EXIT;
'@
Write-Output "VERIFY_INSTANCE"
$verify | & "$oh\bin\sqlplus.exe" -S "system/<SYSTEM_PASSWORD>@//127.0.0.1:1521/ORCL19" 2>&1 | Out-String | Write-Output

Write-Output "STAGE_B_DONE $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Stop-Transcript | Out-Null
"DONE exit=$code $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -FilePath $done -Encoding ascii
