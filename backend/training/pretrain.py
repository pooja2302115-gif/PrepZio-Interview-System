import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import torch

from backend.model.language_model import PrepZioLanguageModel
from backend.model.model_config import ModelConfig
from backend.tokenizer.tokenizer import BPETokenizer
from backend.tokenizer.train_tokenizer import train_tokenizer
from backend.training.dataset_loader import create_dataloader
from backend.training.trainer import Trainer


ROOT = Path(__file__).resolve().parents[2]
SPLIT_DIR = ROOT / "backend" / "data" / "processed" / "training_splits"
CHECKPOINT_ROOT = ROOT / "backend" / "checkpoints"
DEFAULT_MODEL_CONFIG = {
    "d_model": 64,
    "num_heads": 4,
    "num_layers": 2,
    "d_ff": 128,
    "dropout": 0.1,
}


def new_checkpoint_dir():
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return CHECKPOINT_ROOT / f"pretraining_{timestamp}"


def latest_pretraining_dir():
    candidates = sorted(
        path for path in CHECKPOINT_ROOT.glob("pretraining_*")
        if (path / "latest_model.pt").is_file()
    )
    if not candidates:
        raise FileNotFoundError(
            f"No resumable pretraining run was found under {CHECKPOINT_ROOT}."
        )
    return max(candidates, key=lambda path: (path / "latest_model.pt").stat().st_mtime)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Pretrain PrepZio's local decoder-only model on processed subject "
            "Q&A and source-linked PDF corpus chunks."
        )
    )
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--checkpoint-dir", type=Path)
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume model and optimizer state from this run's latest_model.pt.",
    )
    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1 or args.block_size < 2:
        raise ValueError("epochs and batch-size must be positive; block-size must be at least 2.")
    if args.block_size > 512:
        raise ValueError("block-size cannot exceed 512.")

    manifest_path = ROOT / "backend" / "data" / "processed" / "training_data_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(
            "Processed subject splits are missing. Run "
            "backend/training/prepare_subject_datasets.py and "
            "backend/training/prepare_training_data.py first."
        )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    train_file = SPLIT_DIR / "pretraining_train.txt"
    validation_file = SPLIT_DIR / "pretraining_validation.txt"
    if not train_file.is_file() or not validation_file.is_file():
        raise FileNotFoundError(
            "Training or validation text is missing from processed subject splits."
        )

    checkpoint_dir = args.checkpoint_dir
    if checkpoint_dir is not None and not checkpoint_dir.is_absolute():
        checkpoint_dir = ROOT / checkpoint_dir
    if args.resume:
        checkpoint_dir = checkpoint_dir or latest_pretraining_dir()
        if not (checkpoint_dir / "latest_model.pt").is_file():
            raise FileNotFoundError(
                f"Cannot resume without {checkpoint_dir / 'latest_model.pt'}"
            )
    else:
        checkpoint_dir = checkpoint_dir or new_checkpoint_dir()
        if checkpoint_dir.exists():
            raise FileExistsError(
                f"Refusing to overwrite an existing checkpoint directory: {checkpoint_dir}"
            )
        checkpoint_dir.mkdir(parents=True)

    tokenizer_path = checkpoint_dir / "tokenizer.json"
    if args.resume:
        if not tokenizer_path.is_file():
            raise FileNotFoundError(
                f"Cannot resume without the run tokenizer: {tokenizer_path}"
            )
        checkpoint = torch.load(
            checkpoint_dir / "latest_model.pt",
            map_location="cpu",
            weights_only=False,
        )
        if not checkpoint.get("model_config"):
            raise ValueError("Latest checkpoint has no model_config.")
        config = ModelConfig(**checkpoint["model_config"])
        if config.max_seq_len != args.block_size:
            raise ValueError(
                f"Resume block-size {args.block_size} does not match checkpoint "
                f"max_seq_len {config.max_seq_len}."
            )
    else:
        train_tokenizer(
            training_file=train_file,
            tokenizer_path=tokenizer_path,
            include_subject_corpora=False,
        )
        tokenizer = BPETokenizer(tokenizer_path)
        config = ModelConfig(
            vocab_size=tokenizer.vocab_size,
            max_seq_len=args.block_size,
            **DEFAULT_MODEL_CONFIG,
        )

    tokenizer = BPETokenizer(tokenizer_path)
    if config.vocab_size != tokenizer.vocab_size:
        raise ValueError("Checkpoint model vocabulary does not match its saved tokenizer.")

    torch.set_num_threads(max(1, min(4, os.cpu_count() or 1)))
    loaders = {
        "train": create_dataloader(
            train_file,
            tokenizer,
            batch_size=args.batch_size,
            block_size=args.block_size,
            shuffle=True,
        ),
        "validation": create_dataloader(
            validation_file,
            tokenizer,
            batch_size=args.batch_size,
            block_size=args.block_size,
            shuffle=False,
        ),
    }

    model = PrepZioLanguageModel(config)
    trainer = Trainer(
        model=model,
        train_loader=loaders["train"],
        val_loader=loaders["validation"],
        learning_rate=args.learning_rate,
        checkpoint_dir=checkpoint_dir,
    )
    if args.resume:
        trainer.load_checkpoint(checkpoint_dir / "latest_model.pt")

    training_config = {
        "training_mode": "subject_dataset_pretraining",
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "block_size": args.block_size,
        "learning_rate": args.learning_rate,
        "model_config": config.__dict__,
        "device": str(trainer.device),
        "train_records": manifest["splits"]["train"]["pretraining_records"],
        "validation_records": manifest["splits"]["validation"]["pretraining_records"],
        "data_manifest": str(manifest_path.relative_to(ROOT)),
        "resumed": args.resume,
    }
    (checkpoint_dir / "training_config.json").write_text(
        json.dumps(training_config, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Model parameters: {sum(parameter.numel() for parameter in model.parameters()):,}")
    history = trainer.fit(epochs=args.epochs)
    if not (checkpoint_dir / "best_model.pt").is_file():
        raise RuntimeError("Training completed without a best validation checkpoint.")

    run_metadata = {
        **training_config,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "history": history,
        "best_validation_loss": (
            trainer.best_val_loss
            if trainer.best_val_loss != float("inf") else None
        ),
        "checkpoint_files": [
            "best_model.pt",
            "latest_model.pt",
            "tokenizer.json",
            "training_config.json",
        ],
    }
    (checkpoint_dir / "run_metadata.json").write_text(
        json.dumps(run_metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "checkpoint_dir": str(checkpoint_dir),
        "best_checkpoint": str(checkpoint_dir / "best_model.pt"),
        "tokenizer": str(tokenizer_path),
        "history": history,
        "device": str(trainer.device),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
