@echo off
echo 正在启动HLS流媒体下载器...
echo.

REM 检查Python是否已安装
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo 错误: 未检测到Python。请先安装Python。
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b
)

REM 检查并安装依赖
echo 正在检查依赖...
pip show requests >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在安装依赖: requests
    pip install requests
    if %errorlevel% neq 0 (
        echo 错误: 依赖安装失败。
        pause
        exit /b
    )
)

echo.
echo 正在启动HLS下载器...
python hls_downloader.py

pause