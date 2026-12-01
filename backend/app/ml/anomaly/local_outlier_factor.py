import time
import hashlib
import numpy as np
import scipy.sparse as sp
from sklearn.neighbors import LocalOutlierFactor
from typing import List, Dict, Any


class LOFDetector:
    def __init__(
        self,
        n_neighbors: int = 20,
        contamination: float = 0.05,
    ):
        self.n_neighbors = max(2, int(n_neighbors))
        self.contamination = contamination

    @staticmethod
    def _group_unique_vectors(X: sp.csr_matrix):
        """
        Groups identical feature vectors so LOF evaluates cosine neighborhood
        density on distinct vector signatures without k-distance zero-collapse,
        while preserving a 1-to-1 mapping back to every original log record.
        """
        n_samples = X.shape[0]
        sig_to_uid: Dict[bytes, int] = {}
        unique_row_indices: List[int] = []
        record_to_uid: List[int] = []
        uid_counts: List[int] = []

        is_sparse = sp.issparse(X)
        for i in range(n_samples):
            if is_sparse:
                row = X.getrow(i)
                h = hashlib.blake2b(digest_size=16)
                h.update(row.indices.tobytes())
                h.update(np.round(row.data, 6).tobytes())
                sig = h.digest()
            else:
                sig = hashlib.blake2b(np.round(X[i], 6).tobytes(), digest_size=16).digest()

            uid = sig_to_uid.get(sig)
            if uid is None:
                uid = len(unique_row_indices)
                sig_to_uid[sig] = uid
                unique_row_indices.append(i)
                uid_counts.append(1)
            else:
                uid_counts[uid] += 1
            record_to_uid.append(uid)

        X_unique = X[unique_row_indices]
        return X_unique, record_to_uid, np.array(uid_counts, dtype=float)

    def fit_predict(
        self,
        X: sp.csr_matrix,
        log_records: List[Any],
    ) -> Dict[str, Any]:
        start_time = time.time()
        n_samples = X.shape[0]
        if n_samples == 0:
            raise ValueError("Cannot run Local Outlier Factor on an empty dataset.")

        if n_samples == 1:
            return self._uniform_result(log_records, 0.0, time.time() - start_time, "Single record dataset cannot form neighborhood density.")

        X_unique, record_to_uid, uid_counts = self._group_unique_vectors(X)
        n_unique = X_unique.shape[0]

        if n_unique == 1:
            return self._uniform_result(
                log_records,
                0.0,
                time.time() - start_time,
                "All log records share identical feature vectors; local cosine density is uniform.",
            )

        max_count = float(np.max(uid_counts))
        min_count = float(np.min(uid_counts))
        if max_count > min_count:
            rarity_u = 1.0 - (np.log1p(uid_counts) / np.log1p(max_count))
        else:
            rarity_u = np.zeros(n_unique, dtype=float)

        if n_unique == 2:
            # With 2 unique feature vectors, cosine neighborhood k=1 is symmetric, so frequency rarity drives outlier ranking
            norm_nof_u = np.array([0.5, 0.5], dtype=float)
            eff_neighbors = 1
        else:
            eff_neighbors = min(self.n_neighbors, n_unique - 1)
            model = LocalOutlierFactor(
                n_neighbors=eff_neighbors,
                contamination="auto",
                metric="cosine",
                novelty=False,
                n_jobs=1,
            )
            model.fit_predict(X_unique)
            nof_u = -model.negative_outlier_factor_
            min_nof = float(np.min(nof_u))
            max_nof = float(np.max(nof_u))
            rng = (max_nof - min_nof) if (max_nof - min_nof) > 1e-6 else 1.0
            norm_nof_u = (nof_u - min_nof) / rng

        # Map pattern scores back to all original log records while incorporating pattern rarity
        if max_count > min_count:
            combined_u = np.clip(0.65 * norm_nof_u + 0.35 * rarity_u, 0.0, 1.0)
        else:
            combined_u = np.clip(norm_nof_u, 0.0, 1.0)

        normalized_scores = np.array([float(combined_u[uid]) for uid in record_to_uid], dtype=float)
        duration_ms = (time.time() - start_time) * 1000.0

        # Flag top contamination percentile when score variance exists
        if float(np.max(normalized_scores) - np.min(normalized_scores)) <= 1e-6:
            is_anomaly_mask = np.zeros(n_samples, dtype=bool)
            threshold = 1.0
        else:
            threshold = float(np.percentile(normalized_scores, 100.0 * (1.0 - self.contamination)))
            # Strictly greater than min score so common baseline ties aren't all flagged
            min_sc = float(np.min(normalized_scores))
            is_anomaly_mask = (normalized_scores >= threshold) & (normalized_scores > min_sc + 1e-6)
            if int(np.sum(is_anomaly_mask)) == 0:
                max_sc = float(np.max(normalized_scores))
                is_anomaly_mask = normalized_scores >= max_sc - 1e-6

        anomaly_count = int(np.sum(is_anomaly_mask))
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
                pattern_count = int(uid_counts[record_to_uid[idx]])
                explanation = (
                    f"Unique pattern density evaluated against {eff_neighbors} distinct cosine neighbors "
                    f"(pattern multiplicity: {pattern_count}/{n_samples}, suspiciousness score: {round(score, 3)})."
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
                    "outlier_type": "local_density_outlier",
                    "cluster_id": getattr(rec, "cluster_id", None),
                    "explanation": explanation,
                })

        return {
            "algorithm": "lof",
            "total_events": n_samples,
            "unique_feature_patterns": n_unique,
            "anomalies_detected": anomaly_count,
            "anomaly_percentage": anomaly_pct,
            "score_threshold": round(threshold, 4),
            "execution_time_ms": round(duration_ms, 2),
            "anomaly_scores": [round(float(s), 4) for s in normalized_scores],
            "is_anomaly": [bool(flag) for flag in is_anomaly_mask],
            "top_anomalies": top_events,
            "severity_breakdown": severity_counts,
            "service_breakdown": service_counts,
        }

    @staticmethod
    def _uniform_result(log_records: List[Any], score: float, elapsed_s: float, note: str) -> Dict[str, Any]:
        n_samples = len(log_records)
        return {
            "algorithm": "lof",
            "total_events": n_samples,
            "anomalies_detected": 0,
            "anomaly_percentage": 0.0,
            "score_threshold": 1.0,
            "execution_time_ms": round(elapsed_s * 1000.0, 2),
            "anomaly_scores": [score] * n_samples,
            "is_anomaly": [False] * n_samples,
            "top_anomalies": [],
            "severity_breakdown": {},
            "service_breakdown": {},
            "notes": note,
        }
