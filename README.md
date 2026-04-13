# Home Assistant Custom Voice Cloning

**Clone any voice and use it as your Home Assistant voice assistant — fully local, no cloud required.**

This guide walks you through the complete process: from raw audio clips to a working voice assistant that thinks, listens, and speaks in a cloned voice of your choice.

Built and battle-tested on Apple Silicon M4 Pro. All gotchas documented.

---

## What You're Building

```
You speak → [Wake Word] → [Speech-to-Text] → [LLM Brain] → [Text-to-Speech] → You hear
               (built-in)   Whisper/ElevenLabs  Claude/Ollama  XTTS/ElevenLabs
```

Every component is swappable. Start simple, upgrade as you go.

---

## Setup Flow

![Setup flow diagram](setup-flow.svg)


---

## Hardware Requirements

| Component | Minimum | Recommended |
|---|---|---|
| Computer | Any modern PC/Mac | Apple Silicon M1+ or NVIDIA GPU |
| RAM | 8GB | 16GB+ |
| Disk | 20GB free | 50GB free |
| OS | macOS / Linux / Windows | macOS or Linux |

---

## Quick Overview

The full process has 5 stages:

| Stage | What you do | Time |
|---|---|---|
| [1. Prepare](#stage-1-prepare-your-voice-clips) | Collect & convert audio clips | 30 min |
| [2. Server](#stage-2-set-up-wyoming-xtts-server) | Install XTTS + Wyoming | 30 min |
| [3. Fine-tune](#stage-3-fine-tune-optional-but-recommended) | Train model on your clips | 1-8 hours |
| [4. Pipeline](#stage-4-home-assistant-pipeline) | Wire everything into HA | 30 min |
| [5. Polish](#stage-5-polish) | Wake word, auto-start, prompt | 15 min |

---

## Stage 1: Prepare Your Voice Clips

### What you need
- **50+ audio clips** of the target voice (more = better quality)
- **Clean audio** — no background music, noise, or reverb
- **Varied content** — different sentences, emotions, pacing
- **6–30 seconds per clip** — shorter clips are less useful, longer ones get trimmed

### Where to get clips
- Record yourself speaking
- Extract from YouTube videos (check licensing)
- Use audiobook recordings
- Extract from podcasts

### Convert to the right format

XTTS requires **22050 Hz mono WAV**. Convert with ffmpeg:

```bash
# Install ffmpeg
brew install ffmpeg          # macOS
sudo apt install ffmpeg      # Linux

# Single file
ffmpeg -i input.mp3 -ar 22050 -ac 1 output.wav

# Bulk convert entire folder (handles spaces in folder names)
INPUT_DIR="/path/to/your clips"
OUTPUT_DIR="voices/myvoice"
mkdir -p "$OUTPUT_DIR"
for f in "$INPUT_DIR"/*.wav; do
    ffmpeg -i "$f" -ar 22050 -ac 1 "$OUTPUT_DIR/$(basename "$f")" -y
done
```

### Create transcripts (required for fine-tuning)

Create a `metadata.csv` file — pipe-separated, no header row:
```
david_0001|As I write this, I am 94 years old.
david_0002|I have had the most extraordinary life.
david_0003|I've been lucky enough to explore the wild places of our planet.
```

Rules:
- Filename column has **no .wav extension**
- No header row
- Pipe `|` separated
- Transcripts must be exact — no paraphrasing

See `scripts/example_metadata.csv` for reference.

---

## Stage 2: Set Up Wyoming XTTS Server

The XTTS server runs on your computer and exposes your cloned voice to Home Assistant via the Wyoming protocol.

### Install

**macOS Apple Silicon:**
```bash
git clone https://github.com/kevMR25/home-assistant-voice-cloning.git
cd ha-voice-cloning
chmod +x scripts/install-macos.sh && ./scripts/install-macos.sh
```

**Linux:**
```bash
git clone https://github.com/kevMR25/home-assistant-voice-cloning.git
cd ha-voice-cloning
chmod +x scripts/install-linux.sh && ./scripts/install-linux.sh
```

**Docker (NAS/any platform):**
```bash
mkdir -p voices/myvoice
cp /path/to/clips/*.wav voices/myvoice/
docker compose --profile cpu up -d      # CPU / NAS
docker compose --profile cuda up -d     # NVIDIA GPU
```

### Add your voice clips

```bash
mkdir -p voices/myvoice
cp /path/to/converted/clips/*.wav voices/myvoice/
```

### Start the server

```bash
# macOS Apple Silicon (REQUIRED env var):
source .venv/bin/activate
PYTORCH_ENABLE_MPS_FALLBACK=1 python3 server.py

# Linux / Windows:
source .venv/bin/activate && python3 server.py
```

First launch downloads the XTTS v2 model (~2GB). Subsequent launches use cache.

You should see:
```
[startup] Base model loaded. Server ready.
Wyoming XTTS listening on 0.0.0.0:10200
Available voices: ['myvoice']
```

### Connect to Home Assistant

1. **Settings → Devices & Services → Add Integration → Wyoming Protocol**
2. Host: `<your computer's IP>`  Port: `10200`
3. HA auto-discovers your voices

---

## Stage 3: Fine-Tune (Optional but Recommended)

Fine-tuning trains the model weights on your specific voice. Quality improvement is significant — worth the time if you have transcripts.

**Without fine-tuning:** XTTS uses your clips as reference audio. Good but inconsistent.
**With fine-tuning:** Model learns your voice's specific characteristics. Much more natural.

### Requirements
- Your converted WAV clips
- Your `metadata.csv` with transcripts
- [xtts-finetune-webui](https://github.com/daswer123/xtts-finetune-webui) cloned alongside this repo

### Setup

```bash
# Clone the fine-tuner alongside this repo
cd .. && git clone https://github.com/daswer123/xtts-finetune-webui.git
cd ha-voice-cloning
source .venv/bin/activate
```

### Prepare dataset

```bash
python3 scripts/prep_dataset.py \
    --wavs_dir voices/myvoice \
    --metadata /path/to/metadata.csv \
    --voice_name myvoice
```

This creates the train/eval split without Whisper transcription since you already have transcripts.

### Train

```bash
# macOS Apple Silicon:
PYTORCH_ENABLE_MPS_FALLBACK=1 python3 scripts/train.py \
    --voice_name myvoice \
    --epochs 6

# Linux / Windows:
python3 scripts/train.py --voice_name myvoice --epochs 6
```

**Estimated time:**
| Clips | Epochs | RTX 3080 | M4 Pro (CPU) | Pi 5 |
|-------|--------|----------|--------------|------|
| ~100  | 6      | ~15 min  | ~1h          | ~8h  |
| ~400  | 6      | ~45 min  | ~5h          | ~30h |

Try 10–12 epochs for tighter voice similarity.

### Deploy fine-tuned model

```bash
# Find checkpoint
CHECKPOINT=$(dirname $(find ../xtts-finetune-webui/run/training -name "best_model.pth" | head -1))

# Create model folder
mkdir -p voices/myvoice/model

# Copy weights
cp "$CHECKPOINT/best_model.pth" voices/myvoice/model/model.pth

# ⚠️ IMPORTANT: Copy config from BASE MODEL CACHE — not the trainer run folder
# The trainer also produces a config.json but it's a training run config, not a model config.
# Using the wrong one causes a FileNotFoundError at load time.

# macOS cache:
BASE=~/Library/Application\ Support/tts/tts_models--multilingual--multi-dataset--xtts_v2
cp "$BASE/config.json" voices/myvoice/model/
cp "$BASE/vocab.json"  voices/myvoice/model/

# Linux cache:
# BASE=~/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2
```

Restart server — fine-tuned model loads automatically on first synthesis request.

---

## Stage 4: Home Assistant Pipeline

### Speech-to-Text (STT)

**Option A — Local Whisper (free, private):**
```bash
docker run -d \
  --name wyoming-whisper \
  --restart unless-stopped \
  -p 10300:10300 \
  -v ~/wyoming-whisper:/data \
  rhasspy/wyoming-whisper \
  --model small \
  --language en
```
Add to HA: Settings → Devices & Services → Wyoming Protocol → host: `<your IP>` → port: `10300`

**Option B — ElevenLabs STT (faster, requires account):**
Install ElevenLabs integration in HA via HACS, add your API key, select ElevenLabs as your STT provider in the pipeline.

---

### Conversation Agent (LLM Brain)

**Option A — Claude Haiku (fast, smart, ~$0.001/interaction):**
1. Get API key from `console.anthropic.com`
2. HA → Settings → Devices & Services → Add Integration → **Anthropic**
3. Paste API key
4. Set Conversation agent to **Claude conversation** in your pipeline

---

**Option B — Local Ollama (free, fully private, no API key needed):**

Ollama runs LLMs entirely on your machine. No cost, no data leaving your network. Slower than Claude but completely self-contained.

**Install Ollama:**
```bash
# macOS:
brew install ollama

# Linux:
curl -fsSL https://ollama.com/install.sh | sh
```

**Pull a model** — choose based on your available RAM:
```bash
ollama pull llama3.3:70b      # Best quality  — needs 48GB+ RAM
ollama pull qwen2.5:32b       # Great balance — needs 24GB+ RAM
ollama pull qwen2.5:14b       # Good quality  — needs 16GB+ RAM
ollama pull llama3.2:3b       # Fast/light    — needs 8GB RAM
```

**Start Ollama** (runs on port 11434):
```bash
ollama serve
```

**Install Extended OpenAI Conversation in HA via HACS:**
- HACS → Integrations → search "Extended OpenAI Conversation" → Install → Restart HA

**Add the integration:**
- Settings → Devices & Services → Add Integration → **Extended OpenAI Conversation**
- **API Key:** `sk-placeholder` (Ollama doesn't require real auth — any value works)
- **Base URL:** `http://<your computer's IP>:11434/v1`
- **Model:** the model you pulled (e.g. `llama3.3:70b`)

**Add your persona prompt** under the Instructions field in the integration config.

**Set in pipeline:** Conversation agent → your Ollama entry

> **Tip:** If HA and Ollama run on the same machine, use `http://localhost:11434/v1`. If they're on different machines (e.g. HA on a Pi, Ollama on a Mac Mini), use the Mac Mini's LAN IP.

---

### Text-to-Speech (TTS)

**Option A — Your cloned XTTS voice (local, ~4-8s/sentence):**
Already set up in Stage 2. Select `wyoming-xtts` and your voice name in the pipeline.

**Option B — ElevenLabs with cloned voice (fast, ~0.5s/sentence):**
- Upload your best 30–60 second clip to ElevenLabs voice cloning at `elevenlabs.io`
- Install ElevenLabs integration in HA via HACS
- Select your cloned voice in the pipeline

> **Note on speed:** XTTS on CPU takes 4-8 seconds per sentence. If real-time responsiveness matters, ElevenLabs TTS is dramatically faster. You can use your XTTS model locally for quality reference and ElevenLabs for the live pipeline — they're independent.

---

### Wire It All Together

**Settings → Voice Assistants → Add Assistant:**
- **Name:** your assistant name (e.g. "David Attenborough")
- **Conversation agent:** Claude or Ollama
- **Speech-to-text:** Whisper or ElevenLabs
- **Text-to-speech:** wyoming-xtts or ElevenLabs
- **Voice:** your cloned voice

---

### Persona Prompt

Add a system prompt to your conversation agent to give it personality.

**Example — David Attenborough style:**
```
You are David Attenborough, the legendary British naturalist and broadcaster.
Speak with his characteristic warmth, wisdom, and quiet gravitas.
Frame everyday situations as if narrating a nature documentary.
Find wonder in the mundane. Use rich but never ostentatious language.
Keep responses concise — you are speaking aloud, not writing.
Speak in flowing sentences, never bullet points.
You also control a smart home. When asked to control devices, do so
naturally and in character. For example: "The lights dim now, as evening
descends upon the living room."
```

**Generic assistant style:**
```
You are a helpful home assistant. Keep responses brief and conversational —
you are speaking aloud, not writing. Avoid lists and bullet points.
Answer clearly and directly, then stop.
```

---

## Stage 5: Polish

### Wake Word

Your HA Voice device has several built-in wake words that work immediately with no setup:

**Settings → Devices & Services → your HA Voice device → Configure → Wake word:**
- **Hey Jarvis**
- **Hey Mycroft**
- **Okay Nabu**

Pick one and it activates immediately — no training needed, works for any voice out of the box.

> **Note:** Custom wake words via openWakeWord are possible but integration with the HA Voice Preview Edition is limited. The built-in options above are reliable and the recommended starting point.

---

### Auto-Start on Boot

**macOS (launchd):**
```bash
cp configs/com.ha-voice.plist ~/Library/LaunchAgents/
sed -i '' 's/YOUR_USERNAME/your_actual_username/g' ~/Library/LaunchAgents/com.ha-voice.plist
launchctl load ~/Library/LaunchAgents/com.ha-voice.plist

# Verify it's running:
launchctl list | grep ha-voice
lsof -i :10200
```

**Linux (systemd):**
```bash
sudo cp configs/ha-voice.service /etc/systemd/system/
# Edit YOUR_USERNAME in the file first
sudo systemctl daemon-reload
sudo systemctl enable --now ha-voice
sudo journalctl -u ha-voice -f
```

**Docker:** Already persistent via `restart: unless-stopped`

---

## Version Requirements (Critical)

These caused issues during development — read before installing:

| Package | Required | Why |
|---|---|---|
| Python | **3.11 exactly** | TTS 0.22.0 requires `<3.12` |
| torch | **2.1.2** | torch 2.6+ changed `weights_only` default, breaks XTTS checkpoint loading |
| torchaudio | **2.1.2** | Must match torch version |
| transformers | **4.47.1** | TTS 0.22.0 imports `BeamSearchScorer` removed in transformers 5.x |
| wyoming | any | 1.8.0+ requires `version` arg on `TtsVoice`/`TtsProgram` — handled in server.py |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `pip install TTS` fails | You're on Python 3.12+. Install Python 3.11: `brew install python@3.11` |
| `BeamSearchScorer` ImportError | `pip install "transformers==4.47.1"` |
| `UnpicklingError: weights_only` | `pip install torch==2.1.2 torchaudio==2.1.2` |
| `ComplexFloat` MPS error | Set `PYTORCH_ENABLE_MPS_FALLBACK=1` (Apple Silicon only) |
| `TtsVoice missing: version` | Use this repo's `server.py` — handles wyoming 1.8.0+ |
| `FileNotFoundError: model.pth/model.pth` | Fine-tuned model must be at `voices/name/model/model.pth` |
| Wrong `config.json` error | Must come from base model cache, not trainer run folder |
| "Failed to connect" in HA | Use LAN IP not localhost, check firewall, verify `lsof -i :10200` |
| Port already in use | `kill $(lsof -ti :10200)` |
| Fine-tuned model not loading | Loads lazily — check server logs on first synthesis request |
| XTTS synthesis slow | Expected on CPU (~4-8s). Use ElevenLabs TTS for faster live responses |
| Ollama not reachable from HA | Use machine's LAN IP, not localhost. Check `ollama serve` is running |
| Extended OpenAI auth error | Use any placeholder API key — Ollama doesn't require real auth |

---

## Architecture Reference

```
┌─────────────────────────────────────────────────────┐
│                   Your Computer                      │
│                                                      │
│  ┌──────────────┐  ┌──────────────┐                 │
│  │ Wyoming XTTS │  │    Ollama    │                 │
│  │ Port: 10200  │  │ Port: 11434  │                 │
│  └──────┬───────┘  └──────┬───────┘                 │
│         │                 │                          │
│  ┌──────┴─────────────────┴──────┐                  │
│  │       Wyoming Whisper         │                  │
│  │       Port: 10300             │                  │
│  └──────────────┬────────────────┘                  │
└─────────────────┼───────────────────────────────────┘
                  │ Local Network
┌─────────────────┴───────────────────────────────────┐
│            Home Assistant                            │
│                                                      │
│  Voice Pipeline:                                     │
│  Wake Word → STT → Conversation → TTS               │
└─────────────────┬───────────────────────────────────┘
                  │
      ┌───────────┴───────────┐
      │   HA Voice Device     │
      │  (Voice PE, Echo,     │
      │   phone app, etc.)    │
      └───────────────────────┘
```

---

## Credits

- [Coqui TTS / XTTS v2](https://github.com/coqui-ai/TTS)
- [wyoming](https://github.com/rhasspy/wyoming)
- [xtts-finetune-webui](https://github.com/daswer123/xtts-finetune-webui)
- [openWakeWord](https://github.com/dscripka/openWakeWord)
- [Home Assistant](https://www.home-assistant.io)
- [Ollama](https://ollama.com)

Built by [@kevinrohrmeier](https://github.com/kevinrohrmeier)

---

## License

MIT
