@echo off
rem ZFXX 一键准备：校验 Python -> 复制 mudlib 运行副本 -> 打补丁 -> 生成配置
setlocal
cd /d "%~dp0.."

where py >nul 2>nul
if errorlevel 1 (
  echo 需要 Python 3.10+：找不到 py 启动器。安装 Python 后重试。
  exit /b 1
)

py -3 tools\trial\start.py --prepare %*
if errorlevel 1 exit /b 1

echo.
echo 准备完成。下一步: scripts\start.bat
exit /b 0
