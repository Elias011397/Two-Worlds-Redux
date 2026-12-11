@echo off
rem Build the TWR overlay (d3d9.dll stand-in, 32-bit) into overlay\out\d3d9.dll
setlocal
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars32.bat" >nul || exit /b 1
cd /d "%~dp0"
if not exist out mkdir out
cl /nologo /O2 /MT /W3 /EHsc- /GS- /LD /D_CRT_SECURE_NO_WARNINGS overlay.cpp /Fo:out\ /Fe:out\d3d9.dll ^
   /link /DEF:d3d9.def /NOLOGO /SAFESEH:NO user32.lib gdi32.lib kernel32.lib || exit /b 1
echo build ok
