@echo off
chcp 65001 >nul
cd /d "%~dp0"
title СМУТА — сервер игры
echo Запускаю сервер...
python server.py
echo.
echo Сервер остановлен. Нажмите любую клавишу, чтобы закрыть окно.
pause >nul
