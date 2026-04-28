@echo off
setlocal enabledelayedexpansion

:: 检查是否安装了 Conda
where conda >nul 2>nul
if %errorlevel% neq 0 (
    echo Conda 未安装或未添加到系统路径。
    echo 请安装 Miniconda 或 Anaconda 并重试。
    pause
    exit /b 1
)

:: 获取Anaconda安装路径
for /f "tokens=*" %%i in ('where conda') do set CONDA_PATH=%%i
set CONDA_PATH=%CONDA_PATH:\Scripts\conda.exe=%

:: 初始化 Conda 环境
call %CONDA_PATH%\Scripts\activate.bat
call conda init
call %CONDA_PATH%\Scripts\activate.bat

:: 创建并激活 Conda 环境
call conda create -n videolingo_minimal python=3.10 -y
if %errorlevel% neq 0 (
    echo 创建 Conda 环境失败。
    pause
    exit /b 1
)

call conda activate videolingo_minimal
if %errorlevel% neq 0 (
    echo 激活 Conda 环境失败。
    pause
    exit /b 1
)

:: 运行安装脚本
python install.py
if %errorlevel% neq 0 (
    echo 安装脚本运行失败。
    pause
    exit /b 1
)

echo 环境设置完成。请运行 launch_videolingo.bat 启动程序。
pause