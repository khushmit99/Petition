@echo off
setlocal EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"

REM Detect Python launcher
set "PY_CMD="
py --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set "PY_CMD=py"
) else (
    python --version >nul 2>&1
    if %ERRORLEVEL% EQU 0 (
        set "PY_CMD=python"
    )
)
if "%PY_CMD%"=="" (
    echo [ERROR] Python not found on PATH. Run setup.bat first.
    pause
    exit /b 1
)

REM Auto-create standard 3 user folders on startup
if not exist "input_petitions" mkdir "input_petitions"
if not exist "output\excel_review" mkdir "output\excel_review"
if not exist "output\runs\latest_letters\generated_letters" mkdir "output\runs\latest_letters\generated_letters"
%PY_CMD% -c "from production.excel_workflow import ensure_user_folders; ensure_user_folders()" >nul 2>&1

:MENU
cls
echo ========================================================================
echo   PETITION-AUTOMATION - Bangar's Associate Launcher
echo ========================================================================
echo   [Input PDFs]    -^> input_petitions\
echo   [Verify Excel]  -^> output\excel_review\Master_Review_Upgraded.xlsx
echo   [Final Letters] -^> output\runs\latest_letters\generated_letters\
echo ------------------------------------------------------------------------
echo.
echo   [1] Extract PDFs to Excel (Stage A)
echo   [2] Generate Letters from APPROVED Excel Rows (Stage B)
echo   [3] Generate Letters for APPROVED + READY Rows (Stage B)
echo   [4] Run Full Verification Tests
echo   [5] Exit
echo.
set "CHOICE="
set /p "CHOICE=Select an option [1-5]: "

if "%CHOICE%"=="1" goto OPT1
if "%CHOICE%"=="2" goto OPT2
if "%CHOICE%"=="3" goto OPT3
if "%CHOICE%"=="4" goto OPT4
if "%CHOICE%"=="5" goto END
echo Invalid selection. Please choose 1 to 5.
pause
goto MENU

:OPT1
echo.
set "PDF_DIR="
set /p "PDF_DIR=Enter PDF folder [Press Enter for input_petitions, or type samples]: "
if "%PDF_DIR%"=="" set "PDF_DIR=input_petitions"
if not exist "%PDF_DIR%" (
    echo [ERROR] Folder not found: %PDF_DIR%
    pause
    goto MENU
)
set "XLSX_OUT="
set /p "XLSX_OUT=Enter Excel output path [Press Enter for output\excel_review\Master_Review_Upgraded.xlsx]: "
if "%XLSX_OUT%"=="" set "XLSX_OUT=output\excel_review\Master_Review_Upgraded.xlsx"
echo.
echo Running Stage A extraction from "%PDF_DIR%" into "%XLSX_OUT%"...
%PY_CMD% src\production\cli.py extract-to-excel --folder "%PDF_DIR%" --output "%XLSX_OUT%"
if %ERRORLEVEL% EQU 0 (
    if exist "%XLSX_OUT%" explorer "output\excel_review"
) else (
    echo [ERROR] Stage A extraction failed.
)
echo.
pause
goto MENU

:OPT2
echo.
set "XLSX_PATH="
set /p "XLSX_PATH=Enter Excel path [Press Enter for output\excel_review\Master_Review_Upgraded.xlsx]: "
if "%XLSX_PATH%"=="" set "XLSX_PATH=output\excel_review\Master_Review_Upgraded.xlsx"
if not exist "%XLSX_PATH%" (
    echo [ERROR] Excel file not found: %XLSX_PATH%
    pause
    goto MENU
)
set "RUN_DIR="
set /p "RUN_DIR=Enter output run folder [Press Enter for output\runs\latest_letters]: "
if "%RUN_DIR%"=="" set "RUN_DIR=output\runs\latest_letters"
echo.
echo Running Stage B ^(APPROVED rows only^) into "%RUN_DIR%"...
%PY_CMD% src\production\cli.py generate-from-excel --excel "%XLSX_PATH%" --run-dir "%RUN_DIR%"
if %ERRORLEVEL% EQU 0 (
    if exist "%RUN_DIR%\generated_letters" explorer "%RUN_DIR%\generated_letters"
) else (
    echo [ERROR] Stage B generation failed.
)
echo.
pause
goto MENU

:OPT3
echo.
set "XLSX_PATH="
set /p "XLSX_PATH=Enter Excel path [Press Enter for output\excel_review\Master_Review_Upgraded.xlsx]: "
if "%XLSX_PATH%"=="" set "XLSX_PATH=output\excel_review\Master_Review_Upgraded.xlsx"
if not exist "%XLSX_PATH%" (
    echo [ERROR] Excel file not found: %XLSX_PATH%
    pause
    goto MENU
)
set "RUN_DIR="
set /p "RUN_DIR=Enter output run folder [Press Enter for output\runs\latest_letters]: "
if "%RUN_DIR%"=="" set "RUN_DIR=output\runs\latest_letters"
echo.
echo Running Stage B ^(APPROVED + READY rows^) into "%RUN_DIR%"...
%PY_CMD% src\production\cli.py generate-from-excel --excel "%XLSX_PATH%" --run-dir "%RUN_DIR%" --include-ready
if %ERRORLEVEL% EQU 0 (
    if exist "%RUN_DIR%\generated_letters" explorer "%RUN_DIR%\generated_letters"
) else (
    echo [ERROR] Stage B generation failed.
)
echo.
pause
goto MENU

:OPT4
echo.
echo Running full unit and integration test suite...
%PY_CMD% -m unittest discover -v
echo.
pause
goto MENU

:END
echo Exiting.
endlocal
exit /b 0
