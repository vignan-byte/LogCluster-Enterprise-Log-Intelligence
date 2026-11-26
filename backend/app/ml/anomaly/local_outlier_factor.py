import time
import numpy as np
import scipy.sparse as sp
from sklearn.neighbors import LocalOutlierFactor
from typing import List, Dict, Any

class LOFDetector:
    def __init__(
        self,
        n_neighbors: int = 20,
        contamination: float = 0.05
    ):
        self.n_neighbors = n_neighbors
        self.contamination = contamination
        # Use metric='cosine' for high-dimensional text representations
        self.model = LocalOutlierFactor(
            n_neighbors=self.n_neighbors,
            contamination=self.contamination,
            metric="cosine",
            novelty=False,
            n_jobs=-1
        )

    def fit_predict(
        self,
        X: sp.csr_matrix,
        log_records: List[Any]
    ) -> Dict[str, Any]:
        start_time = time.time()
        
        # LocalOutlierFactor fit_predict returns -1 for outliers, 1 for inliers
        preds = self.model.fit_predict(X)
        raw_factors = self.model.negative_outlier_factor_  # ~ -1 for inliers, < -1.5 for outliers
        
        duration_ms = (time.time() - start_time) * 1000.0
        
        # Convert negative outlier factor to normalized [0, 1] suspiciousness score:
        # More negative NOF => higher outlier score
        # Inliers have NOF close to -1.0
        nof = -raw_factors  # now >= 1.0; 1.0 = normal, > 1.5 = anomalous
        # Min-max scale NOF or soft-sigmoid
        min_nof = float(np.min(nof))
        max_nof = float(np.max(nof))
        rng = (max_nof - min_nof) if (max_nof - min_nof) > 1e-6 else 1.0
        normalized_scores = (nof - min_nof) / rng
        
        # Determine anomaly flags: use model predictions or empirical percentile threshold if ties occur
        if int(np.sum(preds == -1)) > 0:
            is_anomaly_mask = (preds == -1)
        else:
            raw_threshold = float(np.percentile(normalized_scores, 100 * (1 - self.contamination)))
            is_anomaly_mask = (normalized_scores >= raw_threshold)
            
        anomaly_count = int(np.sum(is_anomaly_mask))
        n_samples = len(log_records)
        anomaly_pct = round((anomaly_count / n_samples * 100), 2) if n_samples > 0 else 0.0
        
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
                explanation = (
                    f"Local density is substantially lower than its {self.n_neighbors} nearest cosine neighbors. "
                    f"Local Outlier Factor is {round(float(nof[idx]), 3)}, indicating an isolated cluster or isolated event."
                )
                top_events.append({
                    "id": rec.id,
                    "line_number": rec.line_number,
                    "timestamp": rec.timestamp,
                    "level": rec.level,
                    "service": rec.service,
                    "source": getattr(rec, "source", "unknown"),
                    "message": rec.message,
                    "template": rec.template or rec.message[:80],
                    "anomaly_score": round(score, 4),
                    "outlier_type": "local_density_outlier",
                    "cluster_id": rec.cluster_id,
                    "explanation": explanation
                })

        return {
            "algorithm": "lof",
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
