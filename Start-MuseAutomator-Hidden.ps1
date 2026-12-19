$dest = Join-Path $env:LOCALAPPDATA 'MuseAutomator'
$log = Join-Path $dest 'launcher.log'
"$(Get-Date -Format o) launcher start" | Out-File $log -Append
try {
  $bridge = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'muse_automator.py' }
  if (-not $bridge) { Start-Process py.exe -ArgumentList '-3',"`"$dest\muse_automator.py`"" -WindowStyle Hidden; 'bridge started' | Out-File $log -Append } else { 'bridge already running' | Out-File $log -Append }
  Start-Process powershell.exe -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-WindowStyle','Hidden','-File',"`"$dest\MuseAutomator-Tray.ps1`"" -WindowStyle Hidden
  'tray started' | Out-File $log -Append
  Start-Process powershell.exe -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-WindowStyle','Hidden','-File',"`"$dest\Watch-MuseAutomator-Loop.ps1`"" -WindowStyle Hidden
  'watchdog started' | Out-File $log -Append
} catch { "ERROR: $($_.Exception.Message)" | Out-File $log -Append }
