@echo off
setlocal enabledelayedexpansion

:: 获取Anaconda安装路径
for /f "tokens=*" %%i in ('where conda') do set CONDA_PATH=%%i
set CONDA_PATH=%CONDA_PATH:\Scripts\conda.exe=%

:: 使用Conda命令提示符激活环境
call %CONDA_PATH%\Scripts\activate.bat
call conda activate videolingo_minimal
if %errorlevel% neq 0 (
    echo 激活 Conda 环境失败。
    pause
    exit /b 1
)

:: 启动 Streamlit 应用
echo 正在启动 VideoLingo 应用...
streamlit run st.py
if %errorlevel% neq 0 (
    echo 启动 VideoLingo 应用失败。
    pause
    exit /b 1
)

endlocal
