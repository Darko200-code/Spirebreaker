@echo off
cd /d "%~dp0"
title Building Spirebreaker
set PY=python
where py >nul 2>nul
if not errorlevel 1 set PY=py -3
%PY% --version >nul 2>nul
if errorlevel 1 goto nopython

echo.
echo  Step 1 of 3: getting the tools. This needs internet the first time.
%PY% -m pip install --upgrade pygame-ce pyinstaller
if errorlevel 1 goto failed

echo.
echo  Step 2 of 3: drawing the icon.
%PY% number_dungeon.py --make-icon spire.ico
if errorlevel 1 goto failed

echo.
echo  Step 3 of 3: building the game. This can take a few minutes.
%PY% -m PyInstaller --onefile --noconsole --clean --noconfirm --name Spirebreaker --icon spire.ico number_dungeon.py
if errorlevel 1 goto failed
copy /y "dist\Spirebreaker.exe" "Spirebreaker.exe" >nul
if errorlevel 1 goto failed

echo.
echo  DONE! Double-click Spirebreaker.exe to play.
pause
exit /b 0

:nopython
echo.
echo  Python was not found. Install it from https://www.python.org/downloads/
echo  Tick "Add python.exe to PATH" in the installer, then run this file again.
pause
exit /b 1

:failed
echo.
echo  Something went wrong. Take a photo or copy of the messages above.
pause
exit /b 1
