' DeskPulse Silent Background Launcher
' Runs DeskPulse with 0 console windows and 0 terminal popups.
' The tracker runs silently in the background, visible in the Windows System Tray.

Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)

Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = scriptDir

' 0 = Hide window completely, False = Do not wait for process to finish
WshShell.Run "pythonw.exe main.py --no-browser", 0, False
