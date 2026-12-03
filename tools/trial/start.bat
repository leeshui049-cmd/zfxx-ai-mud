@echo off
chcp 65001 >nul
cd /d "%~dp0..\.."
rem Player ports: idempotent allow. firewall.bat asks for UAC only when a
rem rule is still missing, so a second double-click never prompts again.
call "%~dp0firewall.bat" --no-pause
if errorlevel 1 echo [WARN] firewall rules not written; players may fail to connect - see the firewall line in the connection card.
py -3 "%~dp0start.py" %*
echo.
pause
