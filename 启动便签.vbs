Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
mainPy = fso.BuildPath(scriptDir, "main.py")

pythonwPath = "E:\Anaconda3\pythonw.exe"
If Not fso.FileExists(pythonwPath) Then
    pythonwPath = "pythonw.exe"
End If

shell.CurrentDirectory = scriptDir
shell.Run """" & pythonwPath & """ """ & mainPy & """", 0, False
