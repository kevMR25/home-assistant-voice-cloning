# Home Assistant Local AI — Complete Setup Guide

**Build a fully local, private AI voice assistant for Home Assistant — with a cloned voice, local LLM, and no cloud required.**

Or mix and match: use cloud LLMs for speed, local models for privacy. Every component is swappable.

Built and battle-tested on Apple Silicon M4 Pro. All gotchas documented.

---

## What You're Building

```
You speak → [Wake Word] → [STT] → [LLM Brain] → [Cloned Voice TTS] → You hear
             (on-device)   Whisper  Ollama/Claude   XTTS/ElevenLabs
```

**Five parts — follow in order for the full experience, or jump to what you need:**

| Part | What | Time |
|---|---|---|
| [1. Home Assistant Voice Assistant](#part-1--home-assistant-voice-assistant) | STT, TTS, wake word, pipeline | 30 min |
| [2. Local LLM with Ollama](#part-2--local-llm-with-ollama) | Your own AI brain, free, private | 30 min |
| [3. Cloud LLM Options](#part-3--cloud-llm-options) | Claude, ChatGPT, Gemini | 15 min |
| [4. Voice Cloning with XTTS](#part-4--voice-cloning-with-xtts) | Clone any voice as your TTS | 1–8 hours |
| [5. Tying It All Together](#part-5--tying-it-all-together) | Full pipeline end-to-end | 15 min |

---

## Complete Setup Walkthrough

This is the full path from zero to a working AI voice assistant. Follow every step in order.

---

### Step 1 — Install Home Assistant

If you don't have HA yet, install it on a dedicated machine (Raspberry Pi, mini PC, or VM):
- Official guide: `home-assistant.io/installation`
- Recommended: Home Assistant OS on a Raspberry Pi 4/5 or mini PC

If you already have HA running, skip to Step 2.

---

### Step 2 — Set Up Speech-to-Text (Whisper)

Whisper converts your voice to text. Run it on your computer (not the HA machine) via Docker:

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

Then add it to Home Assistant:
1. **Settings → Devices & Services → Add Integration**
2. Search **Wyoming Protocol**
3. Host: `<IP of the machine running Docker>`  Port: `10300`
4. Click Submit — HA will detect Whisper automatically

---

### Step 3 — Set Up Text-to-Speech

You have two options — start with Piper (fast, no setup) and swap to your cloned voice later.

**Option A — Piper (fast built-in voices, good starting point):**
```bash
docker run -d \
  --name wyoming-piper \
  --restart unless-stopped \
  -p 10201:10200 \
  -v ~/wyoming-piper:/data \
  rhasspy/wyoming-piper \
  --voice en_US-lessac-medium
```
Add to HA: Wyoming Protocol → same IP → port `10201`

**Option B — ElevenLabs (cloud, fast, voice cloning available):**
Install ElevenLabs integration via HACS → add your API key.

**Option C — Your own cloned voice (see Part 4):**
Set up after completing Steps 1–5, then swap TTS in your pipeline.

---

### Step 4 — Choose Your AI Brain (LLM)

This is what actually thinks and responds. Pick one:

**Option A — Local Ollama (free, private, recommended):**

```bash
# Install Ollama
brew install ollama          # macOS
# or download from ollama.com for Windows
# or: curl -fsSL https://ollama.com/install.sh | sh  (Linux)

# Start it
ollama serve

# Pull a model (choose based on your RAM — see Part 2 for full table)
ollama pull llama3.2:3b     # 8GB RAM
ollama pull qwen2.5:14b     # 16GB RAM
ollama pull llama3.3:70b    # 48GB RAM
```

Then install **Extended OpenAI Conversation** via HACS and connect it to HA (see Part 2 for full steps).

**Option B — Claude (fast, smart, ~$0.001/interaction):**
Get key at `console.anthropic.com` → HA → Add Integration → **Anthropic** → paste key.

**Option C — ChatGPT:**
Get key at `platform.openai.com` → HA → Add Integration → **OpenAI Conversation** → paste key.

**Option D — Gemini (free tier available):**
Get key at `aistudio.google.com` → HA → Add Integration → **Google Generative AI Conversation** → paste key.

---

### Step 5 — Wire the Pipeline Together

Now connect all the pieces in Home Assistant:

1. **Settings → Voice Assistants → Add Assistant** (or edit your existing one)
2. Fill in:
   - **Name:** whatever you want (e.g. "My Assistant")
   - **Language:** English
   - **Conversation agent:** your LLM (Ollama / Claude / ChatGPT / Gemini)
   - **Speech-to-text:** Whisper (the Wyoming entry you added)
   - **Text-to-speech:** Piper or ElevenLabs (for now)
   - **Voice:** pick one from the dropdown
3. Click **Update**

---

### Step 6 — Set Up Your Voice Hardware

**Home Assistant Voice Preview Edition (easiest):**
1. Plug it in — HA discovers it automatically
2. **Settings → Devices & Services → find your Voice PE → Configure**
3. Set **Assistant** to the one you just created
4. Set **Wake word** to Hey Jarvis, Hey Mycroft, or Okay Nabu
5. Say your wake word and test it

**Android/iPhone (companion app):**
- Open the HA app → tap the Assist mic icon
- No wake word needed — just tap and speak

**Raspberry Pi satellite:**
- See the [Linux Voice Assistant](https://github.com/OHF-Voice/linux-voice-assistant) project

---

### Step 7 — Test the Full Pipeline

Say your wake word followed by a command:
> "Hey Jarvis, turn on the living room lights."

You should hear a response in your chosen TTS voice. If something doesn't work, check the troubleshooting section at the bottom.

---

### Step 8 — Clone a Voice (Optional — Highly Recommended)

This replaces your TTS voice with a realistic clone of any voice you choose. See [Part 4](#part-4--voice-cloning-with-xtts) for the full walkthrough, then come back and swap the TTS in your pipeline.

---

### Step 9 — Give Your Assistant a Personality

Add a system prompt to your LLM conversation agent. In your LLM integration settings, find the **Instructions** or **System prompt** field and add something like:

```
You are a helpful home assistant. Keep responses brief and conversational —
you are speaking aloud, not writing. Avoid lists and bullet points.
Answer clearly and directly, then stop.
```

Or go full character — see the persona prompts in [Part 5](#part-5--tying-it-all-together).

---

### Step 10 — Auto-Start Everything on Boot

So the services survive restarts without you running commands. See [Part 5](#part-5--tying-it-all-together) for launchd (macOS), systemd (Linux), and Docker auto-restart setup.

---

## All-in-One Docker Quick Start

Alternatively, spin up the full local stack in one command:

```bash
git clone https://github.com/kevMR25/home-assistant-voice-cloning.git
cd home-assistant-voice-cloning

# Add your voice WAVs (22050 Hz mono) — skip if using Piper instead
mkdir -p voices/myvoice
cp /path/to/clips/*.wav voices/myvoice/

# Start everything (XTTS + Whisper + Ollama + Open WebUI)
docker compose --profile full up -d

# Or individual services:
docker compose --profile tts up -d        # XTTS cloned voice only
docker compose --profile stt up -d        # Whisper STT only
docker compose --profile llm up -d        # Ollama + Open WebUI only
docker compose --profile piper up -d      # Piper TTS (fast built-in voices)
docker compose --profile cuda up -d       # NVIDIA GPU variant

# Pull a model into Ollama after starting
docker exec ha-ollama ollama pull llama3.3:70b
```

Then add each service to HA via Wyoming Protocol:
- XTTS/Piper: `<your IP>:10200`
- Whisper: `<your IP>:10300`

---

## Part 1 — Home Assistant Voice Assistant

### What is Assist?

Assist is Home Assistant's voice assistant framework. It connects four components into a pipeline:

- **Wake word** — listens for a trigger phrase to activate
- **STT (Speech-to-Text)** — converts your speech to text
- **Conversation agent** — the AI brain that understands and responds
- **TTS (Text-to-Speech)** — speaks the response back

Each component is independently swappable. Mix local and cloud services freely.

### Hardware Options

| Device | Effort | Cost | Notes |
|---|---|---|---|
| **HA Voice Preview Edition** | Plug and play | ~$65 | Best experience, dedicated hardware |
| **Android/iPhone** | Easy | Free | HA companion app |
| **Raspberry Pi + USB mic** | Medium | ~$40 | Custom satellite, any room |
| **Linux machine** | Medium | Free | Always-on, powerful |
| **Existing HomePod/Echo** | Varies | Already owned | Limited integration |

### STT Options

| Option | Cost | Privacy | Speed | Setup |
|---|---|---|---|---|
| Whisper (local Docker) | Free | ✅ Local | Good | Easy |
| ElevenLabs STT | Paid | Cloud | Fast | Easy |
| HA Cloud | Subscription | Cloud | Fast | Easiest |

**Whisper model guide:**
| Model | Size | Speed | Accuracy |
|---|---|---|---|
| `tiny` | 75MB | Fastest | Basic |
| `small` | 244MB | Fast | Good ← recommended |
| `medium` | 769MB | Moderate | Better |
| `large-v3` | 1.5GB | Slow | Best |

### TTS Options

| Option | Cost | Privacy | Speed | Voice quality |
|---|---|---|---|---|
| Piper (local) | Free | ✅ Local | Fast | Good pre-trained voices |
| XTTS cloned voice (local) | Free | ✅ Local | 4-8s/sentence | Excellent — your own voice |
| ElevenLabs | Paid | Cloud | Fast | Excellent |
| HA Cloud | Subscription | Cloud | Fast | Good |

### Wake Word Options (Built-in, no setup)

- **Hey Jarvis**
- **Hey Mycroft**
- **Okay Nabu**

Set on your device: **Settings → Devices & Services → your HA Voice device → Configure → Wake word**

---

## Part 2 — Local LLM with Ollama

Ollama runs AI models entirely on your machine. No API key, no cost, no data leaving your network.

### Why Ollama?

- **Free** — no per-token costs ever
- **Private** — nothing leaves your machine
- **Fast** — no network latency once loaded
- **Offline** — works without internet
- **OpenAI-compatible API** — works with any tool built for OpenAI

### Model Recommendations by RAM

| RAM | Recommended model | Quality | Notes |
|---|---|---|---|
| 8GB | `llama3.2:3b` | Decent | Good for basic commands |
| 16GB | `qwen2.5:14b` | Good | Solid all-rounder |
| 24GB | `qwen2.5:32b` | Great | Near GPT-3.5 quality |
| 32GB | `llama3.3:70b` (quantized) | Excellent | Near GPT-4 quality |
| 48GB+ | `llama3.3:70b` (full) | Best | Top open-source quality |

> Apple Silicon unified memory counts fully — an M2 Pro with 32GB runs 32B models well.

### Install Ollama

**macOS:**
```bash
brew install ollama
# Or download the app from ollama.com — runs as a menu bar service, auto-starts on login
```

**Linux:**
```bash
curl -fsSL https://ollama.com/install.sh | sh
# Auto-installs as a systemd service
```

**Windows:**
Download installer from `ollama.com`

**Docker:**
```bash
docker run -d \
  --name ollama \
  --restart unless-stopped \
  -p 11434:11434 \
  -v ollama:/root/.ollama \
  ollama/ollama
```

### Pull and Run a Model

```bash
ollama serve                          # start if not using the app

ollama pull llama3.3:70b             # download your chosen model
ollama run llama3.3:70b "Hello!"     # test it
ollama list                           # see all downloaded models
```

### Open WebUI — Your Local ChatGPT Interface

```bash
docker run -d \
  --name open-webui \
  --restart unless-stopped \
  -p 3000:8080 \
  -v open-webui:/app/backend/data \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  ghcr.io/open-webui/open-webui:main
```

Open `http://localhost:3000` — sign up with any email/password (local only, no internet needed).

### Connect Ollama to Home Assistant

1. **Install Extended OpenAI Conversation via HACS:**
   - HACS → Integrations → search "Extended OpenAI Conversation" → Install → Restart HA

2. **Add the integration:**
   - Settings → Devices & Services → Add Integration → **Extended OpenAI Conversation**
   - **API Key:** `sk-placeholder` ← any value works, Ollama doesn't check
   - **Base URL:** `http://<your machine's IP>:11434/v1`
   - **Model:** your pulled model name (e.g. `llama3.3:70b`)

3. **Add persona prompt** under the Instructions field (see Part 5)

4. **Set in pipeline:** Conversation agent → your Ollama entry

> **Tip:** Same machine as HA? Use `http://localhost:11434/v1`. Different machine? Use the LAN IP.

---

## Part 3 — Cloud LLM Options

Cloud LLMs are faster than local models and need no hardware. Use them when speed matters more than privacy, or when your machine doesn't have enough RAM for a capable local model.

### Comparison

| Provider | Model | Speed | Cost/interaction | Privacy | Best for |
|---|---|---|---|---|---|
| **Anthropic** | Claude Haiku | ⚡⚡⚡ | ~$0.001 | Cloud | Best personality/persona |
| **OpenAI** | GPT-4o mini | ⚡⚡⚡ | ~$0.001 | Cloud | Best general capability |
| **Google** | Gemini Flash | ⚡⚡⚡ | Free tier | Cloud | Free option |
| **Ollama** | llama3.3:70b | ⚡ | Free | ✅ Local | Maximum privacy |

### Option A — Claude (Anthropic)

Best at following persona prompts and natural conversation style.

1. Get API key: `console.anthropic.com` → API Keys → Create Key
2. **Settings → Devices & Services → Add Integration → Anthropic**
3. Paste API key → Submit
4. Set Conversation agent to **Claude conversation** in your pipeline

Recommended model: `claude-haiku-4-5` — fastest and cheapest Haiku model.

### Option B — ChatGPT (OpenAI)

Most capable general-purpose model, excellent at home automation commands.

1. Get API key: `platform.openai.com` → API Keys → Create Key
2. **Settings → Devices & Services → Add Integration → OpenAI Conversation**
3. Paste API key → Submit
4. Set Conversation agent to **OpenAI Conversation** in your pipeline

Recommended model: `gpt-4o-mini` — fast, cheap, capable.

### Option C — Gemini (Google)

Has a generous free tier — best way to start experimenting without any cost.

1. Get API key: `aistudio.google.com` → Get API Key (free)
2. **Settings → Devices & Services → Add Integration → Google Generative AI Conversation**
3. Paste API key → Submit
4. Set Conversation agent to **Google Generative AI** in your pipeline

Recommended model: `gemini-2.0-flash` — fast and available on free tier.

### Which Should I Pick?

- **No cost ever, maximum privacy:** Ollama (local)
- **Best quality + speed:** Claude Haiku or GPT-4o mini
- **Free cloud option to start:** Gemini Flash
- **Best at persona/character prompts:** Claude
- **Already have OpenAI credits:** GPT-4o mini

You can switch between any of them anytime — just change the Conversation agent in your pipeline settings.

---

## Part 4 — Voice Cloning with XTTS

Clone any voice and use it as your TTS provider. Fully local, no cloud required.

### What You Need

- **50+ audio clips** of the target voice
- **WAV format, 22050 Hz mono** (convert with ffmpeg — see below)
- **Clean audio** — no background music, noise, or reverb
- **6–30 seconds per clip**
- **Transcripts** (optional but needed for fine-tuning)

### Where to Get Voice Clips

- Record yourself speaking naturally
- Extract from YouTube/podcasts (check licensing)
- Use audiobook recordings
- Any consistent, clean audio source

### Convert Clips to the Right Format

XTTS requires **22050 Hz mono WAV**:

```bash
# Install ffmpeg
brew install ffmpeg          # macOS
sudo apt install ffmpeg      # Linux

# Single file
ffmpeg -i input.mp3 -ar 22050 -ac 1 output.wav

# Bulk convert entire folder (handles spaces in path names)
INPUT_DIR="/path/to/your clips"
OUTPUT_DIR="voices/myvoice"
mkdir -p "$OUTPUT_DIR"
for f in "$INPUT_DIR"/*.wav; do
    ffmpeg -i "$f" -ar 22050 -ac 1 "$OUTPUT_DIR/$(basename "$f")" -y
done
```

### Install the XTTS Server

**macOS Apple Silicon:**
```bash
git clone https://github.com/kevMR25/home-assistant-voice-cloning.git
cd home-assistant-voice-cloning
chmod +x scripts/install-macos.sh && ./scripts/install-macos.sh
```

**Linux:**
```bash
chmod +x scripts/install-linux.sh && ./scripts/install-linux.sh
```

**Docker (NAS/any platform):**
```bash
docker compose --profile tts up -d
```

### Start the Server

```bash
# macOS Apple Silicon — PYTORCH_ENABLE_MPS_FALLBACK=1 is REQUIRED:
source .venv/bin/activate
PYTORCH_ENABLE_MPS_FALLBACK=1 python3 server.py

# Linux / Windows:
source .venv/bin/activate && python3 server.py
```

First launch downloads the XTTS v2 model (~2GB). You'll see a license prompt — type `y`.

You should see:
```
[startup] Base model loaded. Server ready.
Wyoming XTTS listening on 0.0.0.0:10200
Available voices: ['myvoice']
```

Add to HA: **Settings → Devices & Services → Wyoming Protocol** → port `10200`

### Fine-Tuning (Optional — Significantly Better Quality)

Fine-tuning trains the model weights on your specific voice. Much more natural and consistent than reference-only cloning. Requires transcripts.

**Create `metadata.csv`** (pipe-separated, no header row):
```
david_0001|As I write this, I am 94 years old.
david_0002|I have had the most extraordinary life.
david_0003|I've been lucky enough to explore the wild places of our planet.
```
Rules: no `.wav` extension in filename column, no header row, exact transcripts only.

**Run fine-tuning:**
```bash
# Clone the fine-tuner alongside this repo
cd .. && git clone https://github.com/daswer123/xtts-finetune-webui.git
cd home-assistant-voice-cloning
source .venv/bin/activate

# Prepare dataset (skips Whisper — uses your transcripts directly)
python3 scripts/prep_dataset.py \
    --wavs_dir voices/myvoice \
    --metadata /path/to/metadata.csv \
    --voice_name myvoice

# Train
# macOS Apple Silicon:
PYTORCH_ENABLE_MPS_FALLBACK=1 python3 scripts/train.py \
    --voice_name myvoice --epochs 6

# Linux / Windows:
python3 scripts/train.py --voice_name myvoice --epochs 6
```

**Estimated training time:**

| Clips | Epochs | RTX 3080 | M4 Pro (CPU) | Pi 5 |
|-------|--------|----------|--------------|------|
| ~100  | 6      | ~15 min  | ~1h          | ~8h  |
| ~400  | 6      | ~45 min  | ~5h          | ~30h |

Try 10–12 epochs for tighter voice similarity. Don't let the machine sleep during training.

**Deploy the fine-tuned model:**
```bash
# Find the best checkpoint
CHECKPOINT=$(dirname $(find ../xtts-finetune-webui/run/training -name "best_model.pth" | head -1))

# Create model folder in your voice directory
mkdir -p voices/myvoice/model
cp "$CHECKPOINT/best_model.pth" voices/myvoice/model/model.pth

# ⚠️ IMPORTANT: Copy config from BASE MODEL CACHE — NOT the trainer run folder.
# The trainer also produces a config.json but it's a training config with different keys.
# Using the wrong one causes FileNotFoundError at load time.

# macOS base model cache:
BASE=~/Library/Application\ Support/tts/tts_models--multilingual--multi-dataset--xtts_v2
cp "$BASE/config.json" voices/myvoice/model/
cp "$BASE/vocab.json"  voices/myvoice/model/

# Linux base model cache:
# BASE=~/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2
```

Restart the server — it auto-detects fine-tuned models on the first synthesis request.

### Voice Folder Structure

```
voices/
└── myvoice/
    ├── *.wav              ← reference WAVs (used without fine-tuning, up to 10)
    ├── reference/         ← optional subfolder (takes priority over root WAVs)
    │   └── *.wav
    └── model/             ← fine-tuned model (optional, better quality)
        ├── model.pth      ← fine-tuned weights (renamed from best_model.pth)
        ├── config.json    ← from BASE MODEL CACHE (not trainer run folder)
        └── vocab.json     ← from base model cache
```

---

## Part 5 — Tying It All Together

### Full Pipeline Reference

**Settings → Voice Assistants → your assistant:**

| Pipeline step | Local (private) | Cloud (fast) |
|---|---|---|
| Wake word | Hey Jarvis / Okay Nabu (on-device) | Same |
| Speech-to-text | Whisper · port 10300 | ElevenLabs / HA Cloud |
| Conversation agent | Ollama · port 11434 | Claude / ChatGPT / Gemini |
| Text-to-speech | XTTS cloned voice · port 10200 | ElevenLabs |

### Persona Prompts

Add a system prompt in your LLM integration's **Instructions** field.

**David Attenborough style:**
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

**JARVIS style:**
```
You are JARVIS, an advanced AI assistant managing this smart home.
Speak with calm precision and occasional dry wit. Be efficient and direct.
Naturally reference home status when relevant. You take home management seriously.
Keep responses brief — you are speaking aloud, not writing.
```

**Generic helpful assistant:**
```
You are a helpful home assistant. Keep responses brief and conversational —
you are speaking aloud, not writing. Avoid lists and bullet points.
Answer clearly and directly, then stop.
```

### Services Port Reference

| Service | Port | What it does |
|---|---|---|
| Wyoming XTTS | 10200 | Cloned voice TTS |
| Wyoming Piper | 10200 | Built-in voice TTS (alternative) |
| Wyoming Whisper | 10300 | Local speech-to-text |
| Ollama | 11434 | Local LLM inference |
| Open WebUI | 3000 | Chat interface for Ollama |

### Auto-Start on Boot

**macOS (launchd) — XTTS server:**
```bash
cp configs/com.ha-voice.plist ~/Library/LaunchAgents/
sed -i '' 's/YOUR_USERNAME/your_actual_username/g' \
    ~/Library/LaunchAgents/com.ha-voice.plist
launchctl load ~/Library/LaunchAgents/com.ha-voice.plist

# Verify it started:
launchctl list | grep ha-voice
lsof -i :10200
```

**macOS — Ollama:** Install the Ollama app from `ollama.com`. It auto-starts on login via the menu bar.

**Linux (systemd) — XTTS server:**
```bash
sudo cp configs/ha-voice.service /etc/systemd/system/
# Edit YOUR_USERNAME in the file first
sudo systemctl daemon-reload
sudo systemctl enable --now ha-voice
sudo journalctl -u ha-voice -f
```

**Linux — Ollama:** Auto-configured as a systemd service by the install script.

**Docker:** All services auto-restart via `restart: unless-stopped`. No further setup needed.

---

## Version Requirements (Critical)

These caused real problems during development — read before installing:

| Package | Required | Why |
|---|---|---|
| Python | **3.11 exactly** | TTS 0.22.0 requires `<3.12` |
| torch | **2.1.2** | torch 2.6+ changed `weights_only` default, breaks XTTS checkpoint loading |
| torchaudio | **2.1.2** | Must match torch version |
| transformers | **4.47.1** | `BeamSearchScorer` removed in transformers 5.x, breaks TTS import |
| wyoming | any | 1.8.0+ requires `version` arg on `TtsVoice`/`TtsProgram` — handled in server.py |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `pip install TTS` fails — no version found | You're on Python 3.12+. Install Python 3.11: `brew install python@3.11` |
| `BeamSearchScorer` ImportError | `pip install "transformers==4.47.1"` |
| `UnpicklingError: weights_only` | `pip install torch==2.1.2 torchaudio==2.1.2` |
| `ComplexFloat` MPS error on Apple Silicon | Set `PYTORCH_ENABLE_MPS_FALLBACK=1` before running server |
| `TtsVoice missing: version` | Use this repo's `server.py` — it handles wyoming 1.8.0+ |
| `FileNotFoundError: model.pth/model.pth` | Fine-tuned model must be at `voices/name/model/model.pth` |
| Wrong `config.json` — FileNotFoundError on load | Copy config from base model cache, not trainer run folder |
| "Failed to connect" in HA | Use LAN IP not localhost, check firewall, verify port with `lsof -i :PORT` |
| Port already in use | `kill $(lsof -ti :10200)` — replace port as needed |
| Ollama not reachable from HA | Use machine's LAN IP not localhost. Verify `ollama serve` is running |
| Extended OpenAI Conversation auth error | Use any placeholder API key — Ollama doesn't check auth |
| XTTS synthesis slow (4-8s) | Expected on CPU. Switch to ElevenLabs TTS for faster live responses |
| Fine-tuned model not loading | Loads lazily on first synthesis — check server terminal for errors |
| No voices listed in HA pipeline | Voice folder needs `.wav` files or `model/model.pth` |
| HA Voice PE not responding to wake word | Check wake word is set in device config, not just pipeline config |

---

## Architecture Reference

```
┌─────────────────────────────────────────────────────────┐
│                     Your Computer                        │
│                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Wyoming XTTS │  │    Ollama    │  │  Open WebUI  │  │
│  │ Port: 10200  │  │ Port: 11434  │  │  Port: 3000  │  │
│  └──────┬───────┘  └──────┬───────┘  └──────────────┘  │
│         │                 │                              │
│  ┌──────┴─────────────────┴──────┐                      │
│  │       Wyoming Whisper         │                      │
│  │       Port: 10300             │                      │
│  └──────────────┬────────────────┘                      │
└─────────────────┼───────────────────────────────────────┘
                  │ Local Network
         ┌────────┴──────────────────────────┐
         │     Cloud APIs (optional)          │
         │  Claude · ChatGPT · Gemini         │
         └────────┬──────────────────────────┘
                  │
┌─────────────────┴───────────────────────────────────────┐
│                   Home Assistant                         │
│                                                          │
│  Voice Pipeline:                                         │
│  Wake Word → STT → Conversation Agent → TTS             │
└─────────────────┬───────────────────────────────────────┘
                  │
      ┌───────────┴────────────┐
      │    HA Voice Devices     │
      │  Voice PE · Phone ·     │
      │  Pi Satellite · Echo    │
      └────────────────────────┘
```

---

## Credits

- [Coqui TTS / XTTS v2](https://github.com/coqui-ai/TTS) — voice cloning model
- [wyoming](https://github.com/rhasspy/wyoming) — HA voice protocol
- [xtts-finetune-webui](https://github.com/daswer123/xtts-finetune-webui) — fine-tuning pipeline
- [Ollama](https://ollama.com) — local LLM runtime
- [Open WebUI](https://github.com/open-webui/open-webui) — local chat interface
- [Piper TTS](https://github.com/rhasspy/piper) — fast local TTS
- [Home Assistant](https://www.home-assistant.io)

Built by [@kevMR25](https://github.com/kevMR25)

---

## License

MIT
