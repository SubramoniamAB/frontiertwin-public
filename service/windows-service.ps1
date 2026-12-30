# FrontierTwin: install / remove autostart on Windows (Task Scheduler)
# Developer: Subramoniam AB (SAB)
#
#   powershell -ExecutionPolicy Bypass -File service\windows-service.ps1                 start at logon (current user)
#   powershell -ExecutionPolicy Bypass -File service\windows-service.ps1 -AtStartup      start at boot, before logon (run as Administrator)
#   powershell -ExecutionPolicy Bypass -File service\windows-service.ps1 -OpenFirewall   also allow other machines (run as Administrator)
#   powershell -ExecutionPolicy Bypass -File service\windows-service.ps1 -Remove
#   powershell -ExecutionPolicy Bypass -File service\windows-service.ps1 -Status
param(
    [switch]$AtStartup,
    [switch]$OpenFirewall,
    [switch]$Remove,
    [switch]$Status
)
$ErrorActionPreference = "Stop"
$TaskName = "FrontierTwin"
$AppDir = Split-Path -Parent $PSScriptRoot

if ($Status) {
    Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue | Get-ScheduledTaskInfo | Format-List TaskName, LastRunTime, LastTaskResult, NextRunTime
    exit 0
}
if ($Remove) {
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Remove-NetFirewallRule -DisplayName $TaskName -ErrorAction SilentlyContinue
    Write-Host "Removed $TaskName. App files in $AppDir were not touched."
    exit 0
}

# --- find Python 3.8+ (py launcher first, then python) ---
$Check = "import sys; print(sys.executable if sys.version_info >= (3, 8) else '')"
function Find-Python {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $e = & py -3 -c $Check 2>$null
        if ($e) { return $e.Trim() }
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $e = & python -c $Check 2>$null
        if ($e) { return $e.Trim() }
    }
    return $null
}
$Py = Find-Python
if (-not $Py) {
    Write-Host "Python 3.8+ not found. Install it:  winget install --id Python.Python.3.12 -e   (then open a new PowerShell)"
    exit 1
}
# pythonw.exe runs without a console window
$PyW = Join-Path (Split-Path $Py) "pythonw.exe"
if (-not (Test-Path $PyW)) { $PyW = $Py }

$Action = New-ScheduledTaskAction -Execute $PyW -Argument "`"$AppDir\ft.py`" serve" -WorkingDirectory $AppDir
$Settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

if ($AtStartup) {
    $Trigger = New-ScheduledTaskTrigger -AtStartup
    $Principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
} else {
    $Trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
    $Principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
}

Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Principal $Principal -Description "FrontierTwin dashboard (developer: Subramoniam AB)" | Out-Null
Start-ScheduledTask -TaskName $TaskName

$Port = 8080
try { $Port = (Get-Content "$AppDir\config.json" -Raw | ConvertFrom-Json).port } catch {}
if ($OpenFirewall) {
    Remove-NetFirewallRule -DisplayName $TaskName -ErrorAction SilentlyContinue
    New-NetFirewallRule -DisplayName $TaskName -Direction Inbound -Protocol TCP -LocalPort $Port -Action Allow | Out-Null
    Write-Host "Firewall: port $Port open for other machines."
}
$When = "at logon"
if ($AtStartup) { $When = "at boot" }
Write-Host "FrontierTwin runs in the background and starts $When."
Write-Host "Open: http://localhost:$Port"
