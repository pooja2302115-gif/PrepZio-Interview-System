
from pathlib import Path

import torch
from torch.utils.data import Dataset, DataLoader


class TokenBlockDataset(Dataset):
    """
    Creates fixed-length next-token prediction examples.

    For a block size of 4:
    tokens: [10, 20, 30, 40, 50]
    input:  [10, 20, 30, 40]
    target: [20, 30, 40, 50]
    """

    def __init__(self, file_path, tokenizer, block_size=512):
        self.file_path = Path(file_path)
        self.tokenizer = tokenizer
        self.block_size = block_size

        if not self.file_path.exists():
            raise FileNotFoundError(
                f"Dataset file not found: {self.file_path}"
            )

        if block_size < 2:
            raise ValueError("block_size must be at least 2")

        text = self.file_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        if not text.strip():
            raise ValueError(f"Dataset is empty: {self.file_path}")

        # Add EOS between documents so the model learns boundaries.
        documents = [
            document.strip()
            for document in text.split("\n\n")
            if document.strip()
        ]
        all_ids = []
        for ids in tokenizer.encode_batch(documents):
            if ids:
                all_ids.extend(ids)
                all_ids.append(tokenizer.eos_token_id)

        self.tokens = torch.tensor(all_ids, dtype=torch.long)

        self.num_examples = (
            max(0, (len(self.tokens) - 1) // block_size)
        )

        if self.num_examples == 0:
            raise ValueError(
                "Not enough tokens for one training block. "
                "Add more data or reduce block_size."
            )

    def __len__(self):
        return self.num_examples

    def __getitem__(self, index):
        start = index * self.block_size
        end = start + self.block_size + 1

        chunk = self.tokens[start:end]

        input_ids = chunk[:-1]
        targets = chunk[1:]

        return input_ids, targets


def create_dataloader(
    file_path,
    tokenizer,
    batch_size=2,
    block_size=128,
    shuffle=True,
    num_workers=0,
):
    dataset = TokenBlockDataset(
        file_path=file_path,
        tokenizer=tokenizer,
        block_size=block_size,
    )

    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=num_workers,
        pin_memory=False,
        drop_last=False,
    )

    print(f"Dataset: {file_path}")
    print(f"Training examples: {len(dataset)}")
    print(f"Batch size: {batch_size}")
    print(f"Block size: {block_size}")

    return loader
