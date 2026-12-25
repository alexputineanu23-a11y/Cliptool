@echo off
setlocal
chcp 65001 >nul
title Program clipping TikTok
cd /d "%~dp0"

rem --- gaseste Python: incearca python, py, apoi caile standard de instalare ---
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
    "%ProgramFiles%\Python312\python.exe"
    "%ProgramFiles%\Python311\python.exe"
  ) do (
    if not defined PY (
      if exist %%P set "PY=%%P"
    )
  )
)

if not defined PY (
  echo.
  echo Nu gasesc Python in fereastra asta, desi il ai instalat.
  echo Motivele cele mai dese:
  echo   1. Fereastra a fost deschisa inainte de instalare - inchide-o si deschide una noua.
  echo   2. La instalare nu a fost bifat "Add Python to PATH".
  echo.
  echo Ce gaseste Windows acum:
  where python
  where py
  echo.
  pause
  exit /b
)

echo Folosesc Python: %PY%
%PY% -c "import yt_dlp" >nul 2>&1
if errorlevel 1 (
  echo Se instaleaza dependintele...
  %PY% -m pip install -r requirements.txt
)

where ffmpeg >nul 2>&1
if errorlevel 1 (
  echo.
  echo ATENTIE: ffmpeg nu e gasit. Fara el programul nu poate taia / lipi clipurile.
  echo Ruleaza install.bat o data, ca ti-l instaleaza singur, apoi porneste din nou run.bat.
  echo.
  pause
)

:inceput
echo.
echo ========================================
echo  Program clipping TikTok
echo ========================================
echo.
set "LINK="
set /p LINK="Lipeste linkul de YouTube: "
if "%LINK%"=="" goto fara_link

set "NR=3"
set /p NR="Cate clipuri vrei? [3]: "
if "%NR%"=="" set "NR=3"

echo.
echo Formate:
echo   1 = classic (fundal blurat)
echo   2 = podcast (fundal crem, titlu sus, video la mijloc)
set "FMT=1"
set /p FMT="Alege formatul [1]: "
if "%FMT%"=="" set "FMT=1"

set ARGS=--momente %NR%
if "%FMT%"=="2" goto format_podcast
goto ruleaza

:format_podcast
set ARGS=%ARGS% --format podcast
set "SPEAKER="
set /p SPEAKER="Numele vorbitorului (Enter = fara nume): "
if not "%SPEAKER%"=="" set ARGS=%ARGS% --speaker "%SPEAKER%"
set "ROLE="
set /p ROLE="Rolul vorbitorului (Enter = fara rol): "
if not "%ROLE%"=="" set ARGS=%ARGS% --role "%ROLE%"
set "HEADLINE="
set /p HEADLINE="Titlul de sus (Enter = hook automat): "
if not "%HEADLINE%"=="" set ARGS=%ARGS% --headline "%HEADLINE%"
goto ruleaza

:ruleaza
echo.
echo Se lucreaza, nu inchide fereastra...
echo.
%PY% clipper.py "%LINK%" %ARGS%

echo.
echo ----------------------------------------
echo Gata. Clipurile sunt in folderul "clipuri".
echo ----------------------------------------
echo.
set "DINNOU=n"
set /p DINNOU="Mai faci alt clip? (d/n): "
if /i "%DINNOU%"=="d" goto inceput
if /i "%DINNOU%"=="da" goto inceput
pause
exit /b

:fara_link
echo Nu ai pus niciun link.
pause
goto inceput
