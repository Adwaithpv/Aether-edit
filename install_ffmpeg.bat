@echo off
echo ================================================
echo    FFmpeg Quick Installer for Aether Edit
echo ================================================
echo.

REM Check if running as administrator
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo WARNING: Not running as Administrator
    echo Some installation methods require admin privileges
    echo.
)

REM Try winget first
where winget >nul 2>&1
if %errorLevel% equ 0 (
    echo Found Winget! Installing FFmpeg...
    winget install ffmpeg --accept-package-agreements --accept-source-agreements
    echo.
    echo FFmpeg installed! Please restart this application.
    pause
    exit
)

REM Try chocolatey
where choco >nul 2>&1
if %errorLevel% equ 0 (
    echo Found Chocolatey! Installing FFmpeg...
    choco install ffmpeg -y
    echo.
    echo FFmpeg installed! Please restart this application.
    pause
    exit
)

REM If neither works, show manual instructions
echo Neither Winget nor Chocolatey package manager found.
echo.
echo MANUAL INSTALLATION:
echo 1. Opening FFmpeg download page in your browser...
echo 2. Download "ffmpeg-release-full.7z"
echo 3. Extract to C:\ffmpeg
echo 4. Add C:\ffmpeg\bin to your PATH
echo.
echo See INSTALL_FFMPEG.md for detailed instructions.
echo.

start https://www.gyan.dev/ffmpeg/builds/

pause

