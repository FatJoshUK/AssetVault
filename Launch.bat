@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
 py -3 -m venv .venv
 if errorlevel 1 (
  echo Could not create the local Python environment.
  pause
  exit /b 1
 )
)
.venv\Scripts\python.exe -c "import PIL,numpy,trimesh,pygame,ffpyplayer" >nul 2>&1
if errorlevel 1 (
 echo Installing Asset Vault's free thumbnail and playback libraries into its local environment.
 .venv\Scripts\python.exe -m pip install pillow numpy trimesh pygame ffpyplayer
 if errorlevel 1 (
  echo Dependency installation failed. Check the network connection and try again.
  pause
  exit /b 1
 )
)
.venv\Scripts\python.exe AssetVault.py
if errorlevel 1 pause
