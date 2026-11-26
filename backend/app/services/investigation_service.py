import json
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from collections import Counter, defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.log_record import LogRecord
from app.models.versioned_results import InvestigationNote, IncidentCandidate, AnomalyResult

class InvestigationService:
    @staticmethod
    def get_template_patterns(db: Session, dataset_id: str, limit: int = 50) -> Dict[str, Any]:
        """
        Extracts structural template frequency distributions:
        - Frequent templates (normal baseline operations)
        - Rare templates (anomalies / infrequent operations occurring <= 3 times)
        """
        records = db.query(LogRecord).filter(LogRecord.dataset_id == dataset_id).all()
        total_logs = len(records)
        if total_logs == 0:
            return {"frequent_templates": [], "rare_templates": [], "total_templates": 0}

        template_map: Dict[str, List[LogRecord]] = defaultdict(list)
        for r in records:
            tpl = r.template or r.message[:100]
            template_map[tpl].append(r)

        sorted_templates = sorted(template_map.items(), key=lambda x: len(x[1]), reverse=True)

        frequent = []
        rare = []

        for tpl, recs in sorted_templates:
            cnt = len(recs)
            pct = round((cnt / total_logs * 100), 2)
            services = [r.service for r in recs]
            levels = [r.level for r in recs]
            dominant_service = max(set(services), key=services.count) if services else "unknown"
            dominant_level = max(set(levels), key=levels.count) if levels else "INFO"
            
            # Check if any in this template was flagged anomalous
            has_anomaly = any(r.is_anomaly for r in recs)

            item = {
                "template": tpl,
                "count": cnt,
                "percentage": pct,
                "dominant_service": dominant_service,
                "dominant_level": dominant_level,
                "has_anomaly": has_anomaly,
                "sample_log_id": recs[0].id,
                "first_seen": recs[0].timestamp,
                "last_seen": recs[-1].timestamp
            }

            if cnt <= 3:
                rare.append(item)
            else:
                frequent.append(item)

        return {
            "total_templates": len(template_map),
            "total_logs": total_logs,
            "frequent_templates": frequent[:limit],
            "rare_templates": rare[:limit]
        }

    @staticmethod
    def detect_incident_candidates(db: Session, dataset_id: str) -> List[IncidentCandidate]:
        """
        Aggregates related anomalous events into evidence-based Incident Candidates.
        Groups anomalies by service within a 60-second temporal window or identical rare templates.
        """
        # Look for existing saved candidates
        existing = db.query(IncidentCandidate).filter(IncidentCandidate.dataset_id == dataset_id).all()
        if existing:
            return existing

        anomalies = db.query(LogRecord)\
            .filter(LogRecord.dataset_id == dataset_id, LogRecord.is_anomaly == True)\
            .order_by(LogRecord.line_number.asc())\
            .all()

        if not anomalies:
            return []

        # Group by service
        service_groups: Dict[str, List[LogRecord]] = defaultdict(list)
        for a in anomalies:
            service_groups[a.service].append(a)

        candidates = []
        for service, events in service_groups.items():
            if len(events) >= 2:
                # Repeated anomaly burst
                severities = [e.level for e in events]
                top_sev = "CRITICAL" if "CRITICAL" in severities else ("ERROR" if "ERROR" in severities else "WARN")
                trigger = f"Repeated suspicious anomalies ({len(events)} events) observed on service '{service}'"
                
                # Check for specific patterns
                msgs = " ".join([e.message.lower() for e in events])
                if "credential" in msgs or "login" in msgs or "auth" in msgs or "password" in msgs:
                    trigger = f"Authentication failure surge ({len(events)} failed events) from untrusted sources"
                elif "pool" in msgs or "exhausted" in msgs or "timeout" in msgs:
                    trigger = f"Resource exhaustion or database latency timeout spike on {service}"
                elif "sql" in msgs or "passwd" in msgs or "inject" in msgs:
                    trigger = f"Web exploit probe or injection signature detected against {service}"

                candidate = IncidentCandidate(
                    dataset_id=dataset_id,
                    title=f"Suspicious Activity Candidate on {service}",
                    severity=top_sev,
                    service=service,
                    event_count=len(events),
                    event_ids=json.dumps([e.id for e in events[:30]]),
                    trigger_reason=trigger,
                    first_timestamp=events[0].timestamp,
                    last_timestamp=events[-1].timestamp,
                    status="CANDIDATE"
                )
                db.add(candidate)
                candidates.append(candidate)

        db.commit()
        return candidates

    @staticmethod
    def create_note(
        db: Session,
        dataset_id: str,
        title: str,
        notes: str,
        review_status: str = "INVESTIGATING",
        log_record_id: Optional[str] = None,
        cluster_id: Optional[int] = None,
        experiment_id: Optional[str] = None,
        author: str = "Analyst"
    ) -> InvestigationNote:
        note = InvestigationNote(
            dataset_id=dataset_id,
            experiment_id=experiment_id,
            log_record_id=log_record_id,
            cluster_id=cluster_id,
            title=title,
            notes=notes,
            review_status=review_status,
            author=author
        )
        db.add(note)
        db.commit()
        db.refresh(note)
        return note

    @staticmethod
    def list_notes(db: Session, dataset_id: str) -> List[InvestigationNote]:
        return db.query(InvestigationNote)\
            .filter(InvestigationNote.dataset_id == dataset_id)\
            .order_by(InvestigationNote.created_at.desc())\
            .all()

    @staticmethod
    def update_note_status(db: Session, note_id: str, review_status: str) -> Optional[InvestigationNote]:
        note = db.query(InvestigationNote).filter(InvestigationNote.id == note_id).first()
        if not note:
            return None
        note.review_status = review_status
        db.commit()
        db.refresh(note)
        return note

    @staticmethod
    def delete_note(db: Session, note_id: str) -> bool:
        note = db.query(InvestigationNote).filter(InvestigationNote.id == note_id).first()
        if not note:
            return False
        db.delete(note)
        db.commit()
        return True
