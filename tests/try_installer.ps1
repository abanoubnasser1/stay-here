# Installs quietly, starts the program both ways, checks for errors, then uninstalls. Meant for a clean machine.
param([Parameter(Mandatory)][string]$Setup)
$ErrorActionPreference = "Stop"
$app = "$env:LOCALAPPDATA\Programs\Stay Here"
$log = "$env:LOCALAPPDATA\Stay Here Data\stay_here.log"
if (Test-Path $app) { throw "Stay Here is already installed here; not touching it." }

$p = Start-Process (Resolve-Path $Setup) "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "installer exit code $($p.ExitCode)" }
$exe = "$app\Stay Here.exe"
if (-not (Test-Path $exe)) { throw "program not installed" }

foreach ($mode in @("--demo", "")) {
  $run = if ($mode) { Start-Process $exe $mode -PassThru } else { Start-Process $exe -PassThru }
  Start-Sleep 20
  $run.Refresh()
  if ($run.HasExited) { throw "'$mode': closed by itself, exit code $($run.ExitCode)" }
  Write-Host "'$mode': window title '$($run.MainWindowTitle)'"
  if ($run.MainWindowTitle -notlike "*Stay Here") { throw "'$mode': unexpected window" }
  Stop-Process $run; $run.WaitForExit()
}
if ((Test-Path $log) -and (Select-String -Path $log -Pattern "Traceback" -Quiet)) { Get-Content $log; throw "errors in the log" }

Start-Process "$app\unins000.exe" "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -Wait
Start-Sleep 5
if (Test-Path $exe) { throw "uninstall left the program behind" }
Write-Host "installer OK"
