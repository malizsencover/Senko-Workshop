@echo off
setlocal
cd /d "%~dp0"
if not exist out mkdir out
if not defined VCToolsInstallDir (
  for /f "usebackq tokens=*" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VSPATH=%%i"
)
if not defined VCToolsInstallDir call "%VSPATH%\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64
if not defined VCToolsInstallDir exit /b 1
python -B prepare_native.py --check || exit /b 1
rc /nologo /fo out\app.res app.rc || exit /b 1
cl /nologo /std:c++17 /O2 /EHsc /utf-8 /MT /Foout\launcher.obj src\win.cpp out\app.res /link /OUT:out\SenkoLauncher.exe /SUBSYSTEM:WINDOWS /MANIFEST:NO advapi32.lib ole32.lib uuid.lib user32.lib gdi32.lib shell32.lib bcrypt.lib || exit /b 1
