@echo off
set PYTHONUTF8=1
rem Double-click on Windows. The same steps as start.sh on a Mac: it says which copy this is, sets itself up the
rem first time (a minute or two, with the internet), stops an older copy of the pages that runs on this computer
rem (server\copies.py), takes the first free port from 8760 and opens the browser there. Not yet tried on a Windows
rem computer. No parenthesised blocks: a folder name like "Calder Hollis prototype (November 27)" would end them.
cd /d "%~dp0"
if not exist "server\copies.py" goto not_unzipped
set "PORTFILE=%TEMP%\calder-port-%RANDOM%%RANDOM%.txt"
set "LOG=%TEMP%\calder-setup-%RANDOM%%RANDOM%.txt"
rem Python 3.13 or 3.12, through the Python launcher. 3.14 and newer cannot install pandas 2.2.3.
set "PY="
py -3.13 -c "import sys" >nul 2>&1 && set "PY=py -3.13"
if not defined PY py -3.12 -c "import sys" >nul 2>&1 && set "PY=py -3.12"
rem A Python from the Microsoft Store has no launcher, but it has python3.13 or python3.12.
if not defined PY python3.13 -c "import sys" >nul 2>&1 && set "PY=python3.13"
if not defined PY python3.12 -c "import sys" >nul 2>&1 && set "PY=python3.12"
call :find_std

rem 1. Which copy this is.
echo.
if not defined STD goto say_folder
%STD% -m server.copies this
goto said_this
:say_folder
echo Calder Hollis prototype.
echo Its folder: %CD%
:said_this

rem 2. A newer copy is running: open it, and set nothing up here.
if not defined STD goto set_up
%STD% -m server.copies newer --port-file "%PORTFILE%"
if errorlevel 4 goto newer

rem 3. The set-up, once.
:set_up
mkdir ".calder-write-check" >nul 2>&1 && rmdir ".calder-write-check" && goto writable
if not exist ".venv\Scripts\python.exe" goto cannot_write
echo.
echo This folder cannot be written to. The pages open, but adding data and writing notes will not work.
echo Copy the whole folder into your Documents folder and start the copy to use them.
:writable
rem A .venv made with another Python, or one whose set-up was stopped half way (no pip, no packages), is made again.
if not exist ".venv\Scripts\python.exe" goto make_venv
.venv\Scripts\python -c "import sys; sys.exit(0 if (3, 12) <= sys.version_info[:2] <= (3, 13) else 1)" >nul 2>&1 && goto venv_python_ok
.venv\Scripts\python -c "import pandas, yaml, fastapi, uvicorn" >nul 2>&1 && goto venv_python_ok
echo.
echo The folder .venv was made with another Python, which cannot run the prototype. It is made again.
goto make_venv
:venv_python_ok
.venv\Scripts\python -m pip --version >nul 2>&1 && goto venv_ok
.venv\Scripts\python -c "import yaml, pandas, fastapi" >nul 2>&1 && goto venv_ok
echo.
echo The set-up in .venv is not complete. Making it again.
:make_venv
if not defined PY goto no_python
if exist ".venv" rmdir /s /q ".venv"
echo.
echo Setting up. This happens once, takes a minute or two, and needs the internet.
%PY% -m venv .venv >"%LOG%" 2>&1
if errorlevel 1 goto pip_failed
:venv_ok
.venv\Scripts\python -c "import yaml, pandas, openpyxl, fastapi, uvicorn, python_multipart, streamlit" >nul 2>&1 && goto packages_ok
echo Getting the packages the prototype needs. This happens once, and needs the internet.
echo It shows nothing for a minute or two while it works. Leave this window open.
.venv\Scripts\python -m pip install -q -r requirements.txt >"%LOG%" 2>&1
.venv\Scripts\python -c "import yaml, pandas, openpyxl, fastapi, uvicorn, python_multipart" >nul 2>&1 && goto packages_ok
goto pip_failed
:packages_ok
rem With a key file (.env) in this folder, new questions can be sent to the AI: the AI packages, once. The file
rem itself is never read here.
if not exist ".env" goto ai_ok
.venv\Scripts\python -c "import google.genai" >nul 2>&1 && goto ai_ok
echo A key file (.env) is here. Getting the AI packages, once.
.venv\Scripts\python -m pip install -q -r requirements-ai.txt >"%LOG%" 2>&1 || echo The AI packages could not be installed. Saved answers still work; new questions to the AI do not.
:ai_ok
rem The account list: built when it is missing or was built by an older version, with the saved AI answers.
.venv\Scripts\python -m calder_abm.db data\calder_abm.db >nul 2>&1 && goto built
echo Building the account list. Under a minute.
set CALDER_AI=saved
.venv\Scripts\python -m calder_abm.pipeline >"%LOG%" 2>&1
set "BUILT=%ERRORLEVEL%"
set CALDER_AI=
if not "%BUILT%"=="0" goto build_failed
:built
if exist "%LOG%" del "%LOG%"

rem 4. The checks before the pages start. ---------------------------------------------------------------------------
rem THE LEAD ADDS THEM HERE, as in start.sh, one line each, before any other copy is stopped. For example:
rem   .venv\Scripts\python -m calder_abm.check_settings || goto failed
rem   .venv\Scripts\python -m server.check || goto failed
rem End of the checks. -------------------------------------------------------------------------------------------

rem 5. Only one copy runs: stop the older ones. A newer one that started meanwhile is left running.
call :find_std
.venv\Scripts\python -m server.copies stop --port-file "%PORTFILE%"
if errorlevel 4 goto newer
if exist "%PORTFILE%" del "%PORTFILE%"

rem 6. The first free port, the browser once the pages answer, and the pages.
set "PORT="
for /f %%p in ('.venv\Scripts\python -m server.copies port 8760 8779') do set "PORT=%%p"
if not defined PORT set "PORT=8760"
echo.
echo The prototype is at http://127.0.0.1:%PORT% . The browser opens it by itself. Leave this window open while you use it. Close it to stop.
echo.
start "" /b .venv\Scripts\python -m server.copies open-when-ready %PORT%
.venv\Scripts\python -m server --port %PORT%
echo.
echo The prototype has stopped. To open it again, double-click this file again.
pause
exit /b 0

rem ------------------------------------------------------------------------------- what the window says when it stops
:newer
set "NEWER="
if exist "%PORTFILE%" set /p NEWER=<"%PORTFILE%"
if exist "%PORTFILE%" del "%PORTFILE%"
if defined NEWER start "" "http://127.0.0.1:%NEWER%/"
echo.
pause
exit /b 4

:not_unzipped
echo.
echo This starter cannot find the prototype's files beside it. If the zip was opened without unzipping it:
echo right-click the zip, choose Extract All, then double-click this file in the new folder.
echo.
pause
exit /b 1

:cannot_write
echo.
echo This folder cannot be written to, so the prototype cannot set itself up here: %CD%
echo Copy the whole folder into your Documents folder, then start the copy.
goto failed

:no_python
echo.
echo This needs Python 3.13 (or 3.12). Get the Windows installer of Python 3.13 from https://www.python.org/downloads/windows/ (not 3.14 or newer), install it, then double-click this file again.
goto failed

:pip_failed
echo.
findstr /i /c:"Permission denied" /c:"Access is denied" "%LOG%" >nul 2>&1 && goto pip_folder
findstr /i /c:"No space left" /c:"not enough space" "%LOG%" >nul 2>&1 && goto pip_disk
findstr /i /c:"Could not find a version" /c:"No matching distribution" /c:"Failed to establish" /c:"getaddrinfo failed" /c:"ProxyError" /c:"SSLError" /c:"timed out" /c:"Max retries" "%LOG%" >nul 2>&1 && goto pip_internet
echo The packages could not be installed.
goto pip_lines
:pip_internet
echo The packages could not be downloaded. The first start needs the internet: connect to the internet, then start this again.
goto pip_lines
:pip_disk
echo The disk is full. Free some space, then start this again.
goto pip_lines
:pip_folder
echo This folder cannot be written to, so the prototype cannot set itself up here. Copy the whole folder into your Documents folder, then start the copy.
:pip_lines
echo The installer's last lines, for whoever helps you:
findstr /b /c:"ERROR" "%LOG%"
echo.
echo This copy cannot start until its packages are installed.
goto failed

:build_failed
echo.
echo The account list could not be built. Its last lines, for whoever helps you:
powershell -NoProfile -NonInteractive -Command "Get-Content -Tail 6 -LiteralPath $env:LOG"
echo.
echo This copy cannot start until the list is built.
goto failed

:failed
if exist "%LOG%" del "%LOG%"
if exist "%PORTFILE%" del "%PORTFILE%"
call :find_std
if defined STD %STD% -m server.copies running
echo.
pause
exit /b 1

rem A Python for server\copies.py, which needs the standard library only: this folder's own, or the one found above.
:find_std
set "STD="
if exist ".venv\Scripts\python.exe" .venv\Scripts\python -c "import sys" >nul 2>&1 && set "STD=.venv\Scripts\python"
if not defined STD if defined PY set "STD=%PY%"
exit /b 0
