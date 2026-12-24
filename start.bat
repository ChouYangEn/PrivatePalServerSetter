@echo off
rem 原始碼版：不安裝，直接開主視窗（需要 Python 3.9 以上）
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 launcher.pyw & exit /b)
where pythonw >nul 2>nul && (start "" pythonw launcher.pyw & exit /b)
echo Python 3 not found. Install it from https://www.python.org/downloads/ or use the Setup from Releases.
pause
