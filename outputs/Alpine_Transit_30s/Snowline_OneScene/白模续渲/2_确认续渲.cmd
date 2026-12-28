@echo off
chcp 65001 >nul
pushd "%~dp0"
choice /c YN /n /m "确认本机仅有这一个队列并启动续渲？按 Y 继续，按 N 退出。"
if errorlevel 2 exit /b 0
python -B -X utf8 "白模接续.py" 续渲
set "RC=%ERRORLEVEL%"
popd
pause
exit /b %RC%
