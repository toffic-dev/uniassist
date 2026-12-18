"""Intent classifier: loads the model trained by ml/train_intent.py and predicts (intent, confidence)."""
import logging
from dataclasses import dataclass
from pathlib import Path

import joblib

from .text import normalise

log = logging.getLogger(__name__)

_GREETING_WORDS = {"hi", "hello", "hey", "thanks", "thank", "bye", "goodbye", "morning", "afternoon", "evening"}
_FILLER = {"good", "you", "a", "lot", "ok", "okay", "so", "much", "there", "uniassist", "very", "nice"}


def is_greeting(clean: str) -> bool:
    """Short messages made only of greeting/thanks words, e.g. "hi", "good morning", "ok thanks"."""
    words = clean.split()
    return 0 < len(words) <= 4 and bool(set(words) & _GREETING_WORDS) and set(words) <= _GREETING_WORDS | _FILLER


@dataclass
class Prediction:
    intent: str
    confidence: float


class IntentClassifier:
    def __init__(self, model_path: str):
        self.pipeline = None
        if Path(model_path).exists():
            bundle = joblib.load(model_path)
            self.pipeline = bundle["pipeline"]
            self.info = bundle.get("info", {})
            log.info("Loaded intent classifier %s", self.info.get("model", "?"))
        else:
            log.warning("No intent model at %s; run `python -m ml.train_intent`. Using a fallback.", model_path)

    @property
    def ready(self) -> bool:
        return self.pipeline is not None

    def predict(self, text: str) -> Prediction:
        clean = normalise(text)
        if is_greeting(clean):  # rule first: greetings must never depend on a weak model
            return Prediction("greetings", 0.99)
        if self.pipeline is None:  # no trained model yet: the topic is unknown
            return Prediction("unknown", 0.0)
        probs = self.pipeline.predict_proba([clean])[0]
        best = int(probs.argmax())
        return Prediction(str(self.pipeline.classes_[best]), float(probs[best]))
