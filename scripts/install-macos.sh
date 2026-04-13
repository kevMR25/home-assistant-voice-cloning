#!/bin/bash
# install.sh — Set up xtts-wyoming on macOS Apple Silicon (M1/M2/M3/M4)
#
# Prerequisites:
#   brew install python@3.11 ffmpeg git
#
# Usage:
#   chmod +x install.sh && ./install.sh

set -e

echo "================================================"
echo "  XTTS Wyoming — macOS Apple Silicon Setup"
echo "================================================"
echo ""

# Check Python 3.11 specifically — TTS package requires <3.12
PYTHON311=$(/usr/local/bin/python3.11 --version 2>/dev/null && echo /usr/local/bin/python3.11 || echo "")
if [ -z "$PYTHON311" ]; then
    PYTHON311=$(brew --prefix python@3.11 2>/dev/null)/bin/python3.11
fi
if [ ! -f "$PYTHON311" ]; then
    echo "Python 3.11 not found. Installing via Homebrew..."
    brew install python@3.11
    PYTHON311=$(brew --prefix python@3.11)/bin/python3.11
fi
echo "✓ Python 3.11: $($PYTHON311 --version)"

# Check ffmpeg
if ! command -v ffmpeg &>/dev/null; then
    echo "ffmpeg not found. Installing via Homebrew..."
    brew install ffmpeg
fi
echo "✓ ffmpeg: $(ffmpeg -version 2>&1 | head -1 | cut -d' ' -f3)"

# Create venv with Python 3.11
echo ""
echo "Creating Python 3.11 virtual environment..."
$PYTHON311 -m venv .venv
source .venv/bin/activate
echo "✓ venv active: $(python3 --version)"

# PyTorch — pin to 2.1.2 for XTTS compatibility
# Note: torch 2.6+ changed weights_only default which breaks XTTS checkpoint loading
echo "Installing PyTorch 2.1.2..."
pip install --quiet torch==2.1.2 torchaudio==2.1.2

# Coqui TTS — requires Python <3.12
echo "Installing Coqui TTS..."
pip install --quiet TTS

# Pin transformers to 4.x — TTS 0.22.0 imports BeamSearchScorer which was removed in transformers 5.x
echo "Pinning transformers to 4.47.1..."
pip install --quiet "transformers==4.47.1"

# Wyoming protocol — note: version 1.8.0+ requires 'version' arg on TtsVoice/TtsProgram
echo "Installing Wyoming + dependencies..."
pip install --quiet wyoming zeroconf numpy

# Create voices directory
mkdir -p voices

echo ""
echo "================================================"
echo "  Installation complete!"
echo "================================================"
echo ""
echo "Key notes for Apple Silicon:"
echo "  - Always run with: PYTORCH_ENABLE_MPS_FALLBACK=1 python3 server.py"
echo "  - XTTS runs on CPU (MPS doesn't support ComplexFloat needed for speaker encoder)"
echo "  - Expect 3-8 seconds synthesis time per sentence"
echo ""
echo "Next steps:"
echo ""
echo "1. Convert your WAV files to 22050 Hz mono:"
echo '   INPUT_DIR="/path/to/clips" OUTPUT_DIR="voices/myvoice"'
echo '   mkdir -p "$OUTPUT_DIR"'
echo '   for f in "$INPUT_DIR"/*.wav; do'
echo '     ffmpeg -i "$f" -ar 22050 -ac 1 "$OUTPUT_DIR/$(basename "$f")" -y'
echo '   done'
echo ""
echo "2. Start the server:"
echo "   source .venv/bin/activate"
echo "   PYTORCH_ENABLE_MPS_FALLBACK=1 python3 server.py"
echo ""
echo "3. In Home Assistant: Settings → Devices & Services"
echo "   → Add Integration → Wyoming Protocol"
echo "   Host: $(ipconfig getifaddr en0 2>/dev/null || echo '<your Mac IP>')   Port: 10200"
echo ""
echo "For fine-tuning, see README.md"
