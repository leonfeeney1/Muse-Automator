@echo off
REM Install-MuseAutomator.bat -- one-click installer for Muse Automator 2.16.6.
REM
REM Double-click this file to install Muse Automator on a Windows laptop.
REM It installs to %LOCALAPPDATA%\MuseAutomator, creates Startup shortcuts
REM (bridge, watchdog, tray icon) and a Desktop dashboard shortcut,
REM then starts the bridge, opens the dashboard, and takes you to your
REM own Muse with the link and token already copied to your clipboard.
REM
REM The installer asks for a password first -- ask the person who gave you this installer.
REM If Python or Tailscale is missing, the installer installs it for you
REM with winget (a permission prompt may appear -- click Yes to continue).
REM Re-running it updates the files and restarts the bridge.
setlocal
title Muse Automator 2.16.6 installer

set "SRC=%~dp0"
set "DEST=%LOCALAPPDATA%\MuseAutomator"
REM Stored as a SHA-256 hash only. The plain password is nowhere in this file.
set "HASH=4997a509c7131d75d7fbbbdae0cc0031c43b8fd43d784dd924046093faf58110"

echo.
echo  ===============================
echo  Muse Automator 2.16.6 -- installer
echo  ===============================
echo.
echo  This installs Muse Automator on your laptop so your own Muse can help you
echo  from your Muse app when you ask it to.
echo  It takes about a minute.
echo.

REM --- 0. Password gate: 3 attempts, input is hidden -----------------------
echo  First, the install password. Ask the person who gave you this installer if you do not have it.
echo.
set "ATTEMPTS=0"
:askpass
set /a ATTEMPTS+=1
if %ATTEMPTS% gtr 3 goto toomany
powershell -NoProfile -ExecutionPolicy Bypass -Command "$h='%HASH%'; $s=Read-Host 'Enter the Muse Automator install password' -AsSecureString; $p=[Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)); $c=[Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($p)); $x=[BitConverter]::ToString($c).Replace('-','').ToLower(); if($x -eq $h){exit 0}else{exit 1}"
if not errorlevel 1 goto passok
echo.
echo  Wrong password. Try again.
echo.
goto askpass
:toomany
echo.
echo  Too many wrong attempts. Install cancelled.
echo  Ask the person who gave you this installer for the password and run the installer again.
echo.
pause
exit /b 1
:passok
echo.
echo  Password accepted.
echo.

REM --- 0b. Preserve the existing token (so a re-run never replaces it) ------
REM If Muse Automator is already installed, save the current token NOW --
REM into a backup file -- before any process is stopped or any file is
REM copied. Step 4 then puts it back instead of making a new one.
REM A re-run can never silently replace a working token.
REM This runs in PowerShell, not batch: batch's if-exist + set /p inside
REM a parenthesised block silently failed to keep the token on a re-run
REM (no backup was ever written and a fresh token was made instead).
REM PowerShell has no such block-parsing quirk, and the backup FILE --
REM not a batch variable -- is what step 4 restores from.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%DEST%'; $f=Join-Path $d 'bridge_token.txt'; $b=Join-Path $d 'bridge_token.txt.bak'; if (Test-Path $f) { $t=''+(Get-Content $f -Raw); $t=$t.Trim(); if ($t) { Copy-Item $f $b -Force; Write-Host 'Existing token found - keeping it.' } else { Remove-Item $b -Force -ErrorAction SilentlyContinue; Write-Host 'Token file was empty - a fresh token will be created.' } } else { Remove-Item $b -Force -ErrorAction SilentlyContinue; Write-Host 'No token found - a fresh token will be created.' }"

REM --- 0c. LOUD CHECK: the token backup must really exist and match ---------
REM If a token existed, its backup MUST be there and identical. If not, stop
REM now -- loudly -- before anything is stopped or copied, so the working
REM token is never silently lost or replaced.
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%DEST%'; $f=Join-Path $d 'bridge_token.txt'; $b=Join-Path $d 'bridge_token.txt.bak'; if (Test-Path $f) { $t=(''+(Get-Content $f -Raw)).Trim(); if ($t) { if (-not (Test-Path $b)) { exit 3 }; $bt=(''+(Get-Content $b -Raw)).Trim(); if ($bt -ne $t) { exit 3 } } }; exit 0"
if errorlevel 3 goto tokenfail
if errorlevel 1 goto tokenfail

REM --- 1. Python: install it automatically if it is missing -----------------
echo  [1/9] Checking for Python...
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-Command py -ErrorAction SilentlyContinue) { py --version >$null 2>&1; if ($LASTEXITCODE -eq 0) { exit 0 } else { exit 2 } }; if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { exit 1 }; Write-Host 'Python was not found. Installing it now with winget...'; Write-Host '(A prompt may appear asking for permission - click Yes to continue.)'; winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements --override '/passive PrependPath=1'; if ($LASTEXITCODE -ne 0) { exit 1 }; $m=[Environment]::GetEnvironmentVariable('Path','Machine'); $u=[Environment]::GetEnvironmentVariable('Path','User'); $env:Path=$m+';'+$u; $pyHome=Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312'; if (Test-Path $pyHome) { $env:Path=$pyHome+';'+$pyHome+'\Scripts;'+$env:Path }; if (Get-Command py -ErrorAction SilentlyContinue) { py --version >$null 2>&1; if ($LASTEXITCODE -eq 0) { exit 0 } else { exit 2 } } else { exit 2 }"
if errorlevel 2 goto pythonfail
if errorlevel 1 goto pythonfail
echo  Python found.
echo.
goto pythonokdone
:pythonfail
echo.
echo  Python could not be installed automatically.
echo  Install Python 3 first, then run this installer again:
echo    https://www.python.org/downloads/
echo  On the download page, tick 'Add python.exe to PATH' during setup.
echo  Or install Python from the Microsoft Store.
echo.
pause
exit /b 1
:pythonokdone

REM --- 2. Stop any old Muse Automator processes (so re-running is clean) ---------
echo  [2/9] Stopping any old Muse Automator processes...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$b='muse_automator.py'; $t='MuseAutomator-'+'Tray.ps1'; $w='Watch-MuseAutomator-'+'Loop.ps1'; Get-CimInstance Win32_Process -Filter 'Name=''python.exe''' | Where-Object { $_.CommandLine -like ('*'+$b+'*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Get-CimInstance Win32_Process -Filter 'Name=''powershell.exe''' | Where-Object { ($_.CommandLine -like ('*'+$t+'*')) -or ($_.CommandLine -like ('*'+$w+'*')) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
timeout /t 2 /nobreak >nul
echo  Done.
echo.

REM --- 3. Copy the files -----------------------------------------------------
echo  [3/9] Copying Muse Automator files to %DEST%...
if not exist "%DEST%" mkdir "%DEST%"
for %%F in (muse_automator.py agent-desktop.exe vcruntime140.dll vcruntime140_1.dll muse-automator-logo.ico muse-automator-logo.png MuseAutomator-Tray.ps1 Watch-MuseAutomator-Loop.ps1 Run-MuseAutomator.bat Start-MuseAutomator-Hidden.vbs Start-MuseAutomator-Hidden.ps1) do (
  if not exist "%SRC%%%F" (
    echo  WARNING: %%F not found next to this installer -- skipped.
  ) else (
    copy /y "%SRC%%%F" "%DEST%\" >nul
  )
)
echo  Files copied.
echo.

REM --- 4. Token: fresh on first install, keep it on re-run -------------------
echo  [4/9] Setting up the security token...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%DEST%'; $f=Join-Path $d 'bridge_token.txt'; $b=Join-Path $d 'bridge_token.txt.bak'; $kept=$false; if (Test-Path $b) { Copy-Item $b $f -Force; $kept=$true } elseif (Test-Path $f) { $t=''+(Get-Content $f -Raw); $t=$t.Trim(); if ($t) { $kept=$true } else { Remove-Item $f -Force -ErrorAction SilentlyContinue } }; if ($kept) { Write-Host 'Existing token kept.' } else { $r=New-Object byte[] 16; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($r); $n=[BitConverter]::ToString($r).Replace('-','').ToLower(); Set-Content -Path $f -Value $n -NoNewline; Write-Host 'A fresh token was created.' }"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%DEST%'; $f=Join-Path $d 'bridge_token.txt'; $b=Join-Path $d 'bridge_token.txt.bak'; if (-not (Test-Path $f)) { exit 4 }; $t=(''+(Get-Content $f -Raw)).Trim(); if ($t.Length -lt 16) { exit 4 }; if (Test-Path $b) { $bt=(''+(Get-Content $b -Raw)).Trim(); if ($bt -and ($bt -ne $t)) { exit 4 } }; exit 0"
if errorlevel 4 goto tokenfail
if errorlevel 1 goto tokenfail
set /p TOKEN=<"%DEST%\bridge_token.txt"
if "%TOKEN%"=="" goto tokenfail
echo  Token check passed - your token is safe and unchanged.
echo  Token saved in %DEST%\bridge_token.txt -- keep it private.
goto tokenok
:tokenfail
echo.
echo  ============================================================
echo  ERROR: THE TOKEN SAFETY CHECK FAILED. INSTALL STOPPED.
echo  ============================================================
echo.
echo  The installer could not prove your existing token was
echo  preserved, so it stopped instead of risking a silent change.
echo  Your current token file was NOT replaced by this check.
echo.
echo  What to do: run the installer again. If this message comes
echo  back, tell the person who gave you this installer exactly what it says before doing anything
echo  else -- do not delete bridge_token.txt.
echo.
pause
exit /b 1
:tokenok
echo.

REM --- 5. Shortcuts: Startup (bridge, watchdog, tray) + Desktop -------------
echo  [5/9] Creating shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%DEST%'; $q=[char]34; $s=New-Object -ComObject WScript.Shell; $st=$env:APPDATA+'\Microsoft\Windows\Start Menu\Programs\Startup'; Remove-Item ($st+'\MuseAutomator-Watchdog.lnk') -Force -ErrorAction SilentlyContinue; Remove-Item ($st+'\MuseAutomator-Tray.lnk') -Force -ErrorAction SilentlyContinue; $l=$s.CreateShortcut($st+'\MuseAutomator.lnk'); $l.TargetPath='C:\Windows\System32\wscript.exe'; $l.Arguments=$q+$d+'\Start-MuseAutomator-Hidden.vbs'+$q; $l.WorkingDirectory=$d; $l.Description='Muse Automator 2.16.6. Starts bridge, tray and watchdog hidden at logon.'; $l.Save()"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=New-Object -ComObject WScript.Shell; $dk=[Environment]::GetFolderPath('Desktop'); $l=$s.CreateShortcut($dk+'\Muse Automator Dashboard.lnk'); $l.TargetPath='C:\Windows\System32\rundll32.exe'; $l.Arguments='url.dll,FileProtocolHandler http://127.0.0.1:8432/dashboard?token=%TOKEN%'; $l.Description='Muse Automator 2.16.6 dashboard'; $l.Save()"
echo  Shortcuts created.
echo.

REM --- 6. Start the bridge, watchdog, and tray now ---------------------------
echo  [6/9] Starting the bridge...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$q=[char]34; Start-Process -FilePath 'py.exe' -ArgumentList '-3', ($q+'%DEST%\muse_automator.py'+$q) -WorkingDirectory '%DEST%' -WindowStyle Hidden"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$q=[char]34; Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',($q+'%DEST%\Watch-MuseAutomator-Loop.ps1'+$q) -WindowStyle Hidden"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$q=[char]34; Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile','-WindowStyle','Hidden','-ExecutionPolicy','Bypass','-File',($q+'%DEST%\MuseAutomator-Tray.ps1'+$q) -WindowStyle Hidden"
echo  Bridge, watchdog, and tray icon started.
echo.

REM --- 7. Verify and open the dashboard --------------------------------------
echo  [7/9] Checking the bridge answers...
set "DASH=http://127.0.0.1:8432/dashboard?token=%TOKEN%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ok=$false; for($i=0;$i -lt 15;$i++){ try { $r=Invoke-RestMethod -Uri 'http://127.0.0.1:8432/api/system' -Headers @{ 'X-Token'='%TOKEN%' } -TimeoutSec 3; $ok=$true; break } catch { Start-Sleep 1 } }; if($ok){exit 0}else{exit 1}" >nul 2>&1
if not errorlevel 1 goto verified
echo  WARNING: the bridge did not answer yet. It may still be starting.
echo  Try opening the dashboard in a moment.
goto done
:verified
echo  The bridge is answering.
:done
echo.

REM --- 8. Remote access: set up your own funnel link automatically -----------
REM The installer sets up Tailscale + the funnel itself, so there are no
REM manual commands for you. If any step fails, the local bridge and
REM dashboard still work -- see the README for the manual fallback.
echo  [8/9] Setting up your remote link (so your own Muse can reach you)...
set "FUNNEL="
where tailscale >nul 2>&1
if not errorlevel 1 goto tailscaleok
echo  Tailscale is not installed yet. Trying to install it now...
winget install --id Tailscale.Tailscale -e --accept-source-agreements --accept-package-agreements
where tailscale >nul 2>&1
if not errorlevel 1 goto tailscaleok
if exist "%ProgramFiles%\Tailscale\tailscale.exe" goto tailscaleok
echo.
echo  Could not install Tailscale automatically.
echo  Install it from https://tailscale.com/download, then run this
echo  installer again to set up your link. The bridge and dashboard
echo  already work on this laptop.
echo.
goto funneldone
:tailscaleok
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ts=(Get-Command tailscale -ErrorAction SilentlyContinue).Source; if(-not $ts){$ts=Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'}; if(-not (Test-Path $ts)){exit 10}; & $ts status >$null 2>&1; if($LASTEXITCODE -ne 0){Write-Host 'Tailscale is not logged in yet. A browser window will open - sign in there, then come back here.'; & $ts login; & $ts status >$null 2>&1; if($LASTEXITCODE -ne 0){exit 11}}; & $ts serve --bg --https=443 --set-path=/automator --yes http://127.0.0.1:8432; if($LASTEXITCODE -ne 0){exit 12}; & $ts funnel --bg --yes 443; if($LASTEXITCODE -ne 0){exit 13}; $j=& $ts status --json | ConvertFrom-Json; $d=$j.Self.DNSName.TrimEnd('.'); if(-not $d){exit 14}; $u='https://'+$d+'/automator'; Set-Content -Path '%DEST%\funnel-link.txt' -Value $u -NoNewline; exit 0"
if not errorlevel 1 goto funnelok
echo.
echo  Your remote link could not be set up automatically.
echo  The bridge and dashboard already work on this laptop.
echo  See the README for the manual steps to set up your link.
echo.
goto funneldone
:funnelok
set /p FUNNEL=<"%DEST%\funnel-link.txt"
echo  Your remote link is ready.
:funneldone
echo.

REM --- 9. Hand off to your own Muse: copy the details and open Muse --------
REM Copies your remote link + token to the clipboard, then brings you to
REM your own Muse: if a Muse window is already open it is focused, otherwise
REM https://muse.ai is opened in the browser. Just paste into your Muse chat.
echo  [9/9] Taking you to your own Muse...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%DEST%'; $link=''; if (Test-Path ($d+'\funnel-link.txt')) { $link=(Get-Content ($d+'\funnel-link.txt') -Raw).Trim() }; $tok=(Get-Content ($d+'\bridge_token.txt') -Raw).Trim(); if (-not $link) { $link='not set up yet - see README' }; $text='Muse Automator link: '+$link+[char]13+[char]10+'Token: '+$tok; $clip=$false; try { Set-Clipboard -Value $text; $clip=$true } catch { }; $found=$false; try { $ad=Join-Path $d 'agent-desktop.exe'; if (Test-Path $ad) { $out=& $ad list-windows 2>$null | Out-String; $j=$out | ConvertFrom-Json; $w=@($j.data) | Where-Object { $_.title -match 'Muse' } | Select-Object -First 1; if ($w) { & $ad focus-window --window-id $w.id --headed 2>$null; if ($LASTEXITCODE -eq 0) { $found=$true } } } } catch { }; if ($found) { Write-Host 'Found your Muse window - brought it to the front.' } else { Start-Process 'https://muse.ai'; Write-Host 'Opened your Muse in the browser.' }; if ($clip) { if ($link -eq 'not set up yet - see README') { Write-Host 'Your token is on your clipboard, but your remote link is not set up yet - see the README.' } else { Write-Host 'Your link and token are on your clipboard.' } } else { Write-Host 'Could not copy to the clipboard - copy the link and token from the screen below.' }; exit 0"
echo.
echo  ===============================
echo  Muse Automator 2.16.6 is installed.
echo  ===============================
echo.
echo  Dashboard: %DASH%
if not "%FUNNEL%"=="" echo  Your remote link: %FUNNEL%
if not "%FUNNEL%"=="" echo  Your link and token are on your clipboard - paste them into your Muse chat.
if "%FUNNEL%"=="" echo  Your remote link is not set up yet - see the README. Your token is on your clipboard.
echo  Your token is in: %DEST%\bridge_token.txt
echo  (Keep the token private. Anyone with it can control this laptop.)
echo.
echo  The bridge, watchdog, and tray icon will start automatically
echo  at every logon from now on.
echo  To uninstall, run Uninstall-MuseAutomator.bat.
echo.
start "" "%DASH%"
echo  The dashboard should now be open in your browser.
echo.
pause
exit /b 0
