import argparse
import csv
from pathlib import Path
from typing import Any

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GridSearchCV, train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.pipeline import Pipeline
import joblib

from ai_service.pipelines.misuse_features import extract_tabular_behavior_features, extract_visual_behavior_features


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def load_student_suspicious_dataset(data_root: Path | None = None, hf_dataset: str | None = None, split: str | None = None) -> list[dict[str, Any]]:
    """Load the Student Suspicious Behaviour Dataset.

    Supports either:
    - local class folders: data_root/normal/*.jpg and data_root/suspicious/*.jpg
    - local metadata.csv with path,label plus optional tabular behavior metrics
    - Hugging Face dataset identifier supplied by --hf-dataset

    This script intentionally uses only this dataset for supervised behavior-classifier training.
    """
    if hf_dataset:
        from datasets import load_dataset
        ds = load_dataset(hf_dataset, split=split) if split else load_dataset(hf_dataset)
        rows = []
        if isinstance(ds, dict):
            for split_name, part in ds.items():
                for row in part:
                    item = dict(row); item["_split"] = split_name; rows.append(item)
        else:
            rows = [dict(row) for row in ds]
        return rows
    if not data_root:
        raise ValueError("Either --data-root or --hf-dataset is required")
    if data_root.is_file() and data_root.suffix.lower() == ".csv":
        with data_root.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    metadata = data_root / "metadata.csv"
    if metadata.exists():
        with metadata.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            if row.get("path"):
                row["path"] = str((data_root / row["path"]).resolve())
        return rows
    rows = []
    for label_dir in data_root.iterdir():
        if label_dir.is_dir():
            for file in label_dir.rglob("*"):
                if file.suffix.lower() in IMAGE_EXTS:
                    rows.append({"path": str(file), "label": label_dir.name})
    return rows


def row_label(row: dict[str, Any]) -> str:
    for key in ["label", "class", "behavior", "behaviour", "target", "suspicious"]:
        if key in row and row[key] is not None:
            value = row[key]
            if isinstance(value, bool):
                return "suspicious" if value else "normal"
            if isinstance(value, (int, float)):
                return "suspicious" if int(value) == 1 else "normal"
            text = str(value).lower().strip()
            if text in {"1", "true", "suspicious", "cheating", "abnormal"}:
                return "suspicious"
            if text in {"0", "false", "normal", "not_suspicious", "non-suspicious"}:
                return "normal"
            return text
    return "unknown"


def row_path(row: dict[str, Any]) -> str | None:
    for key in ["path", "image_path", "file", "filename"]:
        if row.get(key):
            return str(row[key])
    # Hugging Face Image objects can expose a path.
    image = row.get("image")
    if isinstance(image, dict) and image.get("path"):
        return str(image["path"])
    return None


def build_features(rows: list[dict[str, Any]], feature_mode: str):
    X, y = [], []
    for row in rows:
        label = row_label(row)
        if label == "unknown":
            continue
        if feature_mode == "tabular":
            features = extract_tabular_behavior_features(row)
        else:
            path = row_path(row)
            features = extract_visual_behavior_features(path) if path else extract_tabular_behavior_features(row)
        X.append(features); y.append(label)
    if not X:
        raise RuntimeError("No labeled examples found. Expected class folders or metadata.csv with a label column.")
    return X, y


def train(rows: list[dict[str, Any]], output: Path, feature_mode: str = "visual") -> None:
    X, labels = build_features(rows, feature_mode)
    encoder = LabelEncoder(); y = encoder.fit_transform(labels)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.20, stratify=y if len(set(y)) > 1 else None, random_state=42)
    candidates = [
        ("rf", RandomForestClassifier(random_state=42), {"model__n_estimators": [100, 250], "model__max_depth": [None, 8, 16]}),
        ("gb", GradientBoostingClassifier(random_state=42), {"model__n_estimators": [80, 150], "model__learning_rate": [0.05, 0.1]}),
    ]
    best = None
    for _, estimator, grid in candidates:
        pipe = Pipeline([("scale", StandardScaler()), ("model", estimator)])
        cv = min(3, max(2, min([sum(y_train == cls) for cls in set(y_train)]))) if len(set(y_train)) > 1 else 2
        search = GridSearchCV(pipe, grid, scoring="f1_weighted", cv=cv, n_jobs=-1)
        search.fit(X_train, y_train)
        if best is None or search.best_score_ > best.best_score_:
            best = search
    preds = best.predict(X_test)
    metrics = {
        "accuracy": float(accuracy_score(y_test, preds)),
        "f1_weighted": float(f1_score(y_test, preds, average="weighted")),
        "classification_report": classification_report(y_test, preds, target_names=encoder.classes_, output_dict=True, zero_division=0),
        "confusion_matrix": confusion_matrix(y_test, preds).tolist(),
        "best_params": best.best_params_,
        "feature_mode": feature_mode,
        "dataset": "Student Suspicious Behaviour Dataset",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": best.best_estimator_, "label_encoder": encoder, "metrics": metrics, "feature_mode": feature_mode}, output)
    metrics_path = output.with_suffix(".metrics.json")
    import json
    metrics_path.write_text(json.dumps(_json_safe(metrics), indent=2), encoding="utf-8")
    print(f"Saved suspicious behavior model to {output}")
    print(f"Saved metrics to {metrics_path}")
    print(metrics)


def _json_safe(value):
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    try:
        import numpy as np
        if isinstance(value, np.generic):
            return value.item()
    except Exception:
        pass
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train misuse classifier using only the Student Suspicious Behaviour Dataset")
    parser.add_argument("--data-root", type=Path, default=None)
    parser.add_argument("--hf-dataset", default=None, help="Optional HF dataset id for the Student Suspicious Behaviour Dataset")
    parser.add_argument("--split", default=None)
    parser.add_argument("--feature-mode", choices=["visual", "tabular"], default="visual")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = load_student_suspicious_dataset(args.data_root, args.hf_dataset, args.split)
    train(rows, args.output, args.feature_mode)
