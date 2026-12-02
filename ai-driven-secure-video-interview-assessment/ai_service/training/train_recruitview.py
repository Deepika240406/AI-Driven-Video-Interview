import argparse
import json
from pathlib import Path
from typing import Any


def load_recruitview_from_huggingface(dataset_name: str = "AI4A-lab/RecruitView", split: str | None = None):
    """Load RecruitView directly from Hugging Face Datasets.

    Usage:
        from datasets import load_dataset
        ds = load_dataset("AI4A-lab/RecruitView")

    The public dataset schema may evolve, so the downstream preparation code uses
    defensive field detection instead of hard-coded column names only.
    """
    try:
        from datasets import load_dataset
    except ImportError as exc:
        raise RuntimeError(
            "Missing dependency: datasets. Install ai_service/requirements.txt or run `pip install datasets`."
        ) from exc

    return load_dataset(dataset_name, split=split) if split else load_dataset(dataset_name)


def flatten_dataset(dataset_obj: Any) -> list[dict[str, Any]]:
    """Normalize DatasetDict/Dataset/list objects into a list of dictionaries."""
    if isinstance(dataset_obj, dict):
        rows: list[dict[str, Any]] = []
        for split_name, split_ds in dataset_obj.items():
            for row in split_ds:
                item = dict(row)
                item["_split"] = split_name
                rows.append(item)
        return rows
    return [dict(row) for row in dataset_obj]


def pick(row: dict[str, Any], candidates: list[str], default: Any = None) -> Any:
    lower_map = {k.lower(): k for k in row.keys()}
    for name in candidates:
        if name in row:
            return row[name]
        key = lower_map.get(name.lower())
        if key:
            return row[key]
    return default


def prepare_recruitview_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map RecruitView rows into the platform's expected multimodal schema.

    Target fields:
    video_path,audio_path,transcript,confidence,speaking_skills,answer_quality,overall_score
    """
    prepared: list[dict[str, Any]] = []
    for row in rows:
        transcript = pick(row, ["transcript", "text", "answer", "response", "utterance"], "")
        confidence = pick(row, ["confidence", "confidence_score", "confident"], 0.0)
        speaking = pick(row, ["speaking_skills", "speaking_skill", "communication", "communication_score"], 0.0)
        quality = pick(row, ["answer_quality", "quality", "content_score", "answer_score"], 0.0)
        overall = pick(row, ["overall_score", "overall", "performance", "performance_score", "label"], None)
        if overall is None:
            vals = [float(v or 0.0) for v in [confidence, speaking, quality]]
            overall = sum(vals) / len(vals) if vals else 0.0
        prepared.append(
            {
                "video_path": pick(row, ["video_path", "video", "video_file", "mp4"], None),
                "audio_path": pick(row, ["audio_path", "audio", "audio_file", "wav"], None),
                "transcript": transcript or "",
                "confidence": float(confidence or 0.0),
                "speaking_skills": float(speaking or 0.0),
                "answer_quality": float(quality or 0.0),
                "overall_score": float(overall or 0.0),
                "raw_keys": sorted(row.keys()),
            }
        )
    return prepared


def train_from_rows(rows: list[dict[str, Any]], output: Path) -> None:
    """Train placeholder artifact from normalized RecruitView rows.

    Production implementation should use a tri-encoder architecture:
    - Video encoder: frame/landmark temporal CNN/Transformer.
    - Audio encoder: log-mel/MFCC + prosody features.
    - Text encoder: Sentence-BERT/Transformer embeddings.
    - Fusion head: multi-task regression heads for confidence, speaking skills,
      answer quality, and overall score.
    """
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "artifact_type": "recruitview_multimodal_placeholder",
        "num_examples": len(rows),
        "target_schema": [
            "video_path",
            "audio_path",
            "transcript",
            "confidence",
            "speaking_skills",
            "answer_quality",
            "overall_score",
        ],
        "note": "Replace placeholder training with PyTorch tri-encoder training before production inference.",
    }
    output.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Saved RecruitView training artifact manifest to {output}")


def train_from_local_metadata(data_root: Path, output: Path) -> None:
    import csv

    metadata = data_root / "metadata.csv"
    if not metadata.exists():
        raise FileNotFoundError(f"Expected local metadata file at {metadata}")
    with metadata.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    train_from_rows(prepare_recruitview_rows(rows), output)


def train_from_huggingface(dataset_name: str, split: str | None, output: Path) -> None:
    ds = load_recruitview_from_huggingface(dataset_name, split)
    rows = prepare_recruitview_rows(flatten_dataset(ds))
    train_from_rows(rows, output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train/export RecruitView multimodal model artifact.")
    source = parser.add_mutually_exclusive_group(required=False)
    source.add_argument("--data-root", type=Path, help="Local RecruitView root containing metadata.csv")
    source.add_argument("--hf-dataset", default="AI4A-lab/RecruitView", help="Hugging Face dataset name")
    parser.add_argument("--split", default=None, help="Optional Hugging Face split, e.g. train")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    if args.data_root:
        train_from_local_metadata(args.data_root, args.output)
    else:
        train_from_huggingface(args.hf_dataset, args.split, args.output)
