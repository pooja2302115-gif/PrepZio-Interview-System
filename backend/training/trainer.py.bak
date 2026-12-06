
from pathlib import Path

import torch
import torch.nn as nn


class Trainer:
    def __init__(
        self,
        model,
        train_loader,
        val_loader,
        learning_rate=3e-4,
        weight_decay=0.01,
        grad_clip=1.0,
        device=None,
        checkpoint_dir=None,
    ):
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )

        self.model = model.to(self.device)
        self.train_loader = train_loader
        self.val_loader = val_loader

        self.optimizer = torch.optim.AdamW(
            self.model.parameters(),
            lr=learning_rate,
            weight_decay=weight_decay,
        )

        self.grad_clip = grad_clip

        root = Path(__file__).resolve().parents[2]
        self.checkpoint_dir = Path(
            checkpoint_dir or root / "checkpoints"
        )
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

    def train_epoch(self):
        self.model.train()
        total_loss = 0.0
        batches = 0

        for input_ids, targets in self.train_loader:
            input_ids = input_ids.to(self.device)
            targets = targets.to(self.device)

            self.optimizer.zero_grad(set_to_none=True)

            result = self.model(input_ids, targets)
            loss = result["loss"]

            if loss is None or not torch.isfinite(loss):
                raise RuntimeError("Invalid training loss detected.")

            loss.backward()

            nn.utils.clip_grad_norm_(
                self.model.parameters(),
                self.grad_clip
            )

            self.optimizer.step()

            total_loss += loss.item()
            batches += 1

        if batches == 0:
            raise RuntimeError("Training loader has no batches.")

        return total_loss / batches

    @torch.no_grad()
    def evaluate(self):
        self.model.eval()
        total_loss = 0.0
        batches = 0

        for input_ids, targets in self.val_loader:
            input_ids = input_ids.to(self.device)
            targets = targets.to(self.device)

            result = self.model(input_ids, targets)
            loss = result["loss"]

            if loss is not None and torch.isfinite(loss):
                total_loss += loss.item()
                batches += 1

        if batches == 0:
            return None

        return total_loss / batches

    def save_checkpoint(self, epoch, train_loss, val_loss, filename):
        path = self.checkpoint_dir / filename

        torch.save(
            {
                "epoch": epoch,
                "model_state_dict": self.model.state_dict(),
                "optimizer_state_dict": self.optimizer.state_dict(),
                "train_loss": train_loss,
                "val_loss": val_loss,
                "model_config": self.model.config.__dict__,
            },
            path,
        )

        print(f"Checkpoint saved: {path}")

    def fit(self, epochs=5, save_every_epoch=True):
        history = []

        print(f"Training device: {self.device}")

        for epoch in range(1, epochs + 1):
            train_loss = self.train_epoch()
            val_loss = self.evaluate()

            record = {
                "epoch": epoch,
                "train_loss": train_loss,
                "val_loss": val_loss,
            }
            history.append(record)

            print(
                f"Epoch {epoch}/{epochs} | "
                f"Train loss: {train_loss:.4f} | "
                f"Validation loss: "
                f"{val_loss:.4f}" if val_loss is not None
                else f"Epoch {epoch}/{epochs} | "
                     f"Train loss: {train_loss:.4f} | "
                     "Validation loss: unavailable"
            )

            if save_every_epoch:
                self.save_checkpoint(
                    epoch,
                    train_loss,
                    val_loss,
                    f"epoch_{epoch}.pt",
                )

            self.save_checkpoint(
                epoch,
                train_loss,
                val_loss,
                "latest_model.pt",
            )

        if history:
            best = min(
                history,
                key=lambda item: (
                    item["val_loss"]
                    if item["val_loss"] is not None
                    else float("inf")
                )
            )

            self.save_checkpoint(
                best["epoch"],
                best["train_loss"],
                best["val_loss"],
                "best_model.pt",
            )

        return history
