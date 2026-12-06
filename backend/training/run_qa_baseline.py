import argparse
import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path

import torch

from backend.model.language_model import PrepZioLanguageModel
from backend.model.model_config import ModelConfig
from backend.tokenizer.tokenizer import BPETokenizer
from backend.training.dataset_loader import create_dataloader
from backend.training.trainer import Trainer


ROOT = Path(__file__).resolve().parents[2]
SPLIT_DIR = ROOT / "backend" / "data" / "training" / "approved_qa_splits"
BASELINE_DIR = ROOT / "backend" / "checkpoints"
TOKENIZER_PATH = ROOT / "backend" / "data" / "processed" / "tokenizer.json"


@torch.no_grad()
def evaluate_loss(model, loader, device):
    model.eval()
    total_loss = 0.0
    batches = 0
    for input_ids, targets in loader:
        result = model(
            input_ids.to(device),
            targets.to(device),
        )
        total_loss += result["loss"].item()
        batches += 1
    if not batches:
        raise RuntimeError("Evaluation loader has no batches.")
    return total_loss / batches


def main():
    parser = argparse.ArgumentParser(
        description="Run a small instruction-only QA baseline from scratch."
    )
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=20261206)
    parser.add_argument(
        "--split-dir",
        type=Path,
        default=SPLIT_DIR,
        help="Directory containing train.txt, validation.txt, and test.txt.",
    )
    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1 or args.block_size < 2:
        raise ValueError("epochs/batch-size must be positive and block-size >= 2.")

    split_dir = args.split_dir
    if not split_dir.is_absolute():
        split_dir = ROOT / split_dir
    split_paths = {
        name: split_dir / f"{name}.txt"
        for name in ("train", "validation", "test")
    }
    missing = [str(path) for path in split_paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Approved QA splits are missing; run "
            "backend/training/prepare_approved_qa_splits.py first: "
            + ", ".join(missing)
        )

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    checkpoint_dir = BASELINE_DIR / f"qa_baseline_{run_id}"
    if checkpoint_dir.exists():
        raise FileExistsError(f"Refusing to overwrite {checkpoint_dir}")
    checkpoint_dir.mkdir(parents=True)

    torch.manual_seed(args.seed)
    tokenizer = BPETokenizer(TOKENIZER_PATH)
    config = ModelConfig(
        vocab_size=tokenizer.vocab_size,
        max_seq_len=args.block_size,
        d_model=64,
        num_heads=4,
        num_layers=2,
        d_ff=128,
        dropout=0.1,
    )
    loaders = {
        name: create_dataloader(
            path,
            tokenizer,
            batch_size=args.batch_size,
            block_size=args.block_size,
            shuffle=(name == "train"),
        )
        for name, path in split_paths.items()
    }
    model = PrepZioLanguageModel(config)
    trainer = Trainer(
        model=model,
        train_loader=loaders["train"],
        val_loader=loaders["validation"],
        learning_rate=args.learning_rate,
        checkpoint_dir=checkpoint_dir,
    )
    history = trainer.fit(epochs=args.epochs)
    test_loss = evaluate_loss(trainer.model, loaders["test"], trainer.device)

    checkpoint_path = checkpoint_dir / "best_model.pt"
    if not checkpoint_path.is_file():
        raise RuntimeError(
            "Training completed without a best checkpoint; validation loss "
            "was unavailable."
        )
    shutil.copy2(TOKENIZER_PATH, checkpoint_dir / "tokenizer.json")
    metadata = {
        "run_id": run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "training_mode": "from_scratch_instruction_only",
        "source_data": str(split_dir.relative_to(ROOT)),
        "pretraining_text_mixed": False,
        "tokenizer": "tokenizer.json",
        "model_config": config.__dict__,
        "training_config": {
            "epochs": args.epochs,
            "batch_size": args.batch_size,
            "block_size": args.block_size,
            "learning_rate": args.learning_rate,
            "seed": args.seed,
            "device": str(trainer.device),
        },
        "train_history": history,
        "test_loss": test_loss,
        "test_perplexity": math.exp(test_loss),
        "checkpoint": checkpoint_path.name,
    }
    (checkpoint_dir / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(metadata, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
