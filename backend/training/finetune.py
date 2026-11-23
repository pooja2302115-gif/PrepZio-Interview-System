
import argparse
from pathlib import Path

from backend.model.model_config import ModelConfig
from backend.model.language_model import PrepZioLanguageModel
from backend.tokenizer.tokenizer import BPETokenizer
from backend.training.dataset_loader import create_dataloader
from backend.training.trainer import Trainer


ROOT = Path(__file__).resolve().parents[2]
INSTRUCTION_DIR = ROOT / "backend" / "data" / "instruction"


def main():
    parser = argparse.ArgumentParser(
        description="PrepZio instruction fine-tuning"
    )

    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument(
        "--checkpoint",
        type=str,
        default="checkpoints/best_model.pt",
    )

    args = parser.parse_args()

    train_file = INSTRUCTION_DIR / "train.txt"
    val_file = INSTRUCTION_DIR / "validation.txt"

    if not train_file.exists() or not val_file.exists():
        raise FileNotFoundError(
            "Instruction files are missing. "
            "Create train.txt and validation.txt inside "
            "backend/data/instruction/ before fine-tuning."
        )

    tokenizer = BPETokenizer()

    config = ModelConfig(
        vocab_size=tokenizer.vocab_size,
        max_seq_len=args.block_size,
    )

    model = PrepZioLanguageModel(config)

    checkpoint_path = ROOT / args.checkpoint

    if not checkpoint_path.exists():
        raise FileNotFoundError(
            f"Pretrained checkpoint not found: {checkpoint_path}"
        )

    import torch

    checkpoint = torch.load(
        checkpoint_path,
        map_location="cpu",
        weights_only=False,
    )

    saved_config = checkpoint.get("model_config", {})

    if saved_config.get("vocab_size") != tokenizer.vocab_size:
        raise ValueError(
            "Checkpoint vocabulary size does not match the tokenizer."
        )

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

    trainer = Trainer(
        model=model,
        train_loader=train_loader,
        val_loader=val_loader,
        learning_rate=args.learning_rate,
    )

    trainer.fit(epochs=args.epochs)


if __name__ == "__main__":
    main()
