"""Hybrid Arabic note reader: rules first, the LOCAL model only where it matters, rules as the fallback. SYNTHETIC DATA.

Policy (Phase E2)
  1. The deterministic rules read every note (washeej/team/arabic.py).
  2. The local model is asked only when
       * the rules placed the note in a risk class (exit_signal or external_offer) or flagged another bank: a wrong
         reading here creates a warning, so it is double-checked, and the model may clear it; or
       * the rules found no cue at all (intent "inquiry", no cues): the model may spot what the lexicon cannot.
     Notes with a clear non-risk cue (service failure, statement request, seasonal...) are not sent to the model.
  3. If the model is off, slow, unreachable, or returns anything that is not the agreed JSON, the rules' reading stands.
  4. Only the note's own text goes to the model (system prompt + that one text); no customer id, name or other data.
  5. Results are cached per text (memory, optional JSON file), so each distinct note is read once.

The reading is a category with the rule cues; the original text is never changed. The reader is OFF by default:
WASHEEJ_ARABIC_READER=hybrid switches it on (backend settings: washeej/llm/backends.py, loopback only).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from washeej.team.arabic import LLM_SCHEMA, LLM_SYSTEM, classify, normalise

RISK_INTENTS = {"exit_signal", "external_offer"}
VALID_INTENTS = set(LLM_SCHEMA["properties"]["intent"]["enum"])
VALID_SENTIMENT = set(LLM_SCHEMA["properties"]["sentiment"]["enum"])


def needs_model(rules: dict) -> bool:
    return rules["intent"] in RISK_INTENTS or bool(rules["other_bank_reference"]) or (rules["intent"] == "inquiry" and not rules["cues"])


class HybridReader:
    def __init__(self, backend, cache_path: Path | None = None):
        self.backend = backend
        self.cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, dict] = {}
        self._calls = self._hits = self._fallbacks = 0
        if self.cache_path and self.cache_path.exists():
            self._cache = json.loads(self.cache_path.read_text(encoding="utf-8"))

    def __call__(self, text: str) -> dict:
        return self.read(text)

    def read(self, text: str) -> dict:
        key = normalise(text)
        if key in self._cache:
            self._hits += 1
            return dict(self._cache[key])
        rules = classify(text)
        out = dict(rules, source="rules")
        if needs_model(rules):
            try:
                res = self.backend.chat([{"role": "system", "content": LLM_SYSTEM}, {"role": "user", "content": text}],
                                        schema=LLM_SCHEMA, max_tokens=200)
                self._calls += 1
                d = json.loads(res.content)
                if d["intent"] not in VALID_INTENTS or d["sentiment"] not in VALID_SENTIMENT or not isinstance(d["other_bank_reference"], bool):
                    raise ValueError("outside the agreed schema")
                out = dict(rules, intent=d["intent"], sentiment=d["sentiment"], other_bank_reference=d["other_bank_reference"], source="model",
                           cues=rules["cues"])
            except Exception:
                self._fallbacks += 1
                out = dict(rules, source="rules_fallback")
        if out["source"] != "rules_fallback":        # a failure is not cached: the next call may succeed
            self._cache[key] = out
        return dict(out)

    def stats(self) -> dict:
        return dict(model_calls=self._calls, cache_hits=self._hits, fallbacks=self._fallbacks, cached_texts=len(self._cache))

    def save(self) -> None:
        if self.cache_path:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            self.cache_path.write_text(json.dumps(self._cache, ensure_ascii=False), encoding="utf-8")


_READER = None


def get_reader():
    """The note reader the pipeline uses: the rules (default) or the hybrid one when WASHEEJ_ARABIC_READER=hybrid."""
    global _READER
    if os.environ.get("WASHEEJ_ARABIC_READER", "rules") != "hybrid":
        return classify
    if _READER is None:
        from washeej import config
        from washeej.llm.backends import backend_from_env
        _READER = HybridReader(backend_from_env(), cache_path=config.RESULTS / "arabic_reader_cache.json")
    return _READER
