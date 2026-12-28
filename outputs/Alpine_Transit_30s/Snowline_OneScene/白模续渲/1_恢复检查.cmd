@echo off
chcp 65001 >nul
pushd "%~dp0"
python -B -X utf8 "白模接续.py" 检查
set "RC=%ERRORLEVEL%"
popd
pause
exit /b %RC%
