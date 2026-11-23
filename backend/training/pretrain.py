
import argparse
from pathlib import Path

import torch

from backend.model.model_config import ModelConfig
from backend.model.language_model import PrepZioLanguageModel
from backend.tokenizer.tokenizer import BPETokenizer
from backend.training.dataset_loader import create_dataloader
from backend.training.trainer import Trainer


ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "backend" / "data" / "processed"


def main():
    parser = argparse.ArgumentParser(
        description="PrepZio language model pretraining"
    )

    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=3e-4)

    args = parser.parse_args()

    if args.epochs < 1 or args.batch_size < 1:
        raise ValueError("Epochs and batch size must be positive.")

    tokenizer = BPETokenizer()

    train_file = PROCESSED_DIR / "pretraining_train.txt"
    val_file = PROCESSED_DIR / "pretraining_validation.txt"

    if not train_file.exists() or not val_file.exists():
        raise FileNotFoundError(
            "Prepared datasets not found. Run prepare_dataset.py first."
        )

    if args.block_size > 512:
        raise ValueError("block-size cannot exceed 512.")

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

    config = ModelConfig(
        vocab_size=tokenizer.vocab_size,
        max_seq_len=args.block_size,
    )

    model = PrepZioLanguageModel(config)

    print(f"Tokenizer vocabulary: {tokenizer.vocab_size}")
    print(f"Model parameters: {sum(p.numel() for p in model.parameters()):,}")

    trainer = Trainer(
        model=model,
        train_loader=train_loader,
        val_loader=val_loader,
        learning_rate=args.learning_rate,
    )

    trainer.fit(epochs=args.epochs)


if __name__ == "__main__":
    main()
