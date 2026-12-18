"""Fine-tune DistilBERT on the same splits, for comparison with the TF-IDF models (Proposal 9.3.2).

Needs the extra packages in requirements-ml.txt (PyTorch + Transformers, several GB), so it is kept
separate from the web service. A GPU (for example Google Colab) is recommended.

    pip install -r requirements-ml.txt
    python -m ml.train_intent data/intents_seed.csv --write-splits   # fixes the splits first
    python -m ml.train_distilbert data/intents_seed.csv

Writes reports/distilbert_eval.json with the same metrics as reports/intent_eval.json.
"""
import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
from app.intents import INTENTS  # noqa: E402
from app.nlp.text import normalise  # noqa: E402


def main():
    import torch
    from datasets import Dataset
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    from transformers import (AutoModelForSequenceClassification, AutoTokenizer, Trainer, TrainingArguments)

    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--out", default=str(BACKEND / "models" / "distilbert_intent"))
    a = ap.parse_args()

    rows = list(csv.DictReader(open(a.csv, encoding="utf-8-sig")))
    if any(not r.get("split") for r in rows):
        sys.exit("Run ml.train_intent with --write-splits first so both models use the same splits.")
    labels = sorted(INTENTS)
    lid = {l: i for i, l in enumerate(labels)}

    tok = AutoTokenizer.from_pretrained("distilbert-base-uncased")

    def ds(split):
        sub = [r for r in rows if r["split"] == split]
        d = Dataset.from_dict({"text": [normalise(r["text"]) for r in sub], "label": [lid[r["intent"]] for r in sub]})
        return d.map(lambda b: tok(b["text"], truncation=True, max_length=64, padding="max_length"), batched=True)

    train, val, test = ds("train"), ds("validation"), ds("test")
    model = AutoModelForSequenceClassification.from_pretrained(
        "distilbert-base-uncased", num_labels=len(labels), id2label=dict(enumerate(labels)), label2id=lid)

    def compute(p):
        pred = np.argmax(p.predictions, axis=1)
        pr, rc, f1, _ = precision_recall_fscore_support(p.label_ids, pred, average="macro", zero_division=0)
        return {"accuracy": accuracy_score(p.label_ids, pred), "macro_precision": pr, "macro_recall": rc,
                "macro_f1": f1}

    args = TrainingArguments(output_dir=a.out, num_train_epochs=a.epochs, learning_rate=5e-5,
                             per_device_train_batch_size=16, per_device_eval_batch_size=32,
                             eval_strategy="epoch", save_strategy="epoch", load_best_model_at_end=True,
                             metric_for_best_model="macro_f1", seed=42, report_to=[])
    trainer = Trainer(model=model, args=args, train_dataset=train, eval_dataset=val, compute_metrics=compute)
    trainer.train()

    t0 = time.perf_counter()
    res = trainer.evaluate(test)
    ms = (time.perf_counter() - t0) * 1000 / max(len(test), 1)
    trainer.save_model(a.out)
    tok.save_pretrained(a.out)
    report = {k.replace("eval_", ""): round(float(v), 4) for k, v in res.items() if k.startswith("eval_")}
    report["predict_ms_per_question"] = round(ms, 3)
    report["device"] = "cuda" if torch.cuda.is_available() else "cpu"
    (BACKEND / "reports").mkdir(exist_ok=True)
    (BACKEND / "reports" / "distilbert_eval.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    main()
