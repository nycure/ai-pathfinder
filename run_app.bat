@echo off
cd /d "%~dp0"

echo ==================================================
echo AI Pathfinder - Portable Launch Sequence
echo ==================================================
echo.

:: --- Prerequisite Check: Python ---
set "PYTHON_CMD="
where python >nul 2>&1
if not errorlevel 1 (
    python --version >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3 --version >nul 2>&1
        if not errorlevel 1 set "PYTHON_CMD=py -3"
    )
)
if not defined PYTHON_CMD goto :missing_python

:: --- Prerequisite Check: Node.js & npm ---
where node >nul 2>&1
if errorlevel 1 goto :missing_node
call npm --version >nul 2>&1
if errorlevel 1 goto :missing_node

:: --- Step 1: Backend Setup (First Run Only) ---
echo [1/2] Checking Backend environment...
if exist "backend\.venv\Scripts\uvicorn.exe" if exist "backend\.venv\.deps_installed" (
    echo       Backend dependencies already installed. Skipping download.
    goto :check_frontend
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo       Creating Python virtual environment...
    %PYTHON_CMD% -m venv "backend\.venv"
    if errorlevel 1 goto :backend_failed
)

echo       Installing backend dependencies (first-time setup, please wait)...
"backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
"backend\.venv\Scripts\pip.exe" install -r "backend\requirements.txt"
if errorlevel 1 goto :backend_failed
echo installed>"backend\.venv\.deps_installed"
echo       Backend setup complete!

:check_frontend
:: --- Step 2: Frontend Setup (First Run Only) ---
echo.
echo [2/2] Checking Frontend environment...
if exist "frontend\node_modules\.bin\next.cmd" if exist "frontend\node_modules\.deps_installed" (
    echo       Frontend dependencies already installed. Skipping download.
    goto :check_env
)

echo       Installing frontend dependencies (first-time setup, please wait)...
pushd "frontend"
call npm install
set "NPM_EXIT=%errorlevel%"
popd
if not "%NPM_EXIT%"=="0" goto :frontend_failed
echo installed>"frontend\node_modules\.deps_installed"
echo       Frontend setup complete!

:check_env
:: --- Step 3: Ensure Environment Files Exist ---
if not exist "backend\.env" if exist "backend\.env.example" (
    copy /Y "backend\.env.example" "backend\.env" >nul
    echo.
    echo [WARNING] backend\.env was not found; created a template from .env.example.
)
if not exist "frontend\.env.local" if exist "frontend\.env.local.example" (
    copy /Y "frontend\.env.local.example" "frontend\.env.local" >nul
    echo [WARNING] frontend\.env.local was not found; created a template from .env.local.example.
)

:: --- Step 4: Launch Servers ---
echo.
echo Launching AI Pathfinder servers...
pushd "%~dp0backend"
start "AI Pathfinder Backend" cmd /k "call .venv\Scripts\activate.bat && uvicorn main:app --reload --port 8000"
popd

pushd "%~dp0frontend"
start "AI Pathfinder Frontend" cmd /k "npm run dev"
popd

echo.
echo ==================================================
echo Application is launching!
echo - Frontend: http://localhost:3000
echo - Backend:  http://localhost:8000
echo.
echo Two new terminal windows have opened for backend and frontend.
echo Keep those windows open while using the application.
echo ==================================================
pause
exit /b 0

:missing_python
echo.
echo [ERROR] Python 3.11+ was not found on your PATH.
echo Please install Python from https://www.python.org/downloads/
echo Make sure to check "Add Python to PATH" during installation.
pause
exit /b 1

:missing_node
echo.
echo [ERROR] Node.js / npm was not found on your PATH.
echo Please install Node.js LTS (v18+) from https://nodejs.org/
pause
exit /b 1

:backend_failed
echo.
echo [ERROR] Backend dependency installation failed.
echo Please check your internet connection and try running run_app.bat again.
pause
exit /b 1

:frontend_failed
echo.
echo [ERROR] Frontend dependency installation failed.
echo Please check your internet connection and try running run_app.bat again.
pause
exit /b 1
