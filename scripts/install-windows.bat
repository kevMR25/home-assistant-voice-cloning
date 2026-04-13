@echo off
REM install-windows.bat — Set up xtts-wyoming on Windows
REM
REM Requirements:
REM   - Python 3.11 from https://www.python.org/downloads/
REM   - ffmpeg from https://ffmpeg.org/download.html (add to PATH)
REM   - Git from https://git-scm.com
REM
REM For NVIDIA GPU: install CUDA 11.8 from https://developer.nvidia.com/cuda-11-8-0-download-archive
REM
REM Run this script from the xtts-wyoming-universal folder.

echo ================================================
echo   XTTS Wyoming -- Windows Setup
echo ================================================
echo.

REM Check Python
python --version 2>nul
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.11 from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during install.
    pause
    exit /b 1
)

REM Check ffmpeg
ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo WARNING: ffmpeg not found in PATH.
    echo Download from https://ffmpeg.org/download.html and add to PATH.
    echo You need ffmpeg to convert your audio clips.
    echo.
)

REM Create venv
echo Creating Python virtual environment...
python -m venv .venv
call .venv\Scripts\activate.bat

REM Detect NVIDIA GPU
nvidia-smi >nul 2>&1
if not errorlevel 1 (
    echo NVIDIA GPU detected! Installing PyTorch with CUDA...
    pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cu118
) else (
    echo No NVIDIA GPU detected. Installing PyTorch CPU...
    pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu
)

echo Installing Coqui TTS...
pip install TTS

echo Pinning transformers...
pip install "transformers==4.47.1"

echo Installing Wyoming...
pip install wyoming zeroconf numpy

REM Create voices directory
if not exist voices mkdir voices

echo.
echo ================================================
echo   Installation complete!
echo ================================================
echo.
echo Next steps:
echo.
echo 1. Convert WAV files to 22050 Hz mono:
echo    ffmpeg -i input.wav -ar 22050 -ac 1 voices\myvoice\output.wav
echo.
echo 2. Start the server:
echo    .venv\Scripts\activate
echo    python server.py
echo.
echo 3. In Home Assistant: Settings -^> Devices ^& Services
echo    -^> Add Integration -^> Wyoming Protocol
echo    Host: [your Windows PC IP]   Port: 10200
echo.
echo To find your IP: ipconfig ^| findstr IPv4
echo.
pause
