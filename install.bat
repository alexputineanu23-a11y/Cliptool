@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
for %%P in (python py) do (
  if not defined PY (
    %%P --version >nul 2>&1
    if not errorlevel 1 set "PY=%%P"
  )
)
if not defined PY (
  for %%P in (
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
  ) do (
    if not defined PY (
      if exist %%P set "PY=%%P"
    )
  )
)
if not defined PY (
  echo Nu gasesc Python. Inchide fereastra, deschide una noua, sau reinstaleaza Python cu "Add Python to PATH" bifat.
  pause
  exit /b
)
echo Folosesc Python: %PY%
echo Se instaleaza dependintele...
%PY% -m pip install -r requirements.txt
%PY% -m yt_dlp --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo yt-dlp tot nu merge. Incearca manual in Command Prompt:
  echo   pip install yt-dlp
  echo si noteaza mesajul exact care apare.
  pause
  exit /b
)
where ffmpeg >nul 2>&1
if not errorlevel 1 goto gata
echo.
echo ffmpeg lipseste. Il instalez singur cu winget...
where winget >nul 2>&1
if errorlevel 1 (
  echo Nu gasesc winget pe PC-ul asta. Instaleaza ffmpeg manual:
  echo   https://www.gyan.dev/ffmpeg/builds/ - varianta "release full",
  echo   dezarhivezi si adaugi folderul bin in PATH.
  pause
  exit /b
)
winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
where ffmpeg >nul 2>&1
if errorlevel 1 (
  echo.
  echo ffmpeg s-a instalat, dar fereastra asta nu-l vede inca in PATH.
  echo Inchide fereastra si deschide una noua, apoi porneste run.bat.
  pause
  exit /b
)
:gata
echo.
echo Gata. Acum poti porni programul cu run.bat
pause
