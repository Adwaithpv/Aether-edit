@echo off
echo ============================================
echo Starting Aether Edit - AI Video Editor
echo ============================================
echo.

REM Add FFmpeg to PATH if it's in WinGet location
for /d %%i in ("%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*") do (
    for /d %%j in ("%%i\ffmpeg*\bin") do (
        set "PATH=%%j;%PATH%"
        echo Found FFmpeg at: %%j
    )
)

echo.
echo Starting Flask server...
echo.
python app.py

pause

