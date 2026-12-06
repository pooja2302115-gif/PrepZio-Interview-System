
import json
from pathlib import Path

from tokenizers import Tokenizer, models, trainers
from tokenizers import pre_tokenizers, decoders

ROOT = Path(__file__).resolve().parents[2]

PROCESSED_DIR = ROOT / "backend" / "data" / "processed"
SUBJECT_DIR = PROCESSED_DIR / "subjects"

TOKENIZER_PATH = PROCESSED_DIR / "tokenizer.json"
CORPUS_PATH = PROCESSED_DIR / "tokenizer_corpus.txt"

VOCAB_SIZE = 8000

SPECIAL_TOKENS = [
    "[PAD]",
    "[UNK]",
    "[BOS]",
    "[EOS]",
    "[USER]",
    "[ASSISTANT]",
    "[SYSTEM]",
]


def prepare_tokenizer_corpus(
    training_file=None,
    corpus_path=None,
    include_subject_corpora=True,
):
    training_file = Path(training_file or PROCESSED_DIR / "pretraining_train.txt")
    corpus_path = Path(corpus_path or CORPUS_PATH)

    if not training_file.exists():
        raise FileNotFoundError(
            f"Training file not found: {training_file}"
        )

    corpus_lines = []

    # Include original Q&A training data.
    with training_file.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                corpus_lines.append(line.strip())

    # Include all processed subject corpora.
    subject_files = (
        sorted(SUBJECT_DIR.glob("*_corpus.jsonl"))
        if include_subject_corpora else []
    )

    total_chunks = 0

    for path in subject_files:
        with path.open(encoding="utf-8") as f:
            for line_number, line in enumerate(f, 1):
                if not line.strip():
                    continue

                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        f"Invalid JSON in {path}, line {line_number}"
                    ) from exc

                text = record.get("text", "").strip()

                if text:
                    corpus_lines.append(text)
                    total_chunks += 1

    if not corpus_lines:
        raise ValueError(f"No training text was found in {training_file}.")
    corpus_path.parent.mkdir(parents=True, exist_ok=True)

    with corpus_path.open("w", encoding="utf-8") as f:
        f.write("\n\n".join(corpus_lines))

    print("Tokenizer corpus prepared.")
    print(f"Subject files: {len(subject_files)}")
    print(f"Subject chunks: {total_chunks}")
    print(f"Original training lines: {len(corpus_lines) - total_chunks}")
    print(f"Combined text entries: {len(corpus_lines)}")
    print(f"Corpus saved: {corpus_path}")

    return corpus_path, len(subject_files), total_chunks


def train_tokenizer(
    training_file=None,
    tokenizer_path=None,
    include_subject_corpora=True,
):
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    tokenizer_path = Path(tokenizer_path or TOKENIZER_PATH)
    corpus_path = (
        PROCESSED_DIR / f"{tokenizer_path.stem}_corpus.txt"
        if tokenizer_path != TOKENIZER_PATH
        else CORPUS_PATH
    )
    corpus_file, subject_file_count, total_chunks = (
        prepare_tokenizer_corpus(
            training_file,
            corpus_path,
            include_subject_corpora=include_subject_corpora,
        )
    )

    tokenizer = Tokenizer(
        models.BPE(unk_token="[UNK]")
    )

    tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(
        add_prefix_space=False
    )

    tokenizer.decoder = decoders.ByteLevel()

    trainer = trainers.BpeTrainer(
        vocab_size=VOCAB_SIZE,
        min_frequency=2,
        special_tokens=SPECIAL_TOKENS,
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        show_progress=True,
    )

    tokenizer.train(
        files=[str(corpus_file)],
        trainer=trainer,
    )

    tokenizer_path.parent.mkdir(parents=True, exist_ok=True)
    tokenizer.save(str(tokenizer_path))

    print("\n========== TOKENIZER RESULTS ==========")
    print(f"Subject files used: {subject_file_count}")
    print(f"Subject chunks used: {total_chunks}")
    print(f"Vocabulary size: {tokenizer.get_vocab_size()}")
    print(f"Saved tokenizer: {tokenizer_path}")

    return tokenizer_path


if __name__ == "__main__":
    train_tokenizer()
