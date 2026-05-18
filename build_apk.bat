@echo off
cd /d "%~dp0"
echo Installing Flet...
python -m pip install -q -r requirements.txt flet

echo.
echo Building APK (needs Android SDK / Java)...
flet build apk --project pulse_player

if exist "build\apk" (
    echo.
    echo APK folder: %cd%\build\apk
) else (
    echo Build finished — check output above for APK path.
)
