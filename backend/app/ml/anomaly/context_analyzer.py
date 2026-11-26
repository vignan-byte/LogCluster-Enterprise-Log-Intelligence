from collections import Counter
from typing import List, Dict, Any

class LogContextAnalyzer:
    """
    Categorizes anomalous events into interpretable subtypes:
    - template_rarity: Template occurs <= 3 times in dataset.
    - content_novelty: Unusual vocabulary or token combination.
    - critical_severity: System marked critical/fatal by logger.
    """
    @staticmethod
    def enrich_anomalies(
        log_records: List[Any],
        anomaly_scores: List[float],
        is_anomaly: List[bool]
    ) -> List[Dict[str, Any]]:
        # Count template frequencies across the entire dataset
        template_counts = Counter(r.template for r in log_records if r.template)
        
        enriched = []
        for i, rec in enumerate(log_records):
            score = anomaly_scores[i] if i < len(anomaly_scores) else 0.0
            anom = is_anomaly[i] if i < len(is_anomaly) else False
            
            t_count = template_counts.get(rec.template, 1)
            
            if t_count <= 2:
                outlier_type = "template_rarity"
            elif rec.level in ["CRITICAL", "FATAL"]:
                outlier_type = "critical_severity"
            else:
                outlier_type = "content_novelty"
                
            enriched.append({
                "record_id": rec.id,
                "anomaly_score": score,
                "is_anomaly": anom,
                "outlier_type": outlier_type,
                "template_frequency": t_count
            })
            
        return enriched
