import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import torch

from backend.model.language_model import PrepZioLanguageModel
from backend.model.model_config import ModelConfig
from backend.tokenizer.tokenizer import BPETokenizer
from backend.training.dataset_loader import create_dataloader
from backend.training.trainer import Trainer


ROOT = Path(__file__).resolve().parents[2]
INSTRUCTION_DIR = ROOT / "backend" / "data" / "instruction" / "prepared"
CHECKPOINT_ROOT = ROOT / "backend" / "checkpoints"


def latest_pretraining_checkpoint():
    candidates = sorted(
        CHECKPOINT_ROOT.glob("pretraining_*/best_model.pt"),
        key=lambda path: path.stat().st_mtime,
    )
    if not candidates:
        raise FileNotFoundError(
            f"No pretraining checkpoint is available under {CHECKPOINT_ROOT}."
        )
    return candidates[-1]


def main():
    parser = argparse.ArgumentParser(description="Fine-tune PrepZio on prepared instructions.")
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1 or args.block_size < 2:
        raise ValueError("epochs and batch-size must be positive; block-size must be at least 2.")
    torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
    train_file = INSTRUCTION_DIR / "train.txt"
    val_file = INSTRUCTION_DIR / "validation.txt"
    manifest_path = INSTRUCTION_DIR / "manifest.json"
    for path in (train_file, val_file, manifest_path):
        if not path.is_file():
            raise FileNotFoundError(f"Prepared instruction data is missing: {path}")

    checkpoint_path = args.checkpoint or latest_pretraining_checkpoint()
    if not checkpoint_path.is_absolute():
        checkpoint_path = ROOT / checkpoint_path
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"Pretrained checkpoint not found: {checkpoint_path}")
    base_dir = checkpoint_path.parent
    tokenizer_path = base_dir / "tokenizer.json"
    if not tokenizer_path.is_file():
        raise FileNotFoundError(f"Pretrained tokenizer not found: {tokenizer_path}")

    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=False,
    )
    saved_config = checkpoint.get("model_config")
    if not saved_config:
        raise ValueError("Pretrained checkpoint does not contain model_config.")
    config = ModelConfig(**saved_config)
    if args.block_size > config.max_seq_len:
        raise ValueError(
            f"Requested block size {args.block_size} exceeds checkpoint "
            f"max_seq_len {config.max_seq_len}."
        )

    tokenizer = BPETokenizer(tokenizer_path)
    if config.vocab_size != tokenizer.vocab_size:
        raise ValueError("Checkpoint vocabulary does not match its saved tokenizer.")
    model = PrepZioLanguageModel(config)
    model.load_state_dict(checkpoint["model_state_dict"])

    train_loader = create_dataloader(
        train_file,
        tokenizer,
        batch_size=args.batch_size,
        block_size=args.block_size,
        shuffle=True,
    )
    val_loader = create_dataloader(
        val_file,
        tokenizer,
        batch_size=args.batch_size,
        block_size=args.block_size,
        shuffle=False,
    )

    output_dir = args.output_dir
    if output_dir is None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output_dir = CHECKPOINT_ROOT / f"instruction_finetune_{timestamp}"
    elif not output_dir.is_absolute():
        output_dir = ROOT / output_dir
    if output_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing checkpoint directory: {output_dir}")
    output_dir.mkdir(parents=True)
    saved_tokenizer_path = output_dir / "tokenizer.json"
    saved_tokenizer_path.write_bytes(tokenizer_path.read_bytes())

    trainer = Trainer(
        model=model,
        train_loader=train_loader,
        val_loader=val_loader,
        learning_rate=args.learning_rate,
        checkpoint_dir=output_dir,
    )
    history = trainer.fit(epochs=args.epochs)
    if not (output_dir / "best_model.pt").is_file():
        raise RuntimeError("Instruction fine-tuning completed without a best checkpoint.")

    instruction_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    training_config = {
        "training_mode": "weakly_derived_instruction_finetuning",
        "base_checkpoint": str(checkpoint_path.relative_to(ROOT)),
        "instruction_data_manifest": str(manifest_path.relative_to(ROOT)),
        "task_coverage": instruction_manifest["task_coverage"],
        "limitations": instruction_manifest["limitations"],
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "block_size": args.block_size,
        "learning_rate": args.learning_rate,
        "model_config": config.__dict__,
        "device": str(trainer.device),
        "history": history,
        "best_validation_loss": (
            trainer.best_val_loss
            if trainer.best_val_loss != float("inf") else None
        ),
    }
    for filename in ("training_config.json", "run_metadata.json"):
        (output_dir / filename).write_text(
            json.dumps(training_config, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    print(json.dumps({
        "checkpoint_dir": str(output_dir),
        "best_checkpoint": str(output_dir / "best_model.pt"),
        "tokenizer": str(saved_tokenizer_path),
        "history": history,
        "task_coverage": instruction_manifest["task_coverage"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
