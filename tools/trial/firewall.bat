@echo off
rem ZFXX LAN trial: allow the player-facing ports through Windows Firewall.
rem Idempotent + self-elevating: if every rule is already present it passes
rem immediately with no UAC; only a missing rule triggers one UAC prompt.
rem The existing MUD_Game rule is never modified or deleted - 5001/5004 count as
rem covered by it, so no ZFXX game rule is added in that case.
rem NOTE: keep this file ASCII-only. cmd.exe mis-parses a batch file whose code
rem page changes (chcp 65001) while non-ASCII bytes follow, which corrupts lines.
chcp 65001 >nul
setlocal EnableExtensions EnableDelayedExpansion

set "ME=%~f0"
set "TMPOUT=%TEMP%\zfxx_fw_tmp.txt"
set "NEED=0"
set "RC=0"
rem When start.bat calls this, --no-pause keeps the one-click launch free of
rem an extra keypress. A standalone double-click still pauses to show results.
set "PAUSE_ON=1"
if /i "%~1"=="--no-pause" set "PAUSE_ON="

rem ---- 1. Look first: rules already complete -> pass without elevation ----
call :game_covered || call :need ZFXX-Game-TCP "TCP 5001,5004"
call :need ZFXX-Mobile-Site "TCP 8080"
call :need ZFXX-AI-Gateway "TCP 15080"
call :need ZFXX-Beacon-UDP "UDP 45871 inbound"
call :need ZFXX-Beacon-UDP-Out "UDP 45871 outbound"

if "!NEED!"=="0" (
  echo [OK] ZFXX firewall already allows every player port; nothing to add.
  echo      TCP 5001/5004 via MUD_Game or ZFXX-Game-TCP; TCP 8080/15080; UDP 45871 in + out.
  if defined PAUSE_ON pause
  endlocal & exit /b 0
)

rem ---- 2. Something is missing: need administrator, elevate this same script once ----
powershell -NoProfile -Command "if (([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {'ADMIN'} else {'USER'}" 2>nul | findstr /X /C:"ADMIN" >nul
if errorlevel 1 (
  echo [ELEVATE] Administrator rights are needed to add firewall rules; asking for UAC ...
  powershell -NoProfile -Command "$p = $null; try { $p = Start-Process -FilePath '%ME%' -Verb RunAs -Wait -PassThru } catch { }; if ($p) { exit $p.ExitCode } else { exit 1223 }"
  set "RC=!ERRORLEVEL!"
  if "!RC!"=="1223" (
    echo [FAIL] UAC declined or unavailable: no rule was written. Re-run and choose Yes.
  ) else if not "!RC!"=="0" (
    echo [FAIL] The elevated run returned !RC!; rules may be incomplete.
  )
  if defined PAUSE_ON pause
  endlocal & exit /b !RC!
)

rem ---- 3. Add only what is missing; each rule is re-checked by name ----
echo [ADD] Writing the missing firewall rules - LocalSubnet only, not bound to an IP
call :game_covered
if not errorlevel 1 (
  echo [SKIP] TCP 5001,5004 already covered by MUD_Game - that rule is untouched
) else (
  call :ensure ZFXX-Game-TCP TCP 5001,5004 in || set "RC=1"
)
call :ensure ZFXX-Mobile-Site TCP 8080 in || set "RC=1"
call :ensure ZFXX-AI-Gateway TCP 15080 in || set "RC=1"
call :ensure ZFXX-Beacon-UDP UDP 45871 in || set "RC=1"
call :ensure ZFXX-Beacon-UDP-Out UDP 45871 out || set "RC=1"

rem ---- 4. Summary ----
echo.
if not "!RC!"=="0" (
  echo [FAIL] Some rules could not be added; players may fail to connect. See the [FAIL] lines above.
  if defined PAUSE_ON pause
  endlocal & exit /b 1
)
echo [OK] ZFXX firewall ready: inbound TCP 5001/5004/8080/15080 + UDP 45871, outbound UDP 45871.
if defined PAUSE_ON pause
endlocal & exit /b 0

:ensure
rem %1=rule name  %2=protocol  %3=ports  %4=direction, default in
setlocal EnableExtensions EnableDelayedExpansion
set "NAME=%~1"
set "PROTO=%~2"
set "PORTS=%~3"
set "DIR=%~4"
if "!DIR!"=="" set "DIR=in"

call :have "!NAME!"
if not errorlevel 1 (
  echo [SKIP] !NAME! already exists - !DIR! !PROTO! !PORTS!
  endlocal & exit /b 0
)

netsh advfirewall firewall add rule name="!NAME!" dir=!DIR! action=allow protocol=!PROTO! localport=!PORTS! profile=any remoteip=LocalSubnet > "%TMPOUT%" 2>&1
if errorlevel 1 (
  echo [FAIL] adding !NAME! failed - !DIR! !PROTO! !PORTS!; netsh said:
  type "%TMPOUT%"
  endlocal & exit /b 1
)
echo [ADDED] !NAME! - !DIR! !PROTO! !PORTS! remoteip=LocalSubnet profile=any
endlocal & exit /b 0

:have
rem %1=rule name; exit 0 when netsh knows a rule with that exact name.
rem Matching on the name keeps this working on non-English Windows: the rule
rem name itself is ASCII even when netsh prints localized field labels.
netsh advfirewall firewall show rule name=%~1 2>nul | findstr /C:"%~1" >nul
exit /b %ERRORLEVEL%

:need
rem %1=rule name  %2=label; records NEED=1 and exits 1 when the rule is absent.
rem Deliberately no setlocal: NEED must land in the caller's scope.
call :have "%~1"
if not errorlevel 1 exit /b 0
echo [MISSING] %~2 - no rule named %~1
set "NEED=1"
exit /b 1

:game_covered
rem exit 0 when the existing MUD_Game rule already carries both game TCP ports.
netsh advfirewall firewall show rule name=MUD_Game > "%TMPOUT%" 2>nul
findstr /C:"5001" "%TMPOUT%" >nul || exit /b 1
findstr /C:"5004" "%TMPOUT%" >nul || exit /b 1
exit /b 0
