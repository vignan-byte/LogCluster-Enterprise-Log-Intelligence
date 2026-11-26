import math
import json
import logging
from typing import List, Dict, Any, Optional, Tuple
from collections import Counter

logger = logging.getLogger("app.ml.baseline.behavior_baseline")

MIN_BASELINE_SAMPLES = 50

class BehaviorBaselineModel:
    """
    Adaptive statistical behavior baseline learning engine.
    Establishes parametric normal profiles over log streams (error rates, anomaly distributions,
    service proportions, template vocabularies, and throughput velocity) and detects statistical drift.
    """
    def __init__(
        self,
        window_seconds: int = 300,
        version: int = 1
    ):
        self.window_seconds = window_seconds
        self.version = version
        self.status = "INSUFFICIENT_EVIDENCE"
        self.sample_count = 0

        # Normal distributions
        self.normal_error_rate = 0.01
        self.normal_warn_rate = 0.05
        self.normal_anomaly_score_mean = 0.12
        self.normal_anomaly_score_std = 0.04
        self.service_distribution: Dict[str, float] = {}
        self.top_templates: Dict[str, int] = {}
        self.avg_throughput_eps = 0.0

    def fit(self, events: List[Dict[str, Any]]) -> "BehaviorBaselineModel":
        """Calibrates statistical baseline from a list of structured log records."""
        n = len(events)
        self.sample_count = n

        if n < MIN_BASELINE_SAMPLES:
            self.status = "INSUFFICIENT_EVIDENCE"
            return self

        errors = 0
        warns = 0
        anomaly_scores: List[float] = []
        services: List[str] = []
        templates: List[str] = []

        for ev in events:
            lvl = str(ev.get("level", "INFO")).upper()
            if lvl in ("ERROR", "CRITICAL"):
                errors += 1
            elif lvl == "WARN":
                warns += 1

            # Anomaly score if present
            score = ev.get("anomaly_score")
            if score is not None and isinstance(score, (int, float)):
                anomaly_scores.append(float(score))

            svc = ev.get("service") or "unknown"
            services.append(svc)

            tpl = ev.get("template") or ev.get("cleaned_text") or ev.get("message")
            if tpl:
                templates.append(tpl[:120])

        self.normal_error_rate = round(errors / max(1, n), 4)
        self.normal_warn_rate = round(warns / max(1, n), 4)

        # Anomaly score mean and standard deviation
        if anomaly_scores:
            self.normal_anomaly_score_mean = round(sum(anomaly_scores) / len(anomaly_scores), 4)
            variance = sum((s - self.normal_anomaly_score_mean) ** 2 for s in anomaly_scores) / len(anomaly_scores)
            self.normal_anomaly_score_std = round(max(0.01, math.sqrt(variance)), 4)
        else:
            self.normal_anomaly_score_mean = 0.12
            self.normal_anomaly_score_std = 0.04

        # Service distribution percentages
        svc_counts = Counter(services)
        self.service_distribution = {k: round(v / n, 4) for k, v in svc_counts.items()}

        # Top 50 recurring templates
        tpl_counts = Counter(templates)
        self.top_templates = dict(tpl_counts.most_common(50))

        self.status = "ESTABLISHED"
        return self

    def calculate_drift_score(self, current_events: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Computes distribution drift between active observation window and established baseline.
        Uses composite deviation across error rate, service divergence, and novel template ratio.
        """
        if self.status != "ESTABLISHED" or not current_events:
            return {
                "drift_score": 0.0,
                "drift_detected": False,
                "reason": "Baseline not established or current window empty"
            }

        n = len(current_events)
        curr_errors = sum(1 for e in current_events if str(e.get("level", "INFO")).upper() in ("ERROR", "CRITICAL"))
        curr_err_rate = curr_errors / max(1, n)

        # 1. Error rate deviation
        err_delta = max(0.0, curr_err_rate - self.normal_error_rate)

        # 2. Service distribution divergence (Total Variation Distance)
        curr_services = Counter(e.get("service", "unknown") for e in current_events)
        tvd = 0.0
        all_svcs = set(self.service_distribution.keys()).union(set(curr_services.keys()))
        for s in all_svcs:
            p = self.service_distribution.get(s, 0.0)
            q = curr_services.get(s, 0) / max(1, n)
            tvd += abs(p - q)
        service_divergence = min(1.0, round(tvd / 2.0, 4))

        # 3. Novel template ratio
        known_templates = set(self.top_templates.keys())
        novel_count = 0
        for e in current_events:
            tpl = (e.get("template") or e.get("cleaned_text") or e.get("message") or "")[:120]
            if tpl and tpl not in known_templates:
                novel_count += 1
        novel_ratio = round(novel_count / max(1, n), 4)

        # Composite drift score [0.0, 1.0]
        drift_score = round(min(1.0, 0.45 * (err_delta * 4.0) + 0.35 * service_divergence + 0.20 * novel_ratio), 4)
        is_drifted = drift_score >= 0.35

        return {
            "drift_score": drift_score,
            "drift_detected": is_drifted,
            "baseline_error_rate": self.normal_error_rate,
            "current_error_rate": round(curr_err_rate, 4),
            "service_divergence_tvd": service_divergence,
            "novel_template_ratio": novel_ratio,
            "sample_count": n
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "version": self.version,
            "status": self.status,
            "window_seconds": self.window_seconds,
            "sample_count": self.sample_count,
            "normal_error_rate": self.normal_error_rate,
            "normal_warn_rate": self.normal_warn_rate,
            "normal_anomaly_score_mean": self.normal_anomaly_score_mean,
            "normal_anomaly_score_std": self.normal_anomaly_score_std,
            "service_distribution": self.service_distribution,
            "top_templates_count": len(self.top_templates),
            "top_templates": dict(list(self.top_templates.items())[:15])
        }
