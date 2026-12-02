@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================================
echo   PETITION-AUTOMATION - Windows Setup Wizard
echo ========================================================
echo.

REM 1. Check Python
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
    echo [ERROR] Python is not installed or not on PATH.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    pause
    exit /b 1
)
echo [OK] Found Python:
%PY_CMD% --version
echo.

REM 2. Install/Update Python Dependencies
echo Installing/updating dependencies from requirements.txt...
%PY_CMD% -m pip install --upgrade -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] pip reported an error while installing requirements.
)
echo.

REM 3. Check Tesseract OCR & Hindi language pack (hin)
echo Checking Tesseract OCR...
tesseract --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Tesseract OCR was not found on PATH!
    echo Please install Tesseract OCR for Windows (UB Mannheim build^) and ensure "hin" ^(Hindi^) language data is selected.
) else (
    tesseract --version | findstr /b /c:"tesseract"
    tesseract --list-langs 2>nul | findstr /r /c:"^hin$" >nul
    if %ERRORLEVEL% NEQ 0 (
        echo [WARNING] Tesseract Hindi language pack ^("hin"^) is NOT installed!
        echo Re-run the Tesseract installer and check "Hindi" under Additional Language Data.
    ) else (
        echo [OK] Tesseract OCR with Hindi ^("hin"^) language support verified.
    )
)
echo.

REM 4. Check Microsoft Word COM automation
echo Checking Microsoft Word COM automation...
powershell -NoProfile -Command "try { $w = New-Object -ComObject Word.Application; $w.Visible = $false; $w.Quit(); Write-Host '[OK] Microsoft Word COM automation verified.' } catch { Write-Host '[WARNING] Microsoft Word COM failed:' $_.Exception.Message; exit 1 }"
echo.

REM 5. Create standard user workflow folders if missing
if not exist "input_petitions" (
    mkdir "input_petitions"
    echo [OK] Created input_petitions\ folder for new petition PDFs.
) else (
    echo [OK] input_petitions\ folder already exists.
)
if not exist "output\excel_review" mkdir "output\excel_review"
if not exist "output\runs\latest_letters\generated_letters" mkdir "output\runs\latest_letters\generated_letters"
set "PYTHONPATH=%~dp0src"
%PY_CMD% -c "from production.excel_workflow import ensure_user_folders; ensure_user_folders()" >nul 2>&1
echo [OK] Verified standard folders: input_petitions\, output\excel_review\, output\runs\latest_letters\generated_letters\
echo.

REM 6. Quick smoke test
echo Running quick smoke test...
%PY_CMD% -c "import docx, openpyxl, fitz, pytesseract, PIL; from pathlib import Path; from validator.validator import PetitionValidator; r = PetitionValidator.validate_master_template_hash(Path('templates/master_template.doc')); assert r.passed, r.issues; print('[OK] Core packages imported and master_template.doc SHA-256 verified.')"
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Smoke test failed! Check dependencies or template integrity above.
    pause
    exit /b 1
)

echo.
echo ========================================================
echo   SETUP COMPLETE — READY TO USE
echo ========================================================
pause
