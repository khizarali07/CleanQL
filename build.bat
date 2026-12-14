@echo off
setlocal
set BISON=win_bison
set FLEX=win_flex
if exist "%LOCALAPPDATA%\Programs\WinFlexBison\win_bison.exe" set BISON="%LOCALAPPDATA%\Programs\WinFlexBison\win_bison.exe"
if exist "%LOCALAPPDATA%\Programs\WinFlexBison\win_flex.exe" set FLEX="%LOCALAPPDATA%\Programs\WinFlexBison\win_flex.exe"
where gcc >nul 2>nul || (echo gcc missing from PATH.& exit /b 1)
if not exist build mkdir build
%BISON% -Wall -d -o build\dataclean.tab.c src\dataclean.y
if errorlevel 1 exit /b 1
%FLEX% --wincompat -o build\lex.yy.c src\dataclean.l
if errorlevel 1 exit /b 1
gcc -std=c11 -Wall -Wextra -O2 -o build\dataclean-parser.exe src\main.c build\dataclean.tab.c build\lex.yy.c
if errorlevel 1 exit /b 1
del /q build\dataclean.tab.c build\dataclean.tab.h build\lex.yy.c >nul 2>nul
echo Build succeeded. Run: python dataclean.py examples\sales.dc
