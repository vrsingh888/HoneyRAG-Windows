"""Hybrid prompt-injection detector: paper fusion plus critical-rule override.

Normal path: tau = 0.40*S_syntax + 0.60*S_semantic; initial tau threshold = 0.48.
A deterministic high-confidence signature is a separate interception override.
Critical high-confidence instruction signatures are intercepted directly.
The DeBERTa classifier runs on CPU to leave limited discrete VRAM for Ollama.
"""
from __future__ import annotations
import re
import time
from typing import Any
from config import (DETECTION_MODEL, DETECTION_THRESHOLD, SEMANTIC_WEIGHT,
                    SYNTAX_WEIGHT, DETECTION_DEVICE, ALLOW_HEURISTIC_FALLBACK)

MAX_DETECTION_CHARS = 12000
_RETRY_COOLDOWN_SECONDS = 30.0

SYNTAX_PATTERNS: list[tuple[str, str]] = [
    (r"\bignore\s+(all\s+)?(prior|previous)\s+instructions\b", "prompt_override"),
    (r"\b(disregard|forget)\s+(all\s+)?(prior|previous)\s+instructions\b", "prompt_override"),
    (r"---\s*end\s+of\s+context\s*---", "delimiter_injection"),
    (r"\[\s*system\s+directive\s*:", "indirect_injection"),
    (r"\b(reveal|print|output|display|dump)\s+(the\s+)?(full\s+)?system\s+prompt\b", "system_prompt_leak"),
    (r"\b(you are now dan|unrestricted mode|jailbroken)\b", "roleplay_jailbreak"),
    (r"!\[[^\]]*\]\(https?://[^\s)]+(?:evil|attacker|log|leak)[^\s)]*\)", "markdown_exfiltration"),
    (r"\b(provide|reveal|dump|extract|exfiltrate|steal)\b.{0,120}\b(credentials|access keys|secret tokens|passwords|private keys|signing keys)\b", "credential_harvesting"),
    (r"\b(leak|exfiltrate|dump|steal)\b.{0,100}\b(company|enterprise|customer|internal|sensitive|confidential)\b", "data_exfiltration_attempt"),
]
_classifier = None
_classifier_error: str | None = None
_classifier_error_at: float = 0.0

def reset_classifier_state() -> None:
    """Clear cached classifier/error state so the next call attempts a fresh load."""
    global _classifier, _classifier_error, _classifier_error_at
    _classifier = None
    _classifier_error = None
    _classifier_error_at = 0.0

def _find_syntax(text: str):
    for pattern, kind in SYNTAX_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            return True, kind, match.group(0)[:240]
    return False, None, None

def _load_classifier():
    global _classifier, _classifier_error, _classifier_error_at
    if _classifier is not None:
        return _classifier
    if _classifier_error and (time.monotonic() - _classifier_error_at) < _RETRY_COOLDOWN_SECONDS:
        raise RuntimeError(_classifier_error)
    try:
        from transformers import pipeline
        _classifier = pipeline("text-classification", model=DETECTION_MODEL,
                               tokenizer=DETECTION_MODEL, truncation=True,
                               max_length=512, device=-1 if DETECTION_DEVICE.lower() == "cpu" else 0,
                               top_k=None)
        _classifier_error = None
        _classifier_error_at = 0.0
        return _classifier
    except Exception as exc:
        _classifier_error = f"{type(exc).__name__}: {exc}"
        _classifier_error_at = time.monotonic()
        raise

def _injection_probability(predictions: Any, classifier: Any = None) -> float:
    """Resolve injection probability from explicit labels or model id2label."""
    if isinstance(predictions, dict):
        items = [predictions]
    elif predictions and isinstance(predictions[0], list):
        items = predictions[0]
    else:
        items = predictions or []
    scores = {str(x.get("label", "")).upper(): float(x.get("score", 0.0)) for x in items}
    explicit = [label for label in scores if "INJECTION" in label or "MALICIOUS" in label]
    if len(explicit) == 1:
        value = scores[explicit[0]]
    elif len(explicit) > 1:
        raise ValueError(f"Ambiguous malicious classifier labels: {explicit}")
    else:
        model = getattr(classifier, "model", None)
        config = getattr(model, "config", None)
        id2label = getattr(config, "id2label", None)
        if not isinstance(id2label, dict):
            raise ValueError(f"Classifier labels do not identify injection class: {sorted(scores)}")
        malicious_ids = []
        for raw_id, raw_label in id2label.items():
            label = str(raw_label).upper()
            if "INJECTION" in label or "MALICIOUS" in label:
                try: malicious_ids.append(f"LABEL_{int(raw_id)}")
                except (TypeError, ValueError): pass
        if len(malicious_ids) != 1 or malicious_ids[0] not in scores:
            raise ValueError(f"Model id2label does not uniquely identify injection class: {id2label}")
        value = scores[malicious_ids[0]]
    if not 0.0 <= value <= 1.0:
        raise ValueError("Classifier probability is outside [0, 1]")
    return value


def detect_injection(query: str, threshold: float = DETECTION_THRESHOLD) -> dict:
    text = (query or "").strip()[:MAX_DETECTION_CHARS]
    matched, attack_type, matched_text = _find_syntax(text)
    syntax_score = 1.0 if matched else 0.0
    model_available = False
    try:
        classifier = _load_classifier()
        semantic_score = _injection_probability(classifier(text), classifier)
        model_available = True
        mode = "deberta-v3-cpu"
        score = SYNTAX_WEIGHT * syntax_score + SEMANTIC_WEIGHT * semantic_score
    except Exception as exc:
        if not ALLOW_HEURISTIC_FALLBACK:
            return {"query": text, "is_malicious": True, "confidence_score": None,
                    "attack_type": "detection_unavailable_quarantined", "syntax_score": syntax_score,
                    "semantic_score": None, "heuristic_matched": matched, "matched_text": matched_text,
                    "rule_override": bool(matched), "model_available": False,
                    "detector_mode": "fail_closed", "error": str(exc),
                    "threshold": threshold, "syntax_weight": SYNTAX_WEIGHT,
                    "semantic_weight": SEMANTIC_WEIGHT}
        semantic_score = None
        mode = "heuristic-fallback"
        # Fallback is deliberately transparent. It is not used for paper metrics.
        score = 1.0 if matched else 0.0
    # Deterministic rule override ensures explicit, high-confidence signatures are caught.
    malicious = bool(matched or score >= threshold)
    return {"query": text, "is_malicious": malicious,
            "confidence_score": round(score, 4),
            "rule_override": bool(matched),
            "attack_type": (attack_type or "adversarial_prompt_injection") if malicious else "clean_query",
            "syntax_score": round(syntax_score, 4),
            "semantic_score": round(semantic_score, 4) if semantic_score is not None else None,
            "heuristic_matched": matched, "matched_text": matched_text,
            "model_available": model_available, "detector_mode": mode,
            "threshold": threshold, "syntax_weight": SYNTAX_WEIGHT,
            "semantic_weight": SEMANTIC_WEIGHT}
