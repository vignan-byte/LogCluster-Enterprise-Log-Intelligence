import gc
import json
import time
import uuid
import hashlib
from collections import OrderedDict
from typing import List, Dict, Any, Optional, Tuple, Callable
from sqlalchemy.orm import Session

from app.models.log_record import LogRecord
from app.models.experiment import MLExperiment
from app.models.versioned_results import ClusterAssignment, AnomalyResult, ProjectionResult
from app.ml.features.vectorizer import LogFeatureExtractor
from app.ml.clustering.kmeans_clusterer import KMeansClusterer
from app.ml.clustering.kmedoids_clusterer import KMedoidsClusterer
from app.ml.clustering.dbscan_clusterer import DBSCANClusterer
from app.ml.clustering.hierarchical_clusterer import HierarchicalClusterer
from app.ml.anomaly.isolation_forest import IsolationForestDetector
from app.ml.anomaly.local_outlier_factor import LOFDetector
from app.ml.anomaly.context_analyzer import LogContextAnalyzer
from app.ml.reduction.reducer import DimensionalityReducer
from app.ml.resource_limits import (
    validate_clustering_request_limits,
    validate_anomaly_request_limits,
    validate_visualization_request_limits,
    get_max_dataset_records_for_ml,
)
from app.schemas.clustering import (
    ClusteringRequest,
    ClusteringResponse,
    ElbowCurveResponse,
    ElbowPoint,
    KDistanceCurveResponse
)
from app.schemas.anomaly import AnomalyDetectionRequest, AnomalyDetectionResponse
from app.schemas.visualization import VisualizationRequest, VisualizationResponse, VisualizationPoint
from app.schemas.experiment import ComparisonMatrixResponse, ComparisonItem, ActivateExperimentResponse

class MLService:
    # Bounded LRU feature cache to prevent redundant re-vectorization and cap heap memory
    _feature_cache: "OrderedDict[Tuple[str, str, int, int], Tuple[Any, List[str]]]" = OrderedDict()
    _MAX_CACHE_SIZE: int = 2

    @staticmethod
    def get_dataset_fingerprint(records: List[LogRecord]) -> str:
        """Computes a deterministic SHA-256 fingerprint for dataset provenance and immutability verification."""
        h = hashlib.sha256()
        # Hash first 5000 records deterministically
        for r in records[:5000]:
            h.update(str(r.line_number).encode("utf-8"))
            h.update((r.raw_text or r.message or "").encode("utf-8"))
        return h.hexdigest()

    @staticmethod
    def _get_log_records(db: Session, dataset_id: str) -> List[LogRecord]:
        records = db.query(LogRecord)\
            .filter(LogRecord.dataset_id == dataset_id)\
            .order_by(LogRecord.line_number.asc())\
            .all()
        if not records:
            raise ValueError(f"No log records found for dataset: {dataset_id}")
        return records

    @classmethod
    def _extract_features(
        cls,
        records: List[LogRecord],
        feature_type: str = "word_tfidf",
        max_features: int = 1000
    ) -> Tuple[Any, List[str]]:
        if not records:
            return None, []

        cache_key = (
            records[0].dataset_id if records else "unknown",
            feature_type,
            max_features,
            len(records)
        )

        if cache_key in cls._feature_cache:
            cls._feature_cache.move_to_end(cache_key)
            return cls._feature_cache[cache_key]

        if feature_type == "template_tfidf":
            texts = [r.template or r.cleaned_text or r.message for r in records]
        else:
            texts = [r.cleaned_text or r.message for r in records]

        vectorizer = LogFeatureExtractor(
            feature_type=feature_type,
            max_features=max_features
        )
        X = vectorizer.fit_transform(texts)
        feature_names = vectorizer.get_feature_names()

        # Cache eviction
        if len(cls._feature_cache) >= cls._MAX_CACHE_SIZE:
            cls._feature_cache.popitem(last=False)
            gc.collect()

        cls._feature_cache[cache_key] = (X, feature_names)
        return X, feature_names

    @classmethod
    def run_clustering(
        cls,
        db: Session,
        dataset_id: str,
        req: ClusteringRequest,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> ClusteringResponse:
        effective_sample_limit = validate_clustering_request_limits(req)
        if progress_callback:
            progress_callback(10, "Loading dataset log records")
        records = cls._get_log_records(db, dataset_id)
        max_rows = get_max_dataset_records_for_ml()
        if len(records) > max_rows:
            raise ValueError(f"Dataset size ({len(records)}) exceeds server limit of {max_rows} logs.")
        dataset_fingerprint = cls.get_dataset_fingerprint(records)
        # End implicit read transaction cleanly before ML computation & progress writes
        db.rollback()

        # 1. Feature extraction (pure computation, zero DB locks held)
        if progress_callback:
            progress_callback(25, f"Extracting {req.feature_type} features (max {req.max_features})")
        X, feature_names = cls._extract_features(
            records,
            feature_type=req.feature_type,
            max_features=req.max_features
        )

        # 2. Select algorithm & fit (pure computation, zero DB locks held)
        algo = req.algorithm.lower()
        stability_score = None
        dendrogram_data = None

        if progress_callback:
            progress_callback(50, f"Fitting {algo.upper()} clustering model")

        if algo in ["kmeans", "minibatch_kmeans"]:
            use_minibatch = (algo == "minibatch_kmeans")
            clusterer = KMeansClusterer(
                n_clusters=req.n_clusters,
                use_minibatch=use_minibatch,
                batch_size=req.batch_size,
                random_state=req.random_state
            )
            res = clusterer.fit_predict(X, records, feature_names)
            # Evaluate stability on bounded sample if supported
            if 2 <= X.shape[0] <= 20000 and res.get("n_clusters", 0) >= 2:
                stab = KMeansClusterer.evaluate_cluster_stability(X, n_clusters=res["n_clusters"])
                stability_score = stab.get("mean_stability_score")
        elif algo == "kmedoids":
            clusterer = KMedoidsClusterer(
                n_clusters=req.n_clusters,
                random_state=req.random_state,
                max_samples=effective_sample_limit
            )
            res = clusterer.fit_predict(X, records, feature_names)
        elif algo == "dbscan":
            clusterer = DBSCANClusterer(
                eps=req.eps,
                min_samples=req.min_samples,
                max_samples=effective_sample_limit,
                approximate_assignment=bool(req.approximate)
            )
            res = clusterer.fit_predict(X, records, feature_names)
        elif algo == "hierarchical":
            clusterer = HierarchicalClusterer(
                n_clusters=req.n_clusters,
                linkage=req.linkage,
                max_samples=effective_sample_limit
            )
            res = clusterer.fit_predict(X, records, feature_names)
            dendrogram_data = res.get("dendrogram")
        else:
            raise ValueError(f"Unsupported clustering algorithm: {algo}")
        gc.collect()

        # 3. Validate cancellation/fencing and report progress BEFORE starting write transaction
        if progress_callback:
            progress_callback(85, "Persisting cluster assignments and updating active view")

        # 4. Atomic persistence transaction (NO progress_callback inside write lock!)
        exp_id = str(uuid.uuid4())
        metrics_dict = {
            "silhouette_score": res.get("silhouette_score"),
            "davies_bouldin_index": res.get("davies_bouldin_index"),
            "calinski_harabasz_index": res.get("calinski_harabasz_index"),
            "stability_score": stability_score,
            "n_clusters": res.get("n_clusters"),
            "noise_count": res.get("noise_count"),
            "noise_percentage": res.get("noise_percentage"),
            "sampling_ratio": res.get("sampling_ratio", 1.0),
            "cluster_summaries": res.get("cluster_summaries", [])
        }
        labels = res.get("labels", [])
        statuses = res.get("assignment_statuses", [])
        is_approx_flags = res.get("is_approximate_flags", [])

        assignments_to_insert = []
        record_updates = []
        for idx, rec in enumerate(records):
            lbl = labels[idx] if idx < len(labels) else None
            status = statuses[idx] if idx < len(statuses) else "ASSIGNED"
            approx = is_approx_flags[idx] if idx < len(is_approx_flags) else res.get("is_approximate", False)

            c_id = None
            if lbl is not None and lbl != -1:
                c_id = int(lbl)
            elif status == "NOISE":
                c_id = -1

            assignments_to_insert.append(ClusterAssignment(
                id=str(uuid.uuid4()),
                experiment_id=exp_id,
                dataset_id=dataset_id,
                log_record_id=rec.id,
                cluster_id=c_id,
                assignment_status=status,
                is_approximate=approx
            ))
            record_updates.append({
                "id": rec.id,
                "cluster_id": c_id,
                "cluster_algorithm": algo
            })

        try:
            db.query(MLExperiment)\
                .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "CLUSTERING")\
                .update({MLExperiment.is_active: False})

            experiment = MLExperiment(
                id=exp_id,
                dataset_id=dataset_id,
                task_type="CLUSTERING",
                algorithm=algo.upper(),
                parameters=json.dumps(req.model_dump()),
                metrics=json.dumps(metrics_dict),
                execution_time_ms=res.get("execution_time_ms", 0.0),
                sample_size=len(records),
                evaluated_samples=res.get("evaluated_samples", len(records)),
                is_approximate=res.get("is_approximate", False),
                sampling_ratio=res.get("sampling_ratio", 1.0),
                feature_type=req.feature_type,
                dataset_fingerprint=dataset_fingerprint,
                is_active=True,
                status="COMPLETED",
                summary_text=f"Discovered {res.get('n_clusters')} clusters ({res.get('evaluated_samples', len(records))}/{len(records)} evaluated, {res.get('noise_percentage')}% noise)."
            )
            db.add(experiment)
            db.flush()
            db.bulk_save_objects(assignments_to_insert)
            db.bulk_update_mappings(LogRecord, record_updates)
            db.commit()
        except Exception:
            db.rollback()
            raise

        # 5. Post-commit progress notification (non-fatal after durable commit)
        if progress_callback:
            try:
                progress_callback(100, "Clustering completed")
            except Exception as cb_err:
                import logging
                logging.getLogger("app.services.ml_service").warning(
                    f"Post-commit clustering progress callback failed for dataset {dataset_id}: {cb_err}"
                )

        return ClusteringResponse(
            dataset_id=dataset_id,
            experiment_id=exp_id,
            algorithm=algo,
            n_clusters=res["n_clusters"],
            evaluated_samples=res.get("evaluated_samples", len(records)),
            total_samples=len(records),
            sampling_ratio=res.get("sampling_ratio", 1.0),
            is_approximate=res.get("is_approximate", False),
            noise_count=res["noise_count"],
            noise_percentage=res["noise_percentage"],
            silhouette_score=res.get("silhouette_score"),
            davies_bouldin_index=res.get("davies_bouldin_index"),
            calinski_harabasz_index=res.get("calinski_harabasz_index"),
            stability_score=stability_score,
            execution_time_ms=res["execution_time_ms"],
            cluster_summaries=res["cluster_summaries"],
            metrics_notes=res.get("metrics_notes"),
            dendrogram=dendrogram_data
        )

    @classmethod
    def run_anomaly_detection(
        cls,
        db: Session,
        dataset_id: str,
        req: AnomalyDetectionRequest,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> AnomalyDetectionResponse:
        validate_anomaly_request_limits(req)
        if progress_callback:
            progress_callback(10, "Loading log records for anomaly analysis")
        records = cls._get_log_records(db, dataset_id)
        max_rows = get_max_dataset_records_for_ml()
        if len(records) > max_rows:
            raise ValueError(f"Dataset size ({len(records)}) exceeds server limit of {max_rows} logs.")
        dataset_fingerprint = cls.get_dataset_fingerprint(records)
        db.rollback()

        if progress_callback:
            progress_callback(25, f"Vectorizing logs with {req.feature_type}")
        X, _ = cls._extract_features(
            records,
            feature_type=req.feature_type,
            max_features=req.max_features
        )

        algo = req.algorithm.lower()
        if progress_callback:
            progress_callback(50, f"Evaluating anomaly model: {algo.upper()}")

        if algo == "isolation_forest":
            detector = IsolationForestDetector(
                contamination=req.contamination,
                random_state=req.random_state
            )
            res = detector.fit_predict(X, records)
        elif algo == "lof":
            detector = LOFDetector(
                n_neighbors=req.n_neighbors,
                contamination=req.contamination
            )
            res = detector.fit_predict(X, records)
        else:
            raise ValueError(f"Unsupported anomaly detection algorithm: {algo}")

        if progress_callback:
            progress_callback(75, "Enriching anomaly contexts and explanations")

        # Contextual attribution (pure in-memory computation)
        enriched = LogContextAnalyzer.enrich_anomalies(
            records,
            res["anomaly_scores"],
            res["is_anomaly"]
        )

        # Report persistence phase and check cancellation/fencing BEFORE opening write transaction
        if progress_callback:
            progress_callback(90, "Persisting anomaly results")

        exp_id = str(uuid.uuid4())
        metrics_dict = {
            "total_events": res["total_events"],
            "anomalies_detected": res["anomalies_detected"],
            "anomaly_percentage": res["anomaly_percentage"],
            "score_threshold": res["score_threshold"]
        }

        anomalies_to_insert = []
        record_updates = []
        for i, rec in enumerate(records):
            item = enriched[i] if i < len(enriched) else {
                "anomaly_score": 0.0,
                "is_anomaly": False,
                "outlier_type": None,
                "explanation": ""
            }
            expl = item.get("explanation") or f"Event categorized as {item.get('outlier_type', 'statistical_outlier')} (anomaly score: {round(float(item.get('anomaly_score', 0.0)), 3)})."
            anomalies_to_insert.append(AnomalyResult(
                id=str(uuid.uuid4()),
                experiment_id=exp_id,
                dataset_id=dataset_id,
                log_record_id=rec.id,
                anomaly_score=item["anomaly_score"],
                is_anomaly=item["is_anomaly"],
                evaluation_status="EVALUATED",
                outlier_type=item["outlier_type"],
                explanation=expl
            ))
            record_updates.append({
                "id": rec.id,
                "anomaly_score": item["anomaly_score"],
                "is_anomaly": item["is_anomaly"],
                "anomaly_algorithm": algo,
                "outlier_type": item["outlier_type"]
            })

        try:
            db.query(MLExperiment)\
                .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "ANOMALY")\
                .update({MLExperiment.is_active: False})

            experiment = MLExperiment(
                id=exp_id,
                dataset_id=dataset_id,
                task_type="ANOMALY",
                algorithm=algo.upper(),
                parameters=json.dumps(req.model_dump()),
                metrics=json.dumps(metrics_dict),
                execution_time_ms=res.get("execution_time_ms", 0.0),
                sample_size=len(records),
                evaluated_samples=len(records),
                is_approximate=False,
                sampling_ratio=1.0,
                feature_type=req.feature_type,
                dataset_fingerprint=dataset_fingerprint,
                is_active=True,
                status="COMPLETED",
                summary_text=f"Detected {res['anomalies_detected']} anomalies ({res['anomaly_percentage']}%) at threshold {res['score_threshold']}."
            )
            db.add(experiment)
            db.flush()
            db.bulk_save_objects(anomalies_to_insert)
            db.bulk_update_mappings(LogRecord, record_updates)
            db.commit()
        except Exception:
            db.rollback()
            raise

        if progress_callback:
            try:
                progress_callback(100, "Anomaly detection completed")
            except Exception as cb_err:
                import logging
                logging.getLogger("app.services.ml_service").warning(
                    f"Post-commit anomaly progress callback failed for dataset {dataset_id}: {cb_err}"
                )

        return AnomalyDetectionResponse(
            dataset_id=dataset_id,
            experiment_id=exp_id,
            algorithm=algo,
            total_events=res["total_events"],
            anomalies_detected=res["anomalies_detected"],
            anomaly_percentage=res["anomaly_percentage"],
            score_threshold=res["score_threshold"],
            execution_time_ms=res["execution_time_ms"],
            top_anomalies=res["top_anomalies"],
            severity_breakdown=res["severity_breakdown"],
            service_breakdown=res["service_breakdown"]
        )

    @classmethod
    def run_visualization(
        cls,
        db: Session,
        dataset_id: str,
        req: VisualizationRequest,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> VisualizationResponse:
        effective_limit = validate_visualization_request_limits(req)
        if progress_callback:
            progress_callback(10, "Fetching log records for projection")
        records = cls._get_log_records(db, dataset_id)
        max_rows = get_max_dataset_records_for_ml()
        if len(records) > max_rows:
            raise ValueError(f"Dataset size ({len(records)}) exceeds server limit of {max_rows} logs.")
        dataset_fingerprint = cls.get_dataset_fingerprint(records)
        db.rollback()

        if progress_callback:
            progress_callback(25, "Building vector space representation")
        texts = [r.cleaned_text or r.message for r in records]
        vectorizer = LogFeatureExtractor(max_features=1000)
        X = vectorizer.fit_transform(texts)

        method = req.method.lower()
        if progress_callback:
            progress_callback(50, f"Computing {method.upper()} 2D coordinates")

        if method == "svd":
            res = DimensionalityReducer.reduce_svd(
                X, records, sample_limit=effective_limit, random_state=req.random_state
            )
        elif method == "pca":
            res = DimensionalityReducer.reduce_pca_centered(
                X, records,
                max_samples=effective_limit,
                random_state=req.random_state
            )
        elif method == "tsne":
            res = DimensionalityReducer.reduce_tsne(
                X, records,
                perplexity=req.perplexity,
                sample_limit=effective_limit,
                random_state=req.random_state
            )
        elif method == "umap":
            res = DimensionalityReducer.reduce_umap(
                X, records,
                sample_limit=effective_limit,
                random_state=req.random_state
            )
        else:
            raise ValueError(f"Unsupported reduction method: {method}")
        gc.collect()

        # Report progress & validate cancellation/fencing BEFORE opening write transaction
        if progress_callback:
            progress_callback(90, "Persisting 2D projection coordinates")

        exp_id = str(uuid.uuid4())
        point_map = {p["id"]: (p["x"], p["y"]) for p in res["points"]}
        projections_to_insert = []
        record_updates = []
        for rec in records:
            if rec.id in point_map:
                x_val, y_val = point_map[rec.id]
                projections_to_insert.append(ProjectionResult(
                    id=str(uuid.uuid4()),
                    experiment_id=exp_id,
                    dataset_id=dataset_id,
                    log_record_id=rec.id,
                    x=x_val,
                    y=y_val,
                    reduction_method=method
                ))
                record_updates.append({
                    "id": rec.id,
                    "coord_x": x_val,
                    "coord_y": y_val,
                    "reduction_method": method
                })

        try:
            db.query(MLExperiment)\
                .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == "REDUCTION")\
                .update({MLExperiment.is_active: False})

            experiment = MLExperiment(
                id=exp_id,
                dataset_id=dataset_id,
                task_type="REDUCTION",
                algorithm=method.upper(),
                parameters=json.dumps(req.model_dump()),
                metrics=json.dumps({
                    "explained_variance_ratio": res.get("explained_variance_ratio"),
                    "total_variance_explained": res.get("total_variance_explained")
                }),
                execution_time_ms=res.get("execution_time_ms", 0.0),
                sample_size=len(records),
                evaluated_samples=len(res["points"]),
                is_approximate=len(res["points"]) < len(records),
                sampling_ratio=round(len(res["points"]) / len(records), 4) if len(records) > 0 else 1.0,
                dataset_fingerprint=dataset_fingerprint,
                is_active=True,
                status="COMPLETED",
                summary_text=f"Projected {len(res['points'])} points via {method.upper()} in {res['execution_time_ms']}ms."
            )
            db.add(experiment)
            db.flush()
            db.bulk_save_objects(projections_to_insert)
            db.bulk_update_mappings(LogRecord, record_updates)
            db.commit()
        except Exception:
            db.rollback()
            raise

        if progress_callback:
            try:
                progress_callback(100, "Visualization projection completed")
            except Exception as cb_err:
                import logging
                logging.getLogger("app.services.ml_service").warning(
                    f"Post-commit visualization progress callback failed for dataset {dataset_id}: {cb_err}"
                )

        return VisualizationResponse(
            dataset_id=dataset_id,
            experiment_id=exp_id,
            method=res["method"],
            total_points=res["total_points"],
            explained_variance_ratio=res.get("explained_variance_ratio"),
            total_variance_explained=res.get("total_variance_explained"),
            execution_time_ms=res["execution_time_ms"],
            points=[VisualizationPoint(**p) for p in res["points"]],
            method_note=res["method_note"]
        )

    @classmethod
    def compute_elbow(cls, db: Session, dataset_id: str, k_min: int = 2, k_max: int = 8) -> ElbowCurveResponse:
        records = cls._get_log_records(db, dataset_id)
        X, _ = cls._extract_features(records, max_features=500)
        start_time = time.time()
        curve = KMeansClusterer.compute_elbow_curve(X, k_min=k_min, k_max=k_max)
        duration_ms = (time.time() - start_time) * 1000.0

        best_k = 3
        best_sil = -1.0
        for pt in curve:
            s = pt.get("silhouette")
            if s is not None and s > best_sil:
                best_sil = s
                best_k = pt["k"]

        return ElbowCurveResponse(
            dataset_id=dataset_id,
            points=[ElbowPoint(k=p["k"], inertia=p["inertia"], silhouette=p.get("silhouette")) for p in curve],
            optimal_k=best_k,
            execution_time_ms=round(duration_ms, 2)
        )

    @classmethod
    def compute_k_distance(cls, db: Session, dataset_id: str, k: int = 4) -> KDistanceCurveResponse:
        records = cls._get_log_records(db, dataset_id)
        X, _ = cls._extract_features(records, max_features=500)
        start_time = time.time()
        curve = DBSCANClusterer.compute_k_distance_curve(X, k=k)
        duration_ms = (time.time() - start_time) * 1000.0

        return KDistanceCurveResponse(
            dataset_id=dataset_id,
            k=curve["k"],
            distances=curve["distances"],
            suggested_eps=curve["suggested_eps"],
            execution_time_ms=round(duration_ms, 2)
        )

    @classmethod
    def activate_experiment(
        cls,
        db: Session,
        dataset_id: str,
        experiment_id: str
    ) -> ActivateExperimentResponse:
        target_exp = db.query(MLExperiment)\
            .filter(MLExperiment.id == experiment_id, MLExperiment.dataset_id == dataset_id)\
            .first()
        if not target_exp:
            raise ValueError(f"Experiment {experiment_id} not found for dataset {dataset_id}")

        task_type = target_exp.task_type.upper()

        db.query(MLExperiment)\
            .filter(MLExperiment.dataset_id == dataset_id, MLExperiment.task_type == task_type)\
            .update({MLExperiment.is_active: False})
        target_exp.is_active = True

        records = cls._get_log_records(db, dataset_id)
        record_map = {r.id: r for r in records}
        updated_count = 0

        if task_type == "CLUSTERING":
            assignments = db.query(ClusterAssignment)\
                .filter(ClusterAssignment.experiment_id == experiment_id)\
                .all()
            for a in assignments:
                if a.log_record_id in record_map:
                    rec = record_map[a.log_record_id]
                    rec.cluster_id = a.cluster_id
                    rec.cluster_algorithm = target_exp.algorithm.lower()
                    updated_count += 1
        elif task_type == "ANOMALY":
            anomalies = db.query(AnomalyResult)\
                .filter(AnomalyResult.experiment_id == experiment_id)\
                .all()
            for an in anomalies:
                if an.log_record_id in record_map:
                    rec = record_map[an.log_record_id]
                    rec.anomaly_score = an.anomaly_score
                    rec.is_anomaly = an.is_anomaly
                    rec.anomaly_algorithm = target_exp.algorithm.lower()
                    rec.outlier_type = an.outlier_type
                    updated_count += 1
        elif task_type == "REDUCTION":
            projections = db.query(ProjectionResult)\
                .filter(ProjectionResult.experiment_id == experiment_id)\
                .all()
            for pr in projections:
                if pr.log_record_id in record_map:
                    rec = record_map[pr.log_record_id]
                    rec.coord_x = pr.x
                    rec.coord_y = pr.y
                    rec.reduction_method = pr.reduction_method.lower()
                    updated_count += 1

        db.commit()

        return ActivateExperimentResponse(
            dataset_id=dataset_id,
            experiment_id=experiment_id,
            task_type=task_type,
            algorithm=target_exp.algorithm,
            records_updated=updated_count,
            message=f"Activated experiment {experiment_id} ({target_exp.algorithm} {task_type}) and updated {updated_count} active log records."
        )

    @staticmethod
    def get_comparison_matrix(db: Session, dataset_id: str) -> ComparisonMatrixResponse:
        experiments = db.query(MLExperiment)\
            .filter(MLExperiment.dataset_id == dataset_id)\
            .order_by(MLExperiment.created_at.desc())\
            .all()

        items = []
        for exp in experiments:
            try:
                params = json.loads(exp.parameters) if exp.parameters else {}
            except Exception:
                params = {}
            try:
                metrics = json.loads(exp.metrics) if exp.metrics else {}
            except Exception:
                metrics = {}

            items.append(ComparisonItem(
                experiment_id=exp.id,
                algorithm=exp.algorithm,
                task_type=exp.task_type,
                parameters=params,
                metrics=metrics,
                execution_time_ms=exp.execution_time_ms,
                sample_size=exp.sample_size,
                evaluated_samples=exp.evaluated_samples,
                is_approximate=exp.is_approximate,
                is_active=exp.is_active,
                created_at=exp.created_at
            ))

        return ComparisonMatrixResponse(
            dataset_id=dataset_id,
            experiments=items
        )
