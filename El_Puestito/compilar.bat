@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo   Compilando El Puestito
echo ============================================
echo.

rem --- 1. Elegir Python (preferimos 3.12 o 3.11, las mas estables con PyQt6/PyInstaller)
set "PY="
py -3.12 --version >nul 2>&1 && set "PY=py -3.12"
if not defined PY py -3.11 --version >nul 2>&1 && set "PY=py -3.11"
if not defined PY py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if not defined PY (
    echo [ERROR] No se encontro Python. Instala Python 3.12 desde python.org
    echo         marcando "Add python.exe to PATH".
    pause & exit /b 1
)
echo Usando: %PY%
%PY% --version

rem --- 2. Entorno virtual limpio (evita el error "No module named flask_socketio")
if not exist ".venv_build\Scripts\python.exe" (
    echo.
    echo Creando entorno virtual .venv_build ...
    %PY% -m venv .venv_build || (echo [ERROR] No se pudo crear el entorno & pause & exit /b 1)
)
set "VPY=.venv_build\Scripts\python.exe"

echo.
echo Instalando dependencias (la primera vez tarda unos minutos)...
"%VPY%" -m pip install --upgrade pip >nul
"%VPY%" -m pip install -r requirements.txt pyinstaller || (echo [ERROR] Fallo pip install & pause & exit /b 1)

rem --- 3. Limpiar compilaciones anteriores
if exist build rmdir /s /q build
if exist "dist\El Puestito" rmdir /s /q "dist\El Puestito"

rem --- 4. Compilar
echo.
echo Ejecutando PyInstaller...
"%VPY%" -m PyInstaller "El Puestito.spec" --noconfirm --clean || (echo [ERROR] Fallo PyInstaller & pause & exit /b 1)

echo.
echo ============================================
echo   LISTO: dist\El Puestito\El Puestito.exe
echo ============================================

rem --- 5. Instalador (opcional, si Inno Setup 6 o 7 esta instalado)
set "ISCC="
set "PF86=%ProgramFiles(x86)%"
if not defined ISCC if exist "%PF86%\Inno Setup 7\ISCC.exe" set "ISCC=%PF86%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 7\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 7\ISCC.exe"
if not defined ISCC if exist "%PF86%\Inno Setup 6\ISCC.exe" set "ISCC=%PF86%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC set "ISCC=__no_encontrado__"
if not exist "%ISCC%" goto sin_inno
echo.
echo Generando instalador con Inno Setup...
"%ISCC%" instalador.iss
if errorlevel 1 goto fin
echo Instalador creado en: Output\ElPuestito_Setup.exe
goto fin
:sin_inno
echo.
echo Para generar un instalador de un solo archivo, instala Inno Setup
echo ^(https://jrsoftware.org/isdl.php^) y vuelve a ejecutar este script.
:fin
echo.
pause
