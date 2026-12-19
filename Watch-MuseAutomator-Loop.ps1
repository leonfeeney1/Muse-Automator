# Watch-MuseAutomator-Loop.ps1 -- keeps the bridge alive.
# Loops forever: if the bridge python is not running, start it.
# Started at logon by the MuseAutomator-Watchdog Startup shortcut
# (created by Install-MuseAutomator.bat). Checks every 5 minutes.
# The install folder is %LOCALAPPDATA%\MuseAutomator, so this works on any
# machine, not just Alan's.
$script = Join-Path $env:LOCALAPPDATA "MuseAutomator\muse_automator.py"
while ($true) {
    $running = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*muse_automator.py*" }
    if (-not $running) {
        Start-Process -FilePath "py.exe" -ArgumentList "-3", "`"$script`"" -WindowStyle Hidden
    }
    Start-Sleep -Seconds 300
}
