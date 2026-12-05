@echo off
setlocal
pushd "%~dp0.." || exit /b 1
if not exist ".venv\Scripts\python.exe" (
  echo Missing .venv. Follow docs\local_deployment.md to install Libria.
  popd
  exit /b 1
)
".venv\Scripts\python.exe" -c "import win32event, win32job" 2>nul
if errorlevel 1 (
  echo Missing Windows hosting dependency. Run .venv\Scripts\python -m pip install -r requirements.txt
  popd
  exit /b 1
)
".venv\Scripts\python.exe" -u -m scripts.windows_host public
set "result=%errorlevel%"
popd
exit /b %result%
