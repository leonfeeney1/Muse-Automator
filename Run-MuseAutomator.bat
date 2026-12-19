@echo off
REM Run-MuseAutomator.bat -- one double-click starts Muse Automator 2.16.6.
REM Tries the `py` launcher. Pass extra args through, e.g.
REM   Run-MuseAutomator.bat --port 18432
REM Keep the window open -- closing it stops the bridge.
cd /d %~dp0
py -3 muse_automator.py %*
if errorlevel 1 (
  echo.
  echo The 'py' launcher was not found. Install Python 3 from
  echo https://www.python.org/downloads/ (tick 'Add python.exe to PATH')
  echo or from the Microsoft Store, then run this file again.
)
pause
