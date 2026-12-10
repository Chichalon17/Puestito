@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   Creando la app de asistencia (APK)
echo ============================================
echo.

where flutter >nul 2>&1
if errorlevel 1 (
    echo [ERROR] No se encontro Flutter en esta PC.
    echo Manda una captura de esta ventana a Claude.
    pause
    exit /b 1
)

echo Esto puede tardar varios minutos la primera vez...
echo.
call flutter pub get
call flutter build apk --release
if errorlevel 1 (
    echo.
    echo [ERROR] No se pudo crear el APK. Manda una captura de esta ventana a Claude.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   LISTO. Se va a abrir la carpeta con el APK:
echo   app-release.apk
echo ============================================
explorer "build\app\outputs\flutter-apk"
pause
