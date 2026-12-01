"""
LogCluster V6.0 — Enterprise System Behavior Intelligence Service
Phase 8 Compliance & Bug 14 (Baseline Isolation) & Signature Innovation 1 (Unknown Pattern Taxonomy)
"""
import json
import logging
from collections import Counter
from typing import List, Dict, Any, Optional, Set
from datetime import datetime

from app.db.session import SessionLocal
from app.models.baseline import BehaviorBaseline
from app.models.log_record import LogRecord
from app.ml.baseline.behavior_baseline import BehaviorBaselineModel, MIN_BASELINE_SAMPLES
from app.ml.preprocessing.cleaner import LogCleaner

logger = logging.getLogger("app.services.behavior_service")


def compute_char_ngrams(text: str, n: int = 3) -> Set[str]:
    """Generates set of character n-grams from cleaned text."""
    clean = text.lower().strip()
    if len(clean) < n:
        return {clean}
    return {clean[i:i+n] for i in range(len(clean) - n + 1)}


def jaccard_distance(set_a: Set[str], set_b: Set[str]) -> float:
    """Computes Jaccard distance 1 - (|A & B| / |A | B|)."""
    if not set_a or not set_b:
        return 1.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    if union == 0:
        return 0.0
    return round(1.0 - (intersection / union), 4)


class BehaviorService:
    """
    Enterprise System Behavior Intelligence Service.
    Classifies system operational states into defensible enterprise categories,
    maintains strictly isolated adaptive baselines, and discovers unknown/novel log signatures.
    """
    _baseline_cache: Dict[str, BehaviorBaselineModel] = {}

    @classmethod
    def _get_cache_key(cls, dataset_id: Optional[str] = None, service: Optional[str] = None, environment: Optional[str] = None) -> str:
        d = dataset_id or "default"
        s = service or "all"
        e = environment or "prod"
        return f"{d}:{s}:{e}"

    @classmethod
    def clear_cache(cls, dataset_id: Optional[str] = None):
        """Clears in-memory baseline cache for a specific dataset or entirely."""
        if dataset_id:
            keys_to_remove = [k for k in cls._baseline_cache if k.startswith(f"{dataset_id}:")]
            for k in keys_to_remove:
                cls._baseline_cache.pop(k, None)
        else:
            cls._baseline_cache.clear()

    @classmethod
    def get_or_create_baseline(cls, dataset_id: Optional[str] = None, service: Optional[str] = None, environment: Optional[str] = None) -> BehaviorBaselineModel:
        """Loads latest established baseline from database or initializes isolated model."""
        cache_key = cls._get_cache_key(dataset_id, service, environment)
        cached = cls._baseline_cache.get(cache_key)
        if cached and cached.status == "ESTABLISHED":
            return cached

        db = SessionLocal()
        try:
            query = db.query(BehaviorBaseline)
            if dataset_id:
                query = query.filter(BehaviorBaseline.dataset_id == dataset_id)
            else:
                query = query.filter(BehaviorBaseline.dataset_id.is_(None))

            db_b = query.order_by(BehaviorBaseline.version.desc()).first()

            if db_b and db_b.status == "ESTABLISHED":
                model = BehaviorBaselineModel(
                    window_seconds=db_b.window_seconds or 300,
                    version=db_b.version
                )
                model.status = db_b.status
                model.sample_count = db_b.sample_count or 0
                model.normal_error_rate = db_b.normal_error_rate or 0.01
                model.normal_anomaly_score_mean = db_b.normal_anomaly_score_mean or 0.15
                model.normal_anomaly_score_std = db_b.normal_anomaly_score_std or 0.05
                if db_b.service_distribution_json:
                    model.service_distribution = json.loads(db_b.service_distribution_json)
                if db_b.top_templates_json:
                    model.top_templates = json.loads(db_b.top_templates_json)

                cls._baseline_cache[cache_key] = model
                return model

            # Initialize fresh baseline for this isolated scope
            model = BehaviorBaselineModel()
            cls._baseline_cache[cache_key] = model
            return model
        finally:
            db.close()

    @classmethod
    def calibrate_baseline(
        cls,
        events: List[Dict[str, Any]],
        dataset_id: Optional[str] = None,
        service: Optional[str] = None,
        environment: Optional[str] = None
    ) -> Dict[str, Any]:
        """Calibrates and persists an isolated, versioned behavior baseline from sample events."""
        model = BehaviorBaselineModel(version=1)
        db = SessionLocal()
        try:
            # Check latest version in DB for this dataset
            query = db.query(BehaviorBaseline)
            if dataset_id:
                query = query.filter(BehaviorBaseline.dataset_id == dataset_id)
            else:
                query = query.filter(BehaviorBaseline.dataset_id.is_(None))

            latest = query.order_by(BehaviorBaseline.version.desc()).first()
            if latest:
                model.version = latest.version + 1

            model.fit(events)
            cache_key = cls._get_cache_key(dataset_id, service, environment)
            cls._baseline_cache[cache_key] = model

            # Persist to database
            db_record = BehaviorBaseline(
                dataset_id=dataset_id,
                version=model.version,
                status=model.status,
                window_seconds=model.window_seconds,
                sample_count=model.sample_count,
                normal_error_rate=model.normal_error_rate,
                normal_anomaly_score_mean=model.normal_anomaly_score_mean,
                normal_anomaly_score_std=model.normal_anomaly_score_std,
                service_distribution_json=json.dumps(model.service_distribution),
                top_templates_json=json.dumps(model.top_templates)
            )
            db.add(db_record)
            db.commit()

            logger.info(f"Calibrated isolated behavior baseline v{model.version} for dataset={dataset_id} (samples={model.sample_count})")
            return model.to_dict()
        finally:
            db.close()

    @classmethod
    def classify_behavior(cls, events: List[Dict[str, Any]], dataset_id: Optional[str] = None, prior_state: Optional[str] = None) -> Dict[str, Any]:
        """
        Classifies operational behavior of a target event window.
        Returns state, confidence score, primary contributing factors, and diagnostic rationale.
        """
        n = len(events)
        if n < 10:
            return {
                "behavior_state": "INSUFFICIENT_EVIDENCE",
                "confidence": 0.0,
                "summary": f"Sample size ({n} events) is below the minimum evidence threshold (10 events).",
                "drift_score": 0.0,
                "current_error_rate": 0.0,
                "baseline_error_rate": 0.0,
                "novel_template_ratio": 0.0,
                "sample_count": n,
                "affected_services": [],
                "metrics": {"sample_count": n}
            }

        baseline = cls.get_or_create_baseline(dataset_id=dataset_id)
        drift_data = baseline.calculate_drift_score(events)

        errors = sum(1 for e in events if str(e.get("level", "INFO")).upper() in ("ERROR", "CRITICAL"))
        err_rate = round(errors / max(1, n), 4)

        # Service error concentrations
        service_counts: Dict[str, int] = {}
        service_errors: Dict[str, int] = {}
        for e in events:
            svc = e.get("service") or "Unknown Service"
            service_counts[svc] = service_counts.get(svc, 0) + 1
            if str(e.get("level", "INFO")).upper() in ("ERROR", "CRITICAL"):
                service_errors[svc] = service_errors.get(svc, 0) + 1

        top_service = max(service_counts.items(), key=lambda x: x[1])[0] if service_counts else "Unknown Service"
        top_svc_pct = round(service_counts.get(top_service, 0) / max(1, n), 3)

        top_error_svc = max(service_errors.items(), key=lambda x: x[1])[0] if service_errors else None
        top_err_pct = round(service_errors[top_error_svc] / max(1, errors), 3) if top_error_svc and errors > 0 else 0.0

        novel_ratio = drift_data.get("novel_template_ratio", 0.0)

        # State decision logic
        if prior_state in ("INCIDENT_CANDIDATE", "ELEVATED_ERROR") and err_rate <= baseline.normal_error_rate * 1.5:
            state = "RECOVERING"
            confidence = 0.92
            summary = "Error rates and distributions have converged back within normal baseline bounds post-incident."
        elif err_rate >= 0.20 or (drift_data["drift_score"] >= 0.55 and len(service_errors) >= 2):
            state = "INCIDENT_CANDIDATE"
            confidence = min(0.98, round(0.70 + drift_data["drift_score"] * 0.3, 2))
            summary = f"Severe multi-factor anomaly detected: error rate {err_rate*100:.1f}%, drift score {drift_data['drift_score']} across services {list(service_errors.keys())}."
        elif err_rate >= baseline.normal_error_rate * 3.0 and err_rate >= 0.08:
            state = "ELEVATED_ERROR"
            confidence = 0.88
            summary = f"Error rate ({err_rate*100:.1f}%) exceeds baseline threshold ({baseline.normal_error_rate*100:.1f}%)."
        elif top_svc_pct >= 0.70 or (top_err_pct >= 0.85 and errors >= 3):
            state = "ABNORMAL_SERVICE"
            confidence = 0.85
            target = top_error_svc if (top_err_pct >= 0.85 and errors >= 3) else top_service
            summary = f"Anomalous concentration in service '{target}': accounts for {top_svc_pct*100:.1f}% of volume / {top_err_pct*100:.1f}% of failures."
        elif novel_ratio >= 0.35 and baseline.status == "ESTABLISHED":
            state = "EMERGING_UNUSUAL_PATTERN"
            confidence = 0.82
            summary = f"High ratio of unfamiliar log templates ({novel_ratio*100:.1f}%) detected without corresponding error spike."
        else:
            state = "NORMAL"
            if baseline.status != "ESTABLISHED":
                confidence = 0.35
                summary = "No calibrated baseline exists for this scope yet; observed error rates appear low but lack historical reference."
            else:
                confidence = 0.95
                summary = "All system telemetry and log distributions align with established operational baseline."

        if baseline.status != "ESTABLISHED" and state != "INSUFFICIENT_EVIDENCE":
            confidence = min(confidence, 0.45)

        return {
            "behavior_state": state,
            "confidence": confidence,
            "baseline_status": baseline.status,
            "dataset_id": dataset_id,
            "summary": summary,
            "drift_score": drift_data.get("drift_score", 0.0),
            "current_error_rate": err_rate,
            "baseline_error_rate": baseline.normal_error_rate,
            "novel_template_ratio": novel_ratio,
            "sample_count": n,
            "affected_services": list(service_errors.keys()) if service_errors else [top_service]
        }

    @classmethod
    def analyze_unknown_log(cls, raw_log: str, dataset_id: Optional[str] = None, service: Optional[str] = None) -> Dict[str, Any]:
        """
        Signature Innovation 1: Unknown Log Pattern Taxonomy & Character 3-Gram Distance Analyzer.
        Categorizes arbitrary log messages into the 6-category operational taxonomy.
        """
        clean = raw_log.strip()
        if not clean:
            return {
                "taxonomy_category": "INSUFFICIENT_EVIDENCE",
                "oov_ratio": 0.0,
                "template_distance": 1.0,
                "nearest_known_template": None,
                "tokens_analyzed": 0,
                "oov_tokens": [],
                "explanation": "Raw log input string is empty."
            }

        baseline = cls.get_or_create_baseline(dataset_id=dataset_id)

        # 1. Template Extraction & Tokenization
        target_template = LogCleaner.extract_template(clean)
        tokens = [t.lower() for t in LogCleaner.clean_text(clean).split() if len(t) > 1]

        # Baseline Vocabulary from top templates
        baseline_vocab: Set[str] = set()
        for tpl in baseline.top_templates.keys():
            baseline_vocab.update(t.lower() for t in tpl.split() if len(t) > 1)

        # Compute OOV Ratio
        if tokens:
            oov_tokens = [t for t in tokens if t not in baseline_vocab]
            oov_ratio = round(len(oov_tokens) / len(tokens), 4)
        else:
            oov_tokens = []
            oov_ratio = 0.0

        # Compute Character 3-Gram Jaccard Distance against known templates
        target_ngrams = compute_char_ngrams(target_template, n=3)
        min_dist = 1.0
        nearest_template = None

        for known_tpl in baseline.top_templates.keys():
            known_ngrams = compute_char_ngrams(known_tpl, n=3)
            dist = jaccard_distance(target_ngrams, known_ngrams)
            if dist < min_dist:
                min_dist = dist
                nearest_template = known_tpl

        template_distance = round(min_dist, 4)

        # Detect error/failure tokens
        clean_upper = clean.upper()
        failure_indicators = [
            "ERROR", "CRITICAL", "FATAL", "TIMEOUT", "EXCEPTION", "DEADLOCK", "EXHAUSTED",
            "REFUSED", "504", "500", "502", "FAIL", "FAILED", "FAILURE", "ABORTED"
        ]
        has_failure = any(f in clean_upper for f in failure_indicators)

        benign_indicators = ["CRON", "MAINTENANCE", "BACKUP", "HEALTHCHECK", "PING", "POLL", "METRIC", "HEARTBEAT"]
        is_benign = any(b in clean_upper for b in benign_indicators)

        # Map to 6-Category Taxonomy
        if target_template in baseline.top_templates:
            freq = baseline.top_templates[target_template]
            if freq >= 0.05 and not has_failure:
                category = "KNOWN_NORMAL_PATTERN"
                explanation = f"Matches established baseline template (historical frequency: {freq*100:.1f}%)."
            else:
                category = "KNOWN_UNUSUAL_PATTERN"
                explanation = f"Matches baseline template, but represents a historically rare or elevated pattern ({freq*100:.2f}% frequency)."
        elif has_failure:
            category = "POTENTIAL_INCIDENT"
            explanation = f"Novel or drifted log pattern (3-gram distance: {template_distance}) containing high-severity failure indicators."
        elif is_benign:
            category = "BENIGN_RARE_EVENT"
            explanation = f"Novel pattern (distance: {template_distance}) detected, but tokens indicate benign background task or heartbeat."
        elif template_distance > 0.60 or oov_ratio > 0.40:
            category = "PREVIOUSLY_UNSEEN_PATTERN"
            explanation = f"Statistically novel signature (distance: {template_distance}, OOV token ratio: {oov_ratio*100:.1f}%). Safe nominal operational behavior observed."
        else:
            category = "KNOWN_UNUSUAL_PATTERN"
            explanation = f"Minor structural variation of known template '{nearest_template}' (3-gram distance: {template_distance})."

        return {
            "taxonomy_category": category,
            "oov_ratio": oov_ratio,
            "template_distance": template_distance,
            "nearest_known_template": nearest_template,
            "tokens_analyzed": len(tokens),
            "oov_tokens": oov_tokens[:10],
            "explanation": explanation
        }

    @classmethod
    def discover_unknown_patterns(cls, events: List[Dict[str, Any]], dataset_id: Optional[str] = None, limit: int = 15) -> List[Dict[str, Any]]:
        """Identifies novel templates absent from baseline and ranks by frequency and anomaly indicators."""
        baseline = cls.get_or_create_baseline(dataset_id=dataset_id)
        known = set(baseline.top_templates.keys())

        template_groups: Dict[str, List[Dict[str, Any]]] = {}
        for ev in events:
            msg = ev.get("message") or ""
            tpl = LogCleaner.extract_template(msg)
            if tpl not in known:
                if tpl not in template_groups:
                    template_groups[tpl] = []
                template_groups[tpl].append(ev)

        # Sort by frequency
        sorted_groups = sorted(template_groups.items(), key=lambda x: len(x[1]), reverse=True)

        results = []
        for tpl, ev_list in sorted_groups[:limit]:
            services = list({e.get("service", "Unknown Service") for e in ev_list})
            levels = Counter(e.get("level", "INFO") for e in ev_list)
            sample_messages = [e.get("message", "") for e in ev_list[:3]]

            results.append({
                "template": tpl,
                "occurrence_count": len(ev_list),
                "frequency_ratio": round(len(ev_list) / max(1, len(events)), 4),
                "dominant_service": services[0] if services else "Unknown Service",
                "affected_services": services,
                "severity_distribution": dict(levels),
                "sample_messages": sample_messages,
                "novelty_level": "PREVIOUSLY_UNSEEN"
            })

        return results
