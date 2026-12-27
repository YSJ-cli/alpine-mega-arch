@echo off
setlocal
pushd "%~dp0" || exit /b 1
python -B run.py --render
set "rc=%errorlevel%"
popd
pause
exit /b %rc%
