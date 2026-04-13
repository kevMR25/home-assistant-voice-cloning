#!/usr/bin/env python3
"""
prep_dataset.py — Prepare a voice dataset for XTTS fine-tuning.

Converts your WAV clips + metadata.csv into the train/eval split
expected by xtts-finetune-webui, bypassing Whisper transcription
since you already have transcripts.

Usage:
    python3 scripts/prep_dataset.py \
        --wavs_dir voices/myvoice \
        --metadata /path/to/metadata.csv \
        --voice_name myvoice \
        --output_dir ./run/training

metadata.csv format (pipe-separated, NO header row):
    filename|transcript text here
    david_0001|As I write this I am 94.
    david_0002|I have had the most extraordinary life.

The filename column must match WAV filenames WITHOUT the .wav extension.
WAV files must already be converted to 22050 Hz mono before running this.
"""

import argparse
import shutil
import pandas as pd
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Prepare XTTS fine-tuning dataset")
    parser.add_argument("--wavs_dir",   required=True, help="Folder containing 22050Hz mono WAV clips")
    parser.add_argument("--metadata",   required=True, help="Path to metadata.csv (filename|transcript, no header)")
    parser.add_argument("--voice_name", required=True, help="Name for this voice (used as output folder name)")
    parser.add_argument("--output_dir", default="./run/training", help="Base output directory (default: ./run/training)")
    parser.add_argument("--eval_pct",   type=float, default=0.15, help="Fraction for eval set (default: 0.15)")
    parser.add_argument("--language",   default="en", help="Language code (default: en)")
    parser.add_argument("--speaker",    default=None, help="Speaker name in metadata (default: same as voice_name)")
    args = parser.parse_args()

    wavs_dir = Path(args.wavs_dir)
    out_dir  = Path(args.output_dir) / args.voice_name
    out_wavs = out_dir / "wavs"
    speaker  = args.speaker or args.voice_name

    out_dir.mkdir(parents=True, exist_ok=True)
    out_wavs.mkdir(parents=True, exist_ok=True)

    # Write lang.txt — required by gpt_train.py
    (out_dir / "lang.txt").write_text(args.language + "\n")
    print(f"Language: {args.language}")

    # Load metadata — pipe-separated, no header
    df = pd.read_csv(args.metadata, sep="|", header=None, names=["filename", "text"])
    print(f"Loaded {len(df)} entries from metadata")

    # Filter to WAVs that actually exist
    valid = []
    missing = 0
    for _, row in df.iterrows():
        wav = wavs_dir / f"{row['filename']}.wav"
        if wav.exists():
            valid.append(row)
        else:
            missing += 1

    if missing:
        print(f"Warning: {missing} WAV files referenced in metadata not found — skipping")
    if not valid:
        print("ERROR: No valid clips found. Check --wavs_dir and metadata filenames.")
        return

    df_valid = pd.DataFrame(valid).reset_index(drop=True)
    print(f"Valid clips: {len(df_valid)}")

    # Copy WAVs into output structure
    print("Copying WAV files...")
    for _, row in df_valid.iterrows():
        src = wavs_dir / f"{row['filename']}.wav"
        dst = out_wavs / f"{row['filename']}.wav"
        shutil.copy2(src, dst)

    # Build formatted dataframe matching gpt_train.py expectations
    df_valid = df_valid.copy()
    df_valid["audio_file"]   = df_valid["filename"].apply(lambda x: f"wavs/{x}.wav")
    df_valid["speaker_name"] = speaker
    df_out = df_valid[["audio_file", "text", "speaker_name"]]

    # Shuffle and split
    df_shuffled = df_out.sample(frac=1, random_state=42).reset_index(drop=True)
    n_eval  = max(1, int(len(df_shuffled) * args.eval_pct))
    df_eval  = df_shuffled[:n_eval]
    df_train = df_shuffled[n_eval:]

    print(f"Train: {len(df_train)} | Eval: {len(df_eval)}")

    df_train.sort_values("audio_file").to_csv(out_dir / "metadata_train.csv", sep="|", index=False)
    df_eval.sort_values("audio_file").to_csv(out_dir  / "metadata_eval.csv",  sep="|", index=False)

    print(f"\nDataset ready at: {out_dir}")
    print(f"\nNext — run fine-tuning:")
    print(f"  # macOS Apple Silicon:")
    print(f"  PYTORCH_ENABLE_MPS_FALLBACK=1 python3 scripts/train.py --voice_name {args.voice_name}")
    print(f"  # Linux / Windows:")
    print(f"  python3 scripts/train.py --voice_name {args.voice_name}")


if __name__ == "__main__":
    main()
