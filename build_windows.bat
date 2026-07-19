@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ============================================
echo  EasyTunnel - Windows 一键打包工具
echo  内置Python运行环境，无需安装Python即可运行
echo ============================================
echo.

cd /d "%~dp0"

echo [1/6] 检查 Python 环境...
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 Python，请先安装 Python 3.8 或更高版本
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PY_VER=%%i
echo   Python 版本: %PY_VER%
echo.

echo [2/6] 检查 PyInstaller...
python -m PyInstaller --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   未安装 PyInstaller，正在安装...
    python -m pip install pyinstaller
    if %errorlevel% neq 0 (
        echo [错误] PyInstaller 安装失败
        pause
        exit /b 1
    )
)
for /f "tokens=*" %%i in ('python -m PyInstaller --version 2^>^&1') do set PVER=%%i
echo   PyInstaller 版本: %PVER%
echo.

echo [3/6] 清理旧的构建文件...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
echo   清理完成
echo.

echo ============================================
echo  请选择打包模式:
echo   1. 单文件模式 (Single EXE) - 推荐
echo      生成单个 EasyTunnel.exe 文件
echo      优点: 只有一个文件，便于分发
echo      缺点: 启动稍慢（需要解压）
echo.
echo   2. 单目录模式 (Directory)
echo      生成 EasyTunnel 文件夹
echo      优点: 启动速度快，性能好
echo      缺点: 文件多，需要整个文件夹
echo ============================================
echo.
set /p choice=请输入选择 [1 或 2] (默认1): 
if "%choice%"=="" set choice=1

if "%choice%"=="1" (
    echo.
    echo [4/6] 开始打包 (单文件模式)...
    echo.
    python -m PyInstaller --noconfirm --clean EasyTunnel.spec
) else (
    echo.
    echo [4/6] 开始打包 (单目录模式)...
    echo.
    python -m PyInstaller --noconfirm --clean EasyTunnel_dir.spec
)

if %errorlevel% neq 0 (
    echo.
    echo [错误] 打包失败！
    pause
    exit /b 1
)

echo.
echo [5/6] 生成版本信息文件...
(
echo EasyTunnel 内网穿透工具
echo 版本: 1.0.0
echo 内置Python运行环境，无需安装Python
echo.
echo =使用方法=
echo 双击 EasyTunnel.exe 即可运行
echo.
echo =功能=
echo - UPnP自动端口映射
echo - TCP隧道转发
echo - 内置测试服务器
echo.
echo =注意=
echo 首次运行可能被杀毒软件提示，请添加信任
echo 建议以管理员身份运行以获得更好的UPnP支持
) > dist\使用说明.txt
echo   版本信息已生成
echo.

echo [6/6] 打包完成！
echo.
echo ============================================
if "%choice%"=="1" (
    echo  输出文件: dist\EasyTunnel.exe
    echo  文件大小: 
    for %%A in (dist\EasyTunnel.exe) do echo    %%~zA 字节
) else (
    echo  输出目录: dist\EasyTunnel\
    echo  主程序:   dist\EasyTunnel\EasyTunnel.exe
)
echo ============================================
echo.
echo 特点:
echo   - Python运行环境完全内置
echo   - 用户电脑无需安装Python
echo   - 绿色免安装，直接运行
echo   - 支持Win7/Win10/Win11
echo.
echo 按任意键打开输出目录...
pause >nul
explorer dist
endlocal
