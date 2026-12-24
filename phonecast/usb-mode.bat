@echo off
rem Проводной режим: пробрасываем порт на телефон через USB.
rem Нужна включённая отладка по USB на телефоне.
chcp 65001 >nul
cd /d "%~dp0"

set PORT=8777
if not "%~1"=="" set PORT=%~1

adb reverse tcp:%PORT% tcp:%PORT%
if errorlevel 1 (
  echo.
  echo   Не вышло. Проверь:
   echo     - телефон подключён кабелем
   echo     - включена отладка по USB
   echo     - на телефоне нажато "Разрешить отладку"
  echo.
) else (
  echo.
  echo   Готово. На телефоне открой:  http://127.0.0.1:%PORT%
  echo.
)
pause
