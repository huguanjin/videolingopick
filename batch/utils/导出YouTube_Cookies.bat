@echo off
chcp 65001 >nul
title YouTube Cookies 导出工具

echo.
echo ========================================
echo   YouTube Cookies 导出工具
echo ========================================
echo.
echo 此工具将关闭Chrome并导出YouTube cookies
echo.

:: 检查Chrome是否在运行
tasklist /FI "IMAGENAME eq chrome.exe" 2>NUL | find /I /N "chrome.exe">NUL
if "%ERRORLEVEL%"=="0" (
    echo [警告] 检测到Chrome正在运行
    echo.
    set /p choice="是否关闭Chrome以导出cookies? (Y/N): "
    if /i "%choice%"=="Y" (
        echo.
        echo 正在关闭Chrome...
        taskkill /F /IM chrome.exe >nul 2>&1
        timeout /t 3 /nobreak >nul
        echo Chrome已关闭
    ) else (
        echo.
        echo 已取消。请手动关闭Chrome后重试。
        pause
        exit /b
    )
) else (
    echo [OK] Chrome未运行
)

echo.
echo 正在导出cookies...
echo.

:: 激活conda环境并运行Python脚本
call conda activate videolingo 2>nul
if errorlevel 1 (
    echo [警告] 无法激活videolingo环境，尝试直接运行...
)

python "%~dp0export_youtube_cookies.py"

echo.
pause
