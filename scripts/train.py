#!/usr/bin/env python3
"""
train.py — Fine-tune XTTS v2 on a prepared voice dataset.

MUST be run with if __name__ == '__main__' guard (this file) — macOS uses
spawn for multiprocessing and will crash with RuntimeError otherwise.

Run with:
    # macOS Apple Silicon:
    PYTORCH_ENABLE_MPS_FALLBACK=1 python3 scripts/train.py --voice_name myvoice

    # Linux / Windows:
    python3 scripts/train.py --voice_name myvoice

After training completes, deploy the fine-tuned model:
    CHECKPOINT_DIR=$(find ../xtts-finetune-webui/run/training -name "best_model.pth" -printf "%h\\n" | head -1)

    mkdir -p voices/myvoice/model
    cp "$CHECKPOINT_DIR/best_model.pth" voices/myvoice/model/model.pth

    # IMPORTANT: Copy config from BASE MODEL CACHE, not the trainer run config.
    # The trainer produces a training config with different keys — it will NOT work.
    # macOS cache location:
    BASE_CACHE=~/Library/Application\ Support/tts/tts_models--multilingual--multi-dataset--xtts_v2
    cp "$BASE_CACHE/config.json" voices/myvoice/model/
    cp "$BASE_CACHE/vocab.json"  voices/myvoice/model/

    # Linux cache location:
    # BASE_CACHE=~/.local/share/tts/tts_models--multilingual--multi-dataset--xtts_v2

Then restart server.py — it auto-detects fine-tuned models on first synthesis request.
"""

import argparse
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Fine-tune XTTS v2")
    parser.add_argument("--voice_name",   required=True,       help="Voice name (must match prep_dataset output folder)")
    parser.add_argument("--training_dir", default=None,         help="Path to prepared dataset (default: ./run/training/<voice_name>)")
    parser.add_argument("--output_dir",   default=".",          help="Base output directory (default: current dir)")
    parser.add_argument("--epochs",       type=int, default=6,  help="Training epochs (default: 6, try 10-12 for better quality)")
    parser.add_argument("--batch_size",   type=int, default=2,  help="Batch size (default: 2, safe for CPU/low VRAM)")
    parser.add_argument("--grad_acumm",   type=int, default=1,  help="Gradient accumulation steps (default: 1)")
    parser.add_argument("--base_version", default="v2.0.3",     help="Base XTTS version to fine-tune from (default: v2.0.3)")
    args = parser.parse_args()

    training_dir = (
        Path(args.training_dir) if args.training_dir
        else Path(args.output_dir) / "run/training" / args.voice_name
    )

    if not training_dir.exists():
        print(f"ERROR: Training directory not found: {training_dir}")
        print("Run scripts/prep_dataset.py first.")
        sys.exit(1)

    train_csv = training_dir / "metadata_train.csv"
    eval_csv  = training_dir / "metadata_eval.csv"

    if not train_csv.exists() or not eval_csv.exists():
        print(f"ERROR: metadata_train.csv or metadata_eval.csv not found in {training_dir}")
        print("Run scripts/prep_dataset.py first.")
        sys.exit(1)

    print(f"Starting fine-tuning for voice: {args.voice_name}")
    print(f"Dataset: {training_dir}")
    print(f"Epochs: {args.epochs} | Batch size: {args.batch_size}")
    print(f"Base model version: {args.base_version}")
    print()
    print("Tip: 6 epochs is a good start. Run 10-12 for tighter voice similarity.")
    print()

    # Import inside main() + if __name__ == '__main__' guard below
    # is required on macOS to avoid multiprocessing spawn RuntimeError
    finetune_webui = Path(__file__).parent.parent.parent / "xtts-finetune-webui"
    if not finetune_webui.exists():
        print(f"ERROR: xtts-finetune-webui not found at {finetune_webui}")
        print("Clone it alongside this repo:")
        print("  cd .. && git clone https://github.com/daswer123/xtts-finetune-webui.git")
        sys.exit(1)

    sys.path.insert(0, str(finetune_webui))
    from utils.gpt_train import train_gpt

    train_gpt(
        custom_model="",          # Empty string, not None — avoids os.path.exists(None) crash
        version=args.base_version,
        language="en",
        num_epochs=args.epochs,
        batch_size=args.batch_size,
        grad_acumm=args.grad_acumm,
        train_csv=str(train_csv),
        eval_csv=str(eval_csv),
        output_path=str(Path(args.output_dir).resolve()),
        max_audio_length=255995,
    )

    print()
    print("=" * 60)
    print("Training complete!")
    print()
    run_dir = Path(args.output_dir) / "run/training"
    print("Find your checkpoint:")
    print(f"  find {run_dir} -name 'best_model.pth'")
    print()
    print("Deploy to server (macOS):")
    print(f"  CHECKPOINT_DIR=$(dirname $(find {run_dir} -name 'best_model.pth' | head -1))")
    print(f"  mkdir -p voices/{args.voice_name}/model")
    print(f"  cp \"$CHECKPOINT_DIR/best_model.pth\" voices/{args.voice_name}/model/model.pth")
    print(f"  BASE=~/Library/Application\\ Support/tts/tts_models--multilingual--multi-dataset--xtts_v2")
    print(f"  cp \"$BASE/config.json\" voices/{args.voice_name}/model/")
    print(f"  cp \"$BASE/vocab.json\"  voices/{args.voice_name}/model/")
    print()
    print("IMPORTANT: Use config.json from the BASE MODEL CACHE, not the trainer run folder.")
    print("The trainer produces a training run config with different keys — it will not work.")
    print()
    print("Then restart server.py — fine-tuned model loads automatically on first request.")


if __name__ == "__main__":
    main()
