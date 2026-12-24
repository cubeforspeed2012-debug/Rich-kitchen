@echo off
rem PhoneCast - запуск сервера на ПК.
rem Первый запуск сам создаёт окружение и ставит зависимости.
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo.
  echo   Первый запуск: создаю окружение и ставлю зависимости...
  echo.
  py -3 -m venv .venv || python -m venv .venv
  if errorlevel 1 (
    echo   Не найден Python. Поставь его с python.org и поставь галочку "Add to PATH".
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo   Не удалось поставить зависимости.
    pause
    exit /b 1
  )
)

".venv\Scripts\python.exe" -m server.app %*
pause
