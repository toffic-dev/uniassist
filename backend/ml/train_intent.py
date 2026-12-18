"""Train and compare the intent classifiers (Proposal 9.3, Objective 2).

    python -m ml.train_intent data/intents_seed.csv [--write-splits]

* Questions without a split are given a stratified 70/15/15 train/validation/test split (seed 42).
* Candidates: TF-IDF + Logistic Regression and TF-IDF + Linear SVM (calibrated, so it gives confidences).
  Hyperparameter C is tuned on the validation set; the model with the best validation macro F1 is kept
  (ties go to the faster model), refitted on train + validation and evaluated once on the test set.
* Saves models/intent_classifier.joblib and reports/intent_eval.json.
DistilBERT is compared separately with ml/train_distilbert.py.
"""
import argparse
import csv
import json
import sys
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import train_test_split
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.svm import LinearSVC

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
from app.intents import INTENTS  # noqa: E402
from app.nlp.text import normalise  # noqa: E402

SEED = 42


def features():
    return FeatureUnion([
        ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=1)),
    ])


def candidates(c: float):
    return {
        "tfidf_logreg": Pipeline([("tfidf", features()),
                                  ("clf", LogisticRegression(C=c, max_iter=3000, class_weight="balanced"))]),
        "tfidf_linear_svm": Pipeline([("tfidf", features()),
                                      ("clf", CalibratedClassifierCV(LinearSVC(C=c / 10, class_weight="balanced"),
                                                                     cv=3))]),
    }


def assign_splits(rows):
    todo = [r for r in rows if not r.get("split")]
    if not todo:
        return
    labels = [r["intent"] for r in todo]
    idx = np.arange(len(todo))
    train, rest = train_test_split(idx, test_size=0.30, stratify=labels, random_state=SEED)
    val, test = train_test_split(rest, test_size=0.50, stratify=[labels[i] for i in rest], random_state=SEED)
    for name, ids in (("train", train), ("validation", val), ("test", test)):
        for i in ids:
            todo[i]["split"] = name


def metrics(y_true, y_pred, labels):
    p, r, f, _ = precision_recall_fscore_support(y_true, y_pred, labels=labels, average="macro", zero_division=0)
    return {"accuracy": round(accuracy_score(y_true, y_pred), 4), "macro_precision": round(p, 4),
            "macro_recall": round(r, 4), "macro_f1": round(f, 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--write-splits", action="store_true", help="save the assigned splits back to the CSV")
    ap.add_argument("--out", default=str(BACKEND / "models" / "intent_classifier.joblib"))
    a = ap.parse_args()

    with open(a.csv, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    unknown = {r["intent"] for r in rows} - set(INTENTS)
    if unknown:
        sys.exit(f"Unknown intents in dataset: {unknown}")
    assign_splits(rows)
    if a.write_splits:
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["text", "intent", "origin", "split"])
            w.writeheader()
            w.writerows({k: r.get(k, "") for k in w.fieldnames} for r in rows)

    data = {s: ([normalise(r["text"]) for r in rows if r["split"] == s],
                [r["intent"] for r in rows if r["split"] == s]) for s in ("train", "validation", "test")}
    labels = sorted(INTENTS)
    print("Examples per split:", {s: len(v[0]) for s, v in data.items()})
    print("Examples per intent:", dict(Counter(r["intent"] for r in rows)))

    Xtr, ytr = data["train"]
    Xva, yva = data["validation"]
    results = []
    for c in (0.5, 1, 2, 5, 10, 20):
        for name, model in candidates(c).items():
            t0 = time.perf_counter()
            model.fit(Xtr, ytr)
            train_s = time.perf_counter() - t0
            t0 = time.perf_counter()
            pred = model.predict(Xva)
            ms = (time.perf_counter() - t0) * 1000 / max(len(Xva), 1)
            m = metrics(yva, pred, labels)
            results.append({"model": name, "C": c, **m, "predict_ms_per_question": round(ms, 3),
                            "train_seconds": round(train_s, 2)})
            print(f"{name:18s} C={c:<4} val macro F1={m['macro_f1']:.3f} acc={m['accuracy']:.3f} {ms:.2f} ms/q")

    best = max(results, key=lambda r: (r["macro_f1"], -r["predict_ms_per_question"]))
    print(f"\nBest on validation: {best['model']} (C={best['C']})")

    # Refit on train + validation, evaluate once on the held-out test set
    final = candidates(best["C"])[best["model"]]
    final.fit(Xtr + Xva, ytr + yva)
    Xte, yte = data["test"]
    t0 = time.perf_counter()
    pred = final.predict(Xte)
    ms = (time.perf_counter() - t0) * 1000 / max(len(Xte), 1)
    test = metrics(yte, pred, labels)
    per_class = precision_recall_fscore_support(yte, pred, labels=labels, average=None, zero_division=0)
    print("Test:", test)

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    info = {"model": best["model"], "C": best["C"], "test": test, "trained_on": len(Xtr) + len(Xva),
            "trained_at": time.strftime("%Y-%m-%d %H:%M")}
    joblib.dump({"pipeline": final, "info": info}, a.out)

    report_dir = BACKEND / "reports"
    report_dir.mkdir(exist_ok=True)
    report = {
        "dataset": {"file": a.csv, "total": len(rows), **{s: len(v[0]) for s, v in data.items()}},
        "validation_runs": results, "selected": best, "test": {**test, "predict_ms_per_question": round(ms, 3)},
        "per_intent": {lab: {"precision": round(per_class[0][i], 3), "recall": round(per_class[1][i], 3),
                             "f1": round(per_class[2][i], 3), "support": int(per_class[3][i])}
                       for i, lab in enumerate(labels)},
        "confusion_matrix": {"labels": labels,
                             "matrix": confusion_matrix(yte, pred, labels=labels).tolist()},
    }
    (report_dir / "intent_eval.json").write_text(json.dumps(report, indent=2))
    print(f"Saved model to {a.out} and report to reports/intent_eval.json")


if __name__ == "__main__":
    main()
