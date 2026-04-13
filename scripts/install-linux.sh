#!/bin/bash
# install-linux.sh — Set up xtts-wyoming on Linux (x86_64 or ARM)
# Works on: Ubuntu, Debian, Raspberry Pi OS, and most Linux distros
# For NAS (Synology/QNAP/unRAID): use Docker instead — see README.md
#
# Usage:
#   chmod +x install-linux.sh && ./install-linux.sh

set -e

echo "================================================"
echo "  XTTS Wyoming — Linux Setup"
echo "================================================"
echo ""

ARCH=$(uname -m)
echo "Architecture: $ARCH"
echo "OS: $(cat /etc/os-release | grep PRETTY_NAME | cut -d= -f2 | tr -d '"')"

# Python 3.11 — required. TTS package requires Python <3.12
if command -v python3.11 &>/dev/null; then
    PYTHON="python3.11"
else
    PY_MINOR=$(python3 -c 'import sys; print(sys.version_info.minor)' 2>/dev/null || echo "0")
    if [ "$PY_MINOR" -eq 11 ]; then
        PYTHON="python3"
    else
        echo "Python 3.11 required (TTS package does not support 3.12+). Installing..."
        sudo apt-get update -qq
        sudo apt-get install -y python3.11 python3.11-venv python3.11-dev
        PYTHON="python3.11"
    fi
fi
echo "✓ Python: $($PYTHON --version)"

# ffmpeg
if ! command -v ffmpeg &>/dev/null; then
    echo "Installing ffmpeg..."
    sudo apt-get update -qq && sudo apt-get install -y ffmpeg
fi
echo "✓ ffmpeg: $(ffmpeg -version 2>&1 | head -1 | cut -d' ' -f3)"

# NVIDIA GPU detection
HAS_CUDA=false
if command -v nvidia-smi &>/dev/null; then
    GPU=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1)
    if [ -n "$GPU" ]; then
        echo "✓ NVIDIA GPU: $GPU"
        HAS_CUDA=true
    fi
fi

# Create venv
echo ""
echo "Creating Python 3.11 virtual environment..."
$PYTHON -m venv .venv
source .venv/bin/activate

# PyTorch — pin 2.1.2, torch 2.6+ breaks XTTS checkpoint loading
if [ "$HAS_CUDA" = true ]; then
    echo "Installing PyTorch 2.1.2 with CUDA 11.8..."
    pip install --quiet torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cu118
else
    echo "Installing PyTorch 2.1.2 (CPU)..."
    pip install --quiet torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu
fi

# Coqui TTS
echo "Installing Coqui TTS..."
pip install --quiet TTS

# Pin transformers — TTS 0.22.0 needs transformers 4.x (BeamSearchScorer removed in 5.x)
echo "Pinning transformers to 4.47.1..."
pip install --quiet "transformers==4.47.1"

echo "Installing Wyoming + dependencies..."
pip install --quiet wyoming zeroconf numpy

mkdir -p voices

# Create systemd service file
INSTALL_DIR=$(pwd)
USERNAME=$(whoami)

cat > xtts-wyoming.service << SVCEOF
[Unit]
Description=Wyoming XTTS Voice Cloning Server
After=network.target
Wants=network.target

[Service]
Type=simple
User=$USERNAME
WorkingDirectory=$INSTALL_DIR
ExecStart=$INSTALL_DIR/.venv/bin/python3 $INSTALL_DIR/server.py
Restart=always
RestartSec=10
Environment=XTTS_PORT=10200
Environment=XTTS_LANGUAGE=en
# Uncomment for Apple Silicon (not needed on Linux):
# Environment=PYTORCH_ENABLE_MPS_FALLBACK=1

[Install]
WantedBy=multi-user.target
SVCEOF

echo ""
echo "================================================"
echo "  Installation complete!"
echo "================================================"
echo ""
if [ "$HAS_CUDA" = true ]; then
    echo "✓ CUDA GPU detected — synthesis will be fast (~0.5-2s/sentence)"
else
    echo "  CPU mode — expect 5-15s/sentence"
fi
echo ""
echo "Next steps:"
echo ""
echo "1. Add your voice WAVs (22050 Hz mono):"
echo "   mkdir -p voices/myvoice"
echo '   for f in /path/to/clips/*.wav; do'
echo '     ffmpeg -i "$f" -ar 22050 -ac 1 "voices/myvoice/$(basename $f)" -y'
echo '   done'
echo ""
echo "2. Start the server:"
echo "   source .venv/bin/activate && python3 server.py"
echo ""
echo "3. Install as systemd service (auto-start on boot):"
echo "   sudo cp xtts-wyoming.service /etc/systemd/system/"
echo "   sudo systemctl daemon-reload && sudo systemctl enable --now xtts-wyoming"
echo "   sudo journalctl -u xtts-wyoming -f"
echo ""
echo "4. In Home Assistant: Settings → Devices & Services"
echo "   → Add Integration → Wyoming Protocol"
echo "   Host: $(hostname -I | awk '{print $1}')   Port: 10200"
