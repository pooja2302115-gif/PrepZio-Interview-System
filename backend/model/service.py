import json
from functools import lru_cache
from pathlib import Path

from backend.model.config import settings
from backend.model.inference import PrepZioInference


ROOT = Path(__file__).resolve().parents[2]
CHECKPOINT_ROOT = ROOT / "backend" / "checkpoints"
DEFAULT_TOKENIZER = ROOT / "backend" / "data" / "processed" / "tokenizer.json"


def _configured_checkpoint():
    configured = Path(settings.MODEL_CHECKPOINT)
    if not configured.is_absolute():
        configured = ROOT / configured
    return configured


def find_model_checkpoint():
    configured = _configured_checkpoint()
    if configured.is_file():
        return configured

    candidates = []
    for pattern in (
        "instruction_finetune_*/best_model.pt",
        "pretraining_*/best_model.pt",
        "qa_baseline_*/best_model.pt",
    ):
        candidates.extend(CHECKPOINT_ROOT.glob(pattern))
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def model_checkpoint_info():
    checkpoint_path = find_model_checkpoint()
    if checkpoint_path is None:
        return {
            "available": False,
            "checkpoint": None,
            "training_mode": None,
        }

    metadata_path = checkpoint_path.parent / "run_metadata.json"
    metadata = (
        json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata_path.is_file() else {}
    )
    return {
        "available": True,
        "checkpoint": checkpoint_path,
        "training_mode": metadata.get("training_mode", "custom_checkpoint"),
    }


@lru_cache(maxsize=1)
def get_local_model():
    info = model_checkpoint_info()
    checkpoint_path = info["checkpoint"]
    if checkpoint_path is None:
        raise FileNotFoundError(
            "No PrepZio checkpoint is available. Train the model with "
            "backend/training/pretrain.py first."
        )
    saved_tokenizer = checkpoint_path.parent / "tokenizer.json"
    tokenizer_path = saved_tokenizer if saved_tokenizer.is_file() else DEFAULT_TOKENIZER
    device = None if settings.DEVICE.casefold() == "auto" else settings.DEVICE
    return PrepZioInference(
        checkpoint_path=checkpoint_path,
        tokenizer_path=tokenizer_path,
        device=device,
    )


def generate_text(prompt, max_new_tokens=96):
    if max_new_tokens > settings.MAX_NEW_TOKENS:
        max_new_tokens = settings.MAX_NEW_TOKENS
    return get_local_model().generate(
        prompt,
        max_new_tokens=max_new_tokens,
        temperature=settings.TEMPERATURE,
        top_k=settings.TOP_K,
    ).strip()
