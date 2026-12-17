# rebuild-stageC-init.ps1
# Run as normal user (network sqlplus, no admin needed).
# 1) wait DB open  2) create HCCHECK user  3) run 01 schema  4) run 02 seed  5) verify counts
$ErrorActionPreference = 'Continue'
$log  = 'F:\DouBao\health-check-system\scripts\rebuild-stageC.log'
$done = 'F:\DouBao\health-check-system\scripts\stageC.done'
Remove-Item $done -ErrorAction SilentlyContinue
Start-Transcript -Path $log -Force | Out-Null

$oh   = 'F:\WINDOWS.X64_193000_db_home'
$base = 'F:\DouBao\health-check-system'
$dsn  = '127.0.0.1:1521/ORCL19'
$env:NLS_LANG = 'AMERICAN_AMERICA.AL32UTF8'

Write-Output "STAGE_C_START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"

# 1) wait until database is READ WRITE
Write-Output "WAIT_DB_OPEN_BEGIN"
$ready = $false
for ($i = 0; $i -lt 40; $i++) {
    $probe = "SET ECHO OFF FEEDBACK OFF PAGESIZE 0`nSELECT 'OPEN_OK' FROM v`$database WHERE open_mode='READ WRITE';`nEXIT;`n"
    $out = $probe | & "$oh\bin\sqlplus.exe" -S "system/<SYSTEM_PASSWORD>@//$dsn" 2>&1
    if ("$out" -match 'OPEN_OK') { $ready = $true; break }
    Start-Sleep -Seconds 5
}
Write-Output "DB_READY=$ready"
if (-not $ready) {
    Write-Output "DB_NOT_READY_ABORT"
    Stop-Transcript | Out-Null
    "FAIL db not ready" | Out-File -FilePath $done -Encoding ascii
    exit 1
}

# 2) create HCCHECK user as system
Write-Output "CREATE_USER_BEGIN"
"EXIT" | & "$oh\bin\sqlplus.exe" -S "system/<SYSTEM_PASSWORD>@//$dsn" ("@" + $base + "\sql\03_create_hccheck_user.sql") 2>&1 | Out-String | Write-Output
Write-Output "CREATE_USER_DONE"

# 3) schema DDL as HCCHECK
Write-Output "RUN_SCHEMA_BEGIN"
"EXIT" | & "$oh\bin\sqlplus.exe" -S "HCCHECK/<HCCHECK_PASSWORD>@//$dsn" ("@" + $base + "\sql\01_schema_mvp.sql") 2>&1 | Out-String | Write-Output
Write-Output "RUN_SCHEMA_DONE"

# 4) seed data as HCCHECK
Write-Output "RUN_SEED_BEGIN"
"EXIT" | & "$oh\bin\sqlplus.exe" -S "HCCHECK/<HCCHECK_PASSWORD>@//$dsn" ("@" + $base + "\sql\02_seed_dict.sql") 2>&1 | Out-String | Write-Output
Write-Output "RUN_SEED_DONE"

# 5) verify row counts
Write-Output "VERIFY_BEGIN"
$verify = @'
SET ECHO OFF
SET FEEDBACK OFF
SET PAGESIZE 100
SELECT 'DICT_TYPE='||COUNT(*) FROM T_DICT_TYPE;
SELECT 'DICT_ITEM='||COUNT(*) FROM T_DICT_ITEM;
SELECT 'ICD_CATEGORY='||COUNT(*) FROM T_ICD_CATEGORY;
SELECT 'ICD_DISEASE='||COUNT(*) FROM T_ICD_DISEASE;
EXIT;
'@
$verify | & "$oh\bin\sqlplus.exe" -S "HCCHECK/<HCCHECK_PASSWORD>@//$dsn" 2>&1 | Out-String | Write-Output

Write-Output "STAGE_C_DONE $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Stop-Transcript | Out-Null
"DONE $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')" | Out-File -FilePath $done -Encoding ascii
