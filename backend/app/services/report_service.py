import io
import csv
import json
from datetime import datetime
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session
from pathlib import Path

from app.core.config import settings
from app.models.dataset import Dataset
from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.services.dataset_service import DatasetService

class ReportService:
    @staticmethod
    def generate_json_report(db: Session, dataset_id: str) -> Dict[str, Any]:
        dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
        if not dataset:
            raise ValueError("Dataset not found")
            
        stats = DatasetService.get_stats(db, dataset_id)
        
        # Latest clustering experiment
        cluster_exp = db.query(MLExperiment)\
            .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "CLUSTERING")\
            .order_by(MLExperiment.created_at.desc()).first()
            
        # Latest anomaly experiment
        anomaly_exp = db.query(MLExperiment)\
            .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "ANOMALY")\
            .order_by(MLExperiment.created_at.desc()).first()
            
        # Top 20 anomalies
        anomalies = db.query(LogRecord)\
            .filter(LogRecord.dataset_id == dataset_id, LogRecord.is_anomaly == True)\
            .order_by(LogRecord.anomaly_score.desc())\
            .limit(20).all()
            
        return {
            "platform": "LogCluster Enterprise Log Intelligence",
            "report_generated_at": datetime.utcnow().isoformat() + "Z",
            "dataset": {
                "id": dataset.id,
                "name": dataset.name,
                "filename": dataset.original_filename,
                "format": dataset.format_type,
                "total_lines": dataset.total_lines,
                "parsed_count": dataset.parsed_count,
                "malformed_count": dataset.malformed_count,
                "duplicate_count": dataset.duplicate_count
            },
            "statistics": stats.model_dump(),
            "latest_clustering": {
                "algorithm": cluster_exp.algorithm if cluster_exp else None,
                "parameters": json.loads(cluster_exp.parameters) if cluster_exp and cluster_exp.parameters else {},
                "metrics": json.loads(cluster_exp.metrics) if cluster_exp and cluster_exp.metrics else {},
                "execution_time_ms": cluster_exp.execution_time_ms if cluster_exp else None
            } if cluster_exp else None,
            "latest_anomaly_detection": {
                "algorithm": anomaly_exp.algorithm if anomaly_exp else None,
                "parameters": json.loads(anomaly_exp.parameters) if anomaly_exp and anomaly_exp.parameters else {},
                "metrics": json.loads(anomaly_exp.metrics) if anomaly_exp and anomaly_exp.metrics else {},
                "execution_time_ms": anomaly_exp.execution_time_ms if anomaly_exp else None
            } if anomaly_exp else None,
            "top_anomalies": [
                {
                    "line": a.line_number,
                    "level": a.level,
                    "service": a.service,
                    "anomaly_score": a.anomaly_score,
                    "outlier_type": a.outlier_type,
                    "message": a.message,
                    "template": a.template
                }
                for a in anomalies
            ]
        }

    @staticmethod
    def generate_csv_export(db: Session, dataset_id: str) -> str:
        records = db.query(LogRecord)\
            .filter(LogRecord.dataset_id == dataset_id)\
            .order_by(LogRecord.line_number.asc()).all()
            
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "line_number", "timestamp", "level", "service", "source",
            "cluster_id", "is_anomaly", "anomaly_score", "outlier_type",
            "template", "message"
        ])
        
        for r in records:
            writer.writerow([
                r.line_number,
                r.timestamp.isoformat() if r.timestamp else r.timestamp_str or "",
                r.level,
                r.service,
                r.source,
                r.cluster_id if r.cluster_id is not None else "",
                r.is_anomaly,
                round(r.anomaly_score, 4) if r.anomaly_score is not None else "",
                r.outlier_type or "",
                r.template or "",
                r.message
            ])
            
        return output.getvalue()

    @staticmethod
    def generate_pdf_report(db: Session, dataset_id: str) -> bytes:
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib import colors

        data = ReportService.generate_json_report(db, dataset_id)
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            'ReportTitle',
            parent=styles['Heading1'],
            fontSize=20,
            leading=24,
            textColor=colors.HexColor('#0f172a')
        )
        subtitle_style = ParagraphStyle(
            'ReportSubTitle',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#64748b'),
            leading=14
        )
        h2_style = ParagraphStyle(
            'Heading2',
            parent=styles['Heading2'],
            fontSize=13,
            leading=16,
            textColor=colors.HexColor('#1e293b'),
            spaceBefore=12,
            spaceAfter=6
        )
        body_style = ParagraphStyle(
            'Body',
            parent=styles['Normal'],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor('#334155')
        )

        elements = []
        elements.append(Paragraph("LogCluster — Intelligence & Anomaly Report", title_style))
        elements.append(Paragraph(f"Dataset: {data['dataset']['name']} ({data['dataset']['filename']}) | Generated: {data['report_generated_at']}", subtitle_style))
        elements.append(Spacer(1, 14))

        # Dataset Ingestion Summary Table
        elements.append(Paragraph("1. Ingestion & Preprocessing Summary", h2_style))
        ds = data['dataset']
        st = data['statistics']
        ingestion_data = [
            ["Metric", "Value", "Metric", "Value"],
            ["Total Events", str(ds['total_lines']), "Parsed Records", str(ds['parsed_count'])],
            ["Malformed Records", str(ds['malformed_count']), "Duplicate Count", str(ds['duplicate_count'])],
            ["Detected Format", ds['format'].upper(), "Discovered Clusters", str(st['cluster_count'])],
            ["Detected Anomalies", str(st['anomaly_count']), "Anomaly Rate", f"{st['anomaly_percentage']}%"]
        ]
        t = Table(ingestion_data, colWidths=[130, 130, 130, 130])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#0f172a')),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 12))

        # ML Model Evaluation Table
        elements.append(Paragraph("2. Unsupervised Machine Learning Metrics", h2_style))
        cl = data.get('latest_clustering')
        an = data.get('latest_anomaly_detection')
        
        ml_data = [
            ["Pipeline Stage", "Algorithm", "Primary Metrics", "Execution Time"]
        ]
        if cl:
            cl_metrics_str = f"Silhouette: {cl['metrics'].get('silhouette_score') or 'N/A'}, DB: {cl['metrics'].get('davies_bouldin_index') or 'N/A'}"
            ml_data.append(["Clustering", cl['algorithm'], cl_metrics_str, f"{cl['execution_time_ms']} ms"])
        else:
            ml_data.append(["Clustering", "Not Executed", "N/A", "N/A"])
            
        if an:
            an_metrics_str = f"Anomalies: {an['metrics'].get('anomalies_detected')} ({an['metrics'].get('anomaly_percentage')}%)"
            ml_data.append(["Anomaly Detection", an['algorithm'], an_metrics_str, f"{an['execution_time_ms']} ms"])
        else:
            ml_data.append(["Anomaly Detection", "Not Executed", "N/A", "N/A"])

        t2 = Table(ml_data, colWidths=[120, 120, 200, 80])
        t2.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f5f9')),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cbd5e1')),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
            ('TOPPADDING', (0, 0), (-1, -1), 4),
        ]))
        elements.append(t2)
        elements.append(Spacer(1, 12))

        # Top Suspicious Events
        elements.append(Paragraph("3. Top Ranked Suspicious Events", h2_style))
        anom_rows = [["Line", "Level", "Service", "Score", "Outlier Type", "Log Message Preview"]]
        for a in data.get('top_anomalies', [])[:8]:
            anom_rows.append([
                str(a['line']),
                a['level'],
                a['service'][:12],
                str(round(a['anomaly_score'], 3)),
                a['outlier_type'][:15],
                a['message'][:50] + ("..." if len(a['message']) > 50 else "")
            ])
            
        if len(anom_rows) > 1:
            t3 = Table(anom_rows, colWidths=[35, 45, 65, 45, 90, 240])
            t3.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#fee2e2')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#991b1b')),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 7.5),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#fca5a5')),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
                ('TOPPADDING', (0, 0), (-1, -1), 3),
            ]))
            elements.append(t3)
        else:
            elements.append(Paragraph("No anomalies detected or model has not been executed yet.", body_style))

        elements.append(Spacer(1, 14))
        elements.append(Paragraph("Disclaimer: Unsupervised anomaly detection identifies statistical outliers based on token distribution and density. It does not replace human domain expertise.", subtitle_style))

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()
