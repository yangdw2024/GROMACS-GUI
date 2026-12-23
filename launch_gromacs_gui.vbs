' Silent launcher for GROMACS-GUI (no console window flash)
Set objShell = CreateObject("WScript.Shell")
Set objFSO = CreateObject("Scripting.FileSystemObject")
strRoot = objFSO.GetParentFolderName(WScript.ScriptFullName)
strBat = objFSO.BuildPath(strRoot, "launch_gromacs_gui.bat")
If objFSO.FileExists(strBat) Then
    objShell.Run Chr(34) & strBat & Chr(34), 0, False
End If
