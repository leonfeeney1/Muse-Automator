Set sh = CreateObject("WScript.Shell")
dest = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%\MuseAutomator")
q = Chr(34)
cmd = "powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File " & q & dest & "\Start-MuseAutomator-Hidden.ps1" & q
sh.Run cmd, 0, False
