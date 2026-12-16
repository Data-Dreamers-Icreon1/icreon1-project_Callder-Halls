@echo off
rem Double-click on Windows to run the Calder Hollis prototype in Docker: no Python is needed, only Docker Desktop.
rem It builds the container the first time (a few minutes, with the internet), starts it, and opens the pages in the
rem browser once they answer. Not yet tried on a Windows computer. No parenthesised blocks: a folder name like
rem "Calder Hollis prototype (December 6)" would end them. It reads no key and never runs git.
cd /d "%~dp0"
set "ADDRESS=http://127.0.0.1:8760"
echo.
echo Calder Hollis prototype, in Docker.
echo Its folder: %CD%
echo.
if not exist "compose.yaml" goto not_unzipped
where docker >nul 2>&1
if errorlevel 1 goto no_docker
docker info >nul 2>&1
if errorlevel 1 goto not_running
docker compose version >nul 2>&1
if errorlevel 1 goto no_compose
echo Building and starting. The first time takes a few minutes and needs the internet.
echo The pages open in your browser by themselves. Leave this window open while you use them; close it to stop.
echo.
rem The browser, once the pages answer: a second, small window waits for them and then closes itself.
start "Calder Hollis: waiting for the pages" /min powershell -NoProfile -Command "for ($i = 0; $i -lt 240; $i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 '%ADDRESS%/api/health' | Out-Null; Start-Process '%ADDRESS%'; break } catch { Start-Sleep -Seconds 3 } }"
docker compose up --build
if errorlevel 1 goto failed
echo.
echo The prototype has stopped. What you added and wrote is kept. To open it again, double-click this file again.
goto end
:not_unzipped
echo This folder has no compose.yaml. Right-click the zip, choose Extract All, then double-click this file in the new folder.
goto stay
:no_docker
echo Docker Desktop is not installed. Get it free from https://www.docker.com/products/docker-desktop/ , install it, open it, then double-click this file again.
goto stay
:not_running
echo Docker Desktop is not running. Open Docker Desktop, wait until it says it is running, then double-click this file again.
goto stay
:no_compose
echo This Docker has no "docker compose". Update Docker Desktop, then double-click this file again.
goto stay
:failed
echo.
echo Docker could not build or start the prototype. The lines above say why. If they say the port is already in use, another program holds %ADDRESS%: close it and try again.
:stay
echo.
pause
:end
