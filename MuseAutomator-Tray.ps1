# MuseAutomator-Tray.ps1 -- system tray icon for Muse Automator 2.16.6.
# Shows the Muse Automator logo in the hidden icons area. The tooltip says
# whether the bridge is running (checked every 30 s). Double-click opens
# the dashboard; right-click gives Open Dashboard, Restart Bridge,
# Start on login (on/off), and Exit Tray Icon. Runs hidden; started at
# logon by the MuseAutomator-Tray Startup shortcut (created by
# Install-MuseAutomator.bat).
# The install folder is %LOCALAPPDATA%\MuseAutomator, so this works on any
# machine, not just Alan's.
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$script:Dest = Join-Path $env:LOCALAPPDATA "MuseAutomator"
$script:token = (Get-Content (Join-Path $script:Dest "bridge_token.txt") -Raw).Trim()
$script:dashboardUrl = "http://127.0.0.1:8432/dashboard?token=$($script:token)"
$script:bridgeScript = Join-Path $script:Dest "muse_automator.py"

# --- autostart: the Startup shortcut that starts the bridge at logon ------
# Turning it off only affects the NEXT logon -- it never stops the bridge
# that is already running. Built the same way the installer builds it.
$script:startupDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs\Startup"
$script:autostartLink = Join-Path $script:startupDir "MuseAutomator.lnk"
function Test-Autostart { return (Test-Path $script:autostartLink) }
function Set-Autostart([bool]$on) {
    if ($on) {
        if (Test-Path $script:autostartLink) { return }
        $q = [char]34
        $s = New-Object -ComObject WScript.Shell
        $l = $s.CreateShortcut($script:autostartLink)
        $l.TargetPath = "C:\Windows\System32\wscript.exe"
        $l.Arguments = $q + $script:Dest + "\Start-MuseAutomator-Hidden.vbs" + $q
        $l.WorkingDirectory = $script:Dest
        $l.Description = "Muse Automator 2.16.6 bridge. Starts at logon."
        $l.Save()
    } else {
        if (Test-Path $script:autostartLink) { Remove-Item $script:autostartLink -Force }
    }
}

# --- icon: the Muse Automator logo (muse-automator-logo.ico, in this folder) ------
function Get-BridgeIcon {
    $icoPath = Join-Path $script:Dest "muse-automator-logo.ico"
    if (Test-Path $icoPath) {
        return New-Object System.Drawing.Icon($icoPath)
    }
    return [System.Drawing.SystemIcons]::Application
}
$script:icon = Get-BridgeIcon

function Test-BridgeRunning {
    $p = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*muse_automator.py*" }
    return ($null -ne $p)
}

$script:notify = New-Object System.Windows.Forms.NotifyIcon
$script:notify.Icon = $script:icon
$script:notify.Visible = $true

function Update-TrayIcon {
    if (Test-BridgeRunning) {
        $script:notify.Text = "Muse Automator 2.16.6 - Running"
    } else {
        $script:notify.Text = "Muse Automator 2.16.6 - NOT RUNNING"
    }
}
Update-TrayIcon

$menu = New-Object System.Windows.Forms.ContextMenuStrip
$itemOpen = $menu.Items.Add("Open Dashboard")
$itemOpen.Add_Click({ Start-Process $script:dashboardUrl })
$itemRestart = $menu.Items.Add("Restart Bridge")
$itemRestart.Add_Click({
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like "*muse_automator.py*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep 2
    Start-Process -FilePath "py.exe" -ArgumentList "-3", "`"$($script:bridgeScript)`"" -WindowStyle Hidden
    Start-Sleep 3
    Update-TrayIcon
})
$itemAutostart = $menu.Items.Add("Start on login")
$itemAutostart.CheckOnClick = $true
$itemAutostart.Checked = Test-Autostart
$itemAutostart.Add_Click({
    Set-Autostart $this.Checked
    $this.Checked = Test-Autostart
})
$itemExit = $menu.Items.Add("Exit Tray Icon")
$itemExit.Add_Click({ $script:notify.Visible = $false; [System.Windows.Forms.Application]::Exit() })
$script:notify.ContextMenuStrip = $menu
$script:notify.Add_DoubleClick({ Start-Process $script:dashboardUrl })

$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 30000
$timer.Add_Tick({ Update-TrayIcon })
$timer.Start()

[System.Windows.Forms.Application]::Run()
