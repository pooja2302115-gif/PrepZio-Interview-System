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
        self.start_epoch = 0
        self.best_val_loss = float("inf")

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
                self.grad_clip,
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
                "best_val_loss": self.best_val_loss,
                "model_config": self.model.config.__dict__.copy(),
            },
            path,
        )

        print(f"Checkpoint saved: {path}")

    def load_checkpoint(self, checkpoint_path, load_optimizer=True):
        checkpoint_path = Path(checkpoint_path)
        if not checkpoint_path.is_file():
            raise FileNotFoundError(f"Checkpoint not found: {checkpoint_path}")
        checkpoint = torch.load(
            checkpoint_path,
            map_location=self.device,
            weights_only=False,
        )
        saved_config = checkpoint.get("model_config")
        if saved_config != self.model.config.__dict__:
            raise ValueError(
                f"Checkpoint model configuration does not match: {checkpoint_path}"
            )
        self.model.load_state_dict(checkpoint["model_state_dict"])
        if load_optimizer and checkpoint.get("optimizer_state_dict"):
            self.optimizer.load_state_dict(checkpoint["optimizer_state_dict"])
        self.start_epoch = int(checkpoint.get("epoch", 0))
        self.best_val_loss = float(
            checkpoint.get("best_val_loss")
            if checkpoint.get("best_val_loss") is not None
            else checkpoint.get("val_loss")
            if checkpoint.get("val_loss") is not None
            else float("inf")
        )
        print(
            f"Resumed checkpoint at epoch {self.start_epoch}: "
            f"{checkpoint_path}"
        )
        return checkpoint

    def fit(self, epochs=5, save_every_epoch=True):
        history = []
        best_epoch = None

        print(f"Training device: {self.device}")

        for epoch in range(self.start_epoch + 1, epochs + 1):
            train_loss = self.train_epoch()
            val_loss = self.evaluate()

            record = {
                "epoch": epoch,
                "train_loss": train_loss,
                "val_loss": val_loss,
            }
            history.append(record)

            if val_loss is not None:
                print(
                    f"Epoch {epoch}/{epochs} | "
                    f"Train loss: {train_loss:.4f} | "
                    f"Validation loss: {val_loss:.4f}"
                )
            else:
                print(
                    f"Epoch {epoch}/{epochs} | "
                    f"Train loss: {train_loss:.4f} | "
                    "Validation loss: unavailable"
                )

            improved = val_loss is not None and val_loss < self.best_val_loss
            if improved:
                self.best_val_loss = val_loss
                best_epoch = epoch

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

            if improved:
                self.save_checkpoint(
                    epoch,
                    train_loss,
                    val_loss,
                    "best_model.pt",
                )

                print(
                    f"New best model: epoch {epoch}, "
                    f"validation loss {self.best_val_loss:.4f}"
                )

        if best_epoch is None:
            print(
                "WARNING: No best_model.pt was saved because "
                "validation loss was unavailable."
            )
        else:
            print(
                f"Best checkpoint: epoch {best_epoch}, "
                f"validation loss {self.best_val_loss:.4f}"
            )

        return history
