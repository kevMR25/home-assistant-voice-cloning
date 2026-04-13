#!/usr/bin/env python3
"""
Wyoming-compatible XTTS v2 TTS server
Supports Apple Silicon (M1-M4), NVIDIA GPU (CUDA), and CPU-only (NAS, ARM, x86)
Auto-discovered by Home Assistant via Wyoming protocol.

Usage:
    # Auto device detection (recommended):
    python3 server.py

    # Apple Silicon — REQUIRED env var:
    PYTORCH_ENABLE_MPS_FALLBACK=1 python3 server.py

    # Force specific device:
    XTTS_DEVICE=cuda python3 server.py
    XTTS_DEVICE=cpu  python3 server.py

Environment variables:
    XTTS_PORT       Port to listen on (default: 10200)
    XTTS_VOICE_DIR  Path to voices directory (default: ./voices)
    XTTS_LANGUAGE   Language code (default: en)
    XTTS_DEVICE     Force device: auto | cpu | cuda (default: auto)

Voice folder structure:
    voices/
    └── myvoice/
        ├── *.wav              ← reference WAVs (used when no fine-tuned model present)
        ├── reference/         ← optional subfolder for reference WAVs (takes priority)
        │   └── *.wav
        └── model/             ← fine-tuned model (optional, higher quality)
            ├── model.pth      ← fine-tuned weights
            ├── config.json    ← XTTS model config (from base model cache, NOT trainer config)
            └── vocab.json     ← tokenizer vocab (from base model cache)
"""

import asyncio
import glob
import logging
import os
import numpy as np
import torch
from pathlib import Path
from TTS.api import TTS
from wyoming.audio import AudioChunk, AudioStop
from wyoming.info import Attribution, Info, TtsProgram, TtsVoice, TtsVoiceSpeaker
from wyoming.tts import Synthesize
from wyoming.event import async_read_event, async_write_event

logging.basicConfig(level=logging.INFO)
_LOGGER = logging.getLogger(__name__)

# --- Configuration ---
PORT      = int(os.environ.get("XTTS_PORT", 10200))
VOICE_DIR = Path(os.environ.get("XTTS_VOICE_DIR", Path(__file__).parent / "voices"))
LANGUAGE  = os.environ.get("XTTS_LANGUAGE", "en")


# --- Device detection ---
def detect_device() -> str:
    requested = os.environ.get("XTTS_DEVICE", "auto").lower()
    if requested != "auto":
        print(f"[device] Forced to: {requested}")
        return requested

    if torch.cuda.is_available():
        print(f"[device] CUDA GPU detected: {torch.cuda.get_device_name(0)}")
        return "cuda"

    if torch.backends.mps.is_available():
        # Apple Silicon: XTTS speaker encoder uses FFT ops (aten::_fft_r2c) that produce
        # ComplexFloat tensors — MPS does not support ComplexFloat dtype.
        # PYTORCH_ENABLE_MPS_FALLBACK=1 allows the FFT to run on CPU but the result
        # still can't move back to MPS. So we always use CPU on Apple Silicon.
        if not os.environ.get("PYTORCH_ENABLE_MPS_FALLBACK"):
            print("[device] Apple Silicon detected — PYTORCH_ENABLE_MPS_FALLBACK=1 not set.")
            print("[device] Restart with: PYTORCH_ENABLE_MPS_FALLBACK=1 python3 server.py")
        else:
            print("[device] Apple Silicon — running on CPU (MPS doesn't support ComplexFloat for XTTS)")
        return "cpu"

    print("[device] No GPU detected — running on CPU")
    return "cpu"


DEVICE = detect_device()

# --- Load base model at startup ---
# The base model is always loaded. Fine-tuned models are loaded lazily on first request.
print(f"[startup] Loading base XTTS v2 model on {DEVICE}...")
_base_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(DEVICE)
print("[startup] Base model loaded. Server ready.")

# Per-voice model cache { voice_name: TTS instance }
_voice_model_cache: dict = {}


def get_voice_model(voice_name: str) -> TTS:
    """
    Returns a TTS model for the given voice.

    Fine-tuned model is used if voices/<name>/model/model.pth exists.
    Falls back to base model with reference WAVs otherwise.

    IMPORTANT: The fine-tuned model folder must contain:
      - model.pth   (the fine-tuned weights from training)
      - config.json (the XTTS model config — copy from base model cache,
                     NOT the trainer run config which has different keys)
      - vocab.json  (copy from base model cache)

    Base model cache location:
      ~/Library/Application Support/tts/tts_models--multilingual--multi-dataset--xtts_v2/
    """
    if voice_name in _voice_model_cache:
        return _voice_model_cache[voice_name]

    voice_path  = VOICE_DIR / voice_name
    model_dir   = voice_path / "model"
    model_path  = model_dir / "model.pth"
    config_path = model_dir / "config.json"

    if model_path.exists() and config_path.exists():
        _LOGGER.info(f"Loading fine-tuned model for '{voice_name}' from {model_dir}...")
        model = TTS(model_path=str(model_path), config_path=str(config_path)).to(DEVICE)
        _LOGGER.info(f"Fine-tuned model loaded for '{voice_name}'")
    else:
        _LOGGER.info(f"No fine-tuned model found for '{voice_name}' — using base model with reference WAVs")
        model = _base_model

    _voice_model_cache[voice_name] = model
    return model


def get_reference_wavs(voice_name: str) -> list:
    """Returns up to 10 reference WAV files for voice conditioning."""
    voice_path = VOICE_DIR / voice_name
    # Prefer a dedicated 'reference' subfolder if it exists
    ref_path = voice_path / "reference"
    search_path = ref_path if ref_path.exists() else voice_path
    wavs = sorted(glob.glob(str(search_path / "*.wav")))
    if not wavs:
        raise ValueError(f"No WAV reference files found in {search_path}")
    return wavs[:10]


def synthesize_to_pcm(text: str, voice_name: str) -> bytes:
    """Synthesize text to raw 16-bit PCM audio bytes at 22050 Hz mono."""
    model     = get_voice_model(voice_name)
    model_dir = VOICE_DIR / voice_name / "model"

    if (model_dir / "model.pth").exists():
        # Fine-tuned model — no reference WAVs needed
        wav = model.tts(text=text, language=LANGUAGE)
    else:
        # Base model — needs reference WAVs for voice conditioning
        speaker_wavs = get_reference_wavs(voice_name)
        wav = model.tts(text=text, speaker_wav=speaker_wavs, language=LANGUAGE)

    arr = np.clip(np.array(wav, dtype=np.float32), -1.0, 1.0)
    return (arr * 32767).astype(np.int16).tobytes()


def list_voices() -> list:
    """Scan voices directory and return Wyoming TtsVoice objects."""
    voices = []
    if not VOICE_DIR.exists():
        _LOGGER.warning(f"Voice directory not found: {VOICE_DIR}")
        return voices

    for voice_dir in sorted(VOICE_DIR.iterdir()):
        if not voice_dir.is_dir():
            continue
        has_finetuned = (voice_dir / "model" / "model.pth").exists()
        desc = f"Fine-tuned XTTS v2: {voice_dir.name}" if has_finetuned else f"XTTS v2 (reference): {voice_dir.name}"
        voices.append(TtsVoice(
            name=voice_dir.name,
            attribution=Attribution(name="Coqui XTTS v2", url="https://github.com/coqui-ai/TTS"),
            installed=True,
            description=desc,
            version="2",          # Required by wyoming >= 1.8.0
            languages=[LANGUAGE],
            speakers=[TtsVoiceSpeaker(name="default")],
        ))
    return voices


def build_info() -> Info:
    return Info(tts=[TtsProgram(
        name="wyoming-xtts",
        attribution=Attribution(name="Coqui XTTS v2", url="https://github.com/coqui-ai/TTS"),
        installed=True,
        description="Local XTTS v2 voice cloning",
        version="2",              # Required by wyoming >= 1.8.0
        voices=list_voices(),
    )])


# --- Wyoming protocol handler ---

async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    _LOGGER.info("Client connected")
    try:
        while True:
            event = await async_read_event(reader)
            if event is None:
                break
            _LOGGER.info(f"Event: {event.type}")

            if event.type == "describe":
                await async_write_event(build_info().event(), writer)
                _LOGGER.info("Sent describe response")

            elif event.type == "synthesize":
                req = Synthesize.from_event(event)
                # Use requested voice or fall back to first available
                if req.voice and req.voice.name:
                    voice_name = req.voice.name
                else:
                    voice_name = next(
                        (d.name for d in VOICE_DIR.iterdir() if d.is_dir()), "default"
                    )

                _LOGGER.info(f"Synthesizing '{req.text[:60]}' → voice '{voice_name}'")
                try:
                    loop = asyncio.get_event_loop()
                    audio_bytes = await loop.run_in_executor(
                        None, synthesize_to_pcm, req.text, voice_name
                    )
                    await async_write_event(
                        AudioChunk(audio=audio_bytes, rate=22050, width=2, channels=1).event(),
                        writer
                    )
                except Exception as e:
                    _LOGGER.error(f"Synthesis error: {e}", exc_info=True)
                finally:
                    await async_write_event(AudioStop().event(), writer)

    except Exception as e:
        _LOGGER.error(f"Handler error: {e}", exc_info=True)
    finally:
        _LOGGER.info("Client disconnected")
        writer.close()


async def main():
    server = await asyncio.start_server(handle_client, "0.0.0.0", PORT)
    voice_list = [d.name for d in VOICE_DIR.iterdir() if d.is_dir()] if VOICE_DIR.exists() else []
    _LOGGER.info(f"Wyoming XTTS listening on 0.0.0.0:{PORT}")
    _LOGGER.info(f"Device: {DEVICE} | Language: {LANGUAGE}")
    _LOGGER.info(f"Voice directory: {VOICE_DIR}")
    _LOGGER.info(f"Available voices: {voice_list}")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
