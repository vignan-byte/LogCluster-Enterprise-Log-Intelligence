import time
import numpy as np
import scipy.sparse as sp
from sklearn.ensemble import IsolationForest
from typing import List, Dict, Any

class IsolationForestDetector:
    def __init__(
        self,
        contamination: float = 0.05,
        n_estimators: int = 100,
        random_state: int = 42
    ):
        self.contamination = contamination
        self.n_estimators = n_estimators
        self.random_state = random_state
        self.model = IsolationForest(
            contamination=self.contamination,
            n_estimators=self.n_estimators,
            random_state=self.random_state,
            n_jobs=-1
        )

    def fit_predict(
        self,
        X: sp.csr_matrix,
        log_records: List[Any]
    ) -> Dict[str, Any]:
        start_time = time.time()
        n_samples = X.shape[0]
        if n_samples == 0:
            raise ValueError("Cannot run Isolation Forest on an empty dataset.")
        
        # Isolation Forest can take sparse matrices
        preds = self.model.fit_predict(X)  # -1: anomaly, 1: inlier
        raw_scores = self.model.decision_function(X)  # lower = more anomalous
        
        duration_ms = (time.time() - start_time) * 1000.0
        
        # Normalize scores to [0, 1] suspiciousness index:
        # min raw score -> 1.0 (most anomalous), max raw score -> 0.0 (most normal)
        min_s = float(np.min(raw_scores))
        max_s = float(np.max(raw_scores))
        score_range = (max_s - min_s) if (max_s - min_s) > 1e-6 else 1.0
        
        normalized_scores = 1.0 - ((raw_scores - min_s) / score_range)
        
        # In scikit-learn, decision_function returns < 0 for outliers.
        # If there are numerical ties at 0.0, use empirical percentile threshold based on contamination
        raw_threshold = float(np.percentile(raw_scores, 100 * self.contamination))
        if int(np.sum(preds == -1)) > 0:
            is_anomaly_mask = (preds == -1)
        else:
            is_anomaly_mask = (raw_scores <= raw_threshold)
            
        anomaly_count = int(np.sum(is_anomaly_mask))
        n_samples = len(log_records)
        anomaly_pct = round((anomaly_count / n_samples * 100), 2) if n_samples > 0 else 0.0
        
        # Rank top anomalies by normalized suspiciousness score
        anomaly_indices = np.argsort(normalized_scores)[::-1]
        top_events = []
        severity_counts: Dict[str, int] = {}
        service_counts: Dict[str, int] = {}
        
        for idx in anomaly_indices:
            rec = log_records[idx]
            is_anom = bool(is_anomaly_mask[idx])
            score = float(normalized_scores[idx])
            
            if is_anom:
                severity_counts[rec.level] = severity_counts.get(rec.level, 0) + 1
                service_counts[rec.service] = service_counts.get(rec.service, 0) + 1
                
            if len(top_events) < 50 and is_anom:
                # Explainability attribution
                explanation = (
                    f"Isolation Forest path length is significantly shorter than average. "
                    f"Normalized anomaly score {round(score, 3)} indicates structural divergence in vocabulary and token patterns."
                )
                rec_id = getattr(rec, "id", str(getattr(rec, "line_number", "")))
                top_events.append({
                    "id": rec_id,
                    "line_number": rec.line_number,
                    "timestamp": getattr(rec, "timestamp", None),
                    "level": rec.level,
                    "service": rec.service,
                    "source": getattr(rec, "source", "unknown"),
                    "message": rec.message,
                    "template": getattr(rec, "template", "") or rec.message[:80],
                    "anomaly_score": round(score, 4),
                    "outlier_type": "semantic_isolation",
                    "cluster_id": getattr(rec, "cluster_id", None),
                    "explanation": explanation
                })

        return {
            "algorithm": "isolation_forest",
            "total_events": n_samples,
            "anomalies_detected": anomaly_count,
            "anomaly_percentage": anomaly_pct,
            "score_threshold": round(float(np.percentile(normalized_scores, 100 * (1 - self.contamination))), 4),
            "execution_time_ms": round(duration_ms, 2),
            "anomaly_scores": [round(float(s), 4) for s in normalized_scores],
            "is_anomaly": [bool(p == -1) for p in preds],
            "top_anomalies": top_events,
            "severity_breakdown": severity_counts,
            "service_breakdown": service_counts
        }
