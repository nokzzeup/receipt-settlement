@echo off
rem Double-click to run (Windows). The window asks how to start:
rem   1 = personal/local (this PC only, development)   2 = shared team server (phones, other PCs)
rem   3 = install real OCR (PaddleOCR), then back to the menu
rem Skip the question: "start-windows.bat server", "start-windows.bat dev" or "start-windows.bat ocr"
rem   (e.g. add " server" to the end of a desktop shortcut's Target).
rem First run: shows what is missing and asks before installing (Enter = yes). Close this window to stop.
rem Node.js / Python missing? Asked first, then downloaded into the .tools folder (no admin rights).
rem KEEP THIS FILE ASCII-ONLY: cmd.exe reads .bat files in the OS code page (cp949).
rem The Korean menu is printed by scripts\start.mjs instead.
title Receipt Settlement
cd /d "%~dp0"
call scripts\bootstrap\ensure-node.cmd
if errorlevel 1 (
  pause
  exit /b 1
)
node scripts\start.mjs %*
if errorlevel 1 pause
