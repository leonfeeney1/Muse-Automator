@echo off
REM Uninstall-MuseAutomator.bat -- removes Muse Automator 2.16.6 from this laptop.
REM
REM It stops the bridge, watchdog, and tray icon, then removes the
REM Startup shortcuts and the Desktop dashboard shortcut.
REM It asks before deleting the install folder (%LOCALAPPDATA%\MuseAutomator).
REM No admin rights needed.
setlocal
title Muse Automator 2.16.6 uninstaller

set "DEST=%LOCALAPPDATA%\MuseAutomator"

echo.
echo  ===============================
echo  Muse Automator 2.16.6 -- uninstaller
echo  ===============================
echo.
echo  This stops Muse Automator and removes its shortcuts.
echo.

REM --- 1. Stop the bridge, watchdog, and tray --------------------------------
echo  [1/3] Stopping the bridge, watchdog, and tray icon...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$b='muse_automator.py'; $t='MuseAutomator-'+'Tray.ps1'; $w='Watch-MuseAutomator-'+'Loop.ps1'; Get-CimInstance Win32_Process -Filter 'Name=''python.exe''' | Where-Object { $_.CommandLine -like ('*'+$b+'*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Get-CimInstance Win32_Process -Filter 'Name=''powershell.exe''' | Where-Object { ($_.CommandLine -like ('*'+$t+'*')) -or ($_.CommandLine -like ('*'+$w+'*')) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
timeout /t 2 /nobreak >nul
echo  Done.
echo.

REM --- 2. Remove the shortcuts -----------------------------------------------
echo  [2/3] Removing shortcuts...
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
if exist "%STARTUP%\MuseAutomator.lnk" del "%STARTUP%\MuseAutomator.lnk"
if exist "%STARTUP%\MuseAutomator-Watchdog.lnk" del "%STARTUP%\MuseAutomator-Watchdog.lnk"
if exist "%STARTUP%\MuseAutomator-Tray.lnk" del "%STARTUP%\MuseAutomator-Tray.lnk"
if exist "%USERPROFILE%\Desktop\Muse Automator Dashboard.lnk" del "%USERPROFILE%\Desktop\Muse Automator Dashboard.lnk"
echo  Shortcuts removed.
echo.

REM --- 3. Ask before deleting the install folder -----------------------------
echo  [3/3] The install folder is %DEST%
echo  It holds the bridge, the token, and the tray icon.
echo.
choice /C YN /M "Delete the install folder as well"
if errorlevel 2 goto keepfolder
if exist "%DEST%" rmdir /s /q "%DEST%"
echo  Install folder deleted.
goto done
:keepfolder
echo  Install folder kept. You can delete it yourself later.
:done
echo.
echo  Muse Automator 2.16.6 is uninstalled.
echo.
pause
exit /b 0
