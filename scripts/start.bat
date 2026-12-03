@echo off
rem ZFXX 一键启动：驱动 + AI 网关 + 手机登录站点 + 局域网广播，结束打印玩家连接卡
setlocal
cd /d "%~dp0.."

where py >nul 2>nul
if errorlevel 1 (
  echo 需要 Python 3.10+：找不到 py 启动器。安装 Python 后重试。
  exit /b 1
)

py -3 tools\trial\start.py %*
if errorlevel 1 pause
exit /b 0
