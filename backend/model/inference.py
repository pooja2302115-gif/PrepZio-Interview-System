from pathlib import Path

import torch

from backend.model.model_config import ModelConfig
from backend.model.language_model import PrepZioLanguageModel
from backend.tokenizer.tokenizer import BPETokenizer


ROOT = Path(__file__).resolve().parents[2]


class PrepZioInference:
    def __init__(
        self,
        checkpoint_path=None,
        tokenizer_path=None,
        device=None,
    ):
        self.device = torch.device(
            device or ("cuda" if torch.cuda.is_available() else "cpu")
        )

        self.tokenizer = BPETokenizer(tokenizer_path)

        self.checkpoint_path = Path(
            checkpoint_path or ROOT / "checkpoints" / "best_model.pt"
        )

        if not self.checkpoint_path.exists():
            raise FileNotFoundError(
                f"Model checkpoint not found: {self.checkpoint_path}"
            )

        checkpoint = torch.load(
            self.checkpoint_path,
            map_location=self.device,
            weights_only=False,
        )

        saved_config = checkpoint.get("model_config")

        if not saved_config:
            raise ValueError("Checkpoint does not contain model_config.")

        config = ModelConfig(**saved_config)

        if config.vocab_size != self.tokenizer.vocab_size:
            raise ValueError(
                "Checkpoint vocabulary does not match tokenizer vocabulary."
            )

        self.model = PrepZioLanguageModel(config).to(self.device)
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()

        self.config = config

        print("PrepZio inference engine loaded.")
        print(f"Device: {self.device}")
        print(f"Checkpoint: {self.checkpoint_path}")

    @torch.inference_mode()
    def generate(
        self,
        prompt,
        max_new_tokens=150,
        temperature=0.8,
        top_k=40,
    ):
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        if max_new_tokens < 1:
            raise ValueError("max_new_tokens must be positive.")

        if temperature <= 0:
            raise ValueError("Temperature must be greater than zero.")

        if top_k < 1:
            raise ValueError("top_k must be positive.")

        input_ids = self.tokenizer.encode(prompt)

        if not input_ids:
            raise ValueError("Prompt produced no tokens.")

        input_ids = torch.tensor(
            [input_ids],
            dtype=torch.long,
            device=self.device,
        )

        generated_ids = []

        for _ in range(max_new_tokens):
            context = input_ids[:, -self.config.max_seq_len:]

            output = self.model(context)
            logits = output["logits"][:, -1, :]

            logits = logits / temperature

            k = min(top_k, logits.size(-1))
            values, _ = torch.topk(logits, k)
            threshold = values[:, -1].unsqueeze(-1)

            logits = logits.masked_fill(logits < threshold, float("-inf"))

            probabilities = torch.softmax(logits, dim=-1)

            next_token = torch.multinomial(probabilities, num_samples=1)

            token_id = next_token.item()

            if token_id == self.tokenizer.eos_token_id:
                break

            generated_ids.append(token_id)
            input_ids = torch.cat([input_ids, next_token], dim=1)

        return self.tokenizer.decode(generated_ids)
