from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.embedding_service import EmbeddingService
from app.services.rule_evaluator import RuleEvaluator


class DocumentProcessor:
    max_retries = 3

    def __init__(self, db: Session):
        self.db = db
        self.embedding_service = EmbeddingService()
        self.rule_evaluator = RuleEvaluator()

    def process_next_job(self) -> dict | None:
        job = self._claim_next_job()
        if job is None:
            return None

        try:
            self._process_job(job.id, job.document_id)
        except Exception:
            self._mark_failed(job.id, job.document_id)
            raise

        return {
            "id": job.id,
            "document_id": job.document_id,
            "status": "completed",
        }

    def _claim_next_job(self):
        result = self.db.execute(
            text("""
            UPDATE jobs
            SET status = 'processing',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = (
                SELECT id
                FROM jobs
                WHERE status IN ('pending', 'failed')
                  AND retry_count < :max_retries
                ORDER BY created_at
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            RETURNING id, document_id, retry_count
            """),
            {"max_retries": self.max_retries},
        )
        job = result.fetchone()

        if job is None:
            self.db.commit()
            return None

        self.db.execute(
            text("""
            UPDATE documents
            SET status = 'processing'
            WHERE id = :document_id
            """),
            {"document_id": job.document_id},
        )
        self.db.commit()
        return job

    def _process_job(self, job_id: int, document_id: int):
        document = self._get_document(document_id)
        if document is None:
            raise ValueError("Document not found for job")

        embedding = self.embedding_service.generate_embedding(document["content"])
        self._store_document_embedding(
            document_id,
            document["tenant_id"],
            self.embedding_service.to_pgvector(embedding),
        )
        self._evaluate_rules(document)
        self._mark_completed(job_id, document_id)
        self.db.commit()

    def _get_document(self, document_id: int) -> dict | None:
        result = self.db.execute(
            text("""
            SELECT id, tenant_id, title, content, category_id, status, created_at
            FROM documents
            WHERE id = :document_id
            """),
            {"document_id": document_id},
        )
        row = result.fetchone()

        if row is None:
            return None

        return dict(row._mapping)

    def _store_document_embedding(
        self,
        document_id: int,
        tenant_id: int,
        embedding: str,
    ):
        self.db.execute(
            text("""
            UPDATE documents
            SET embedding = CAST(:embedding AS vector)
            WHERE id = :document_id AND tenant_id = :tenant_id
            """),
            {
                "document_id": document_id,
                "tenant_id": tenant_id,
                "embedding": embedding,
            },
        )

    def _evaluate_rules(self, document: dict):
        self.db.execute(
            text("""
            DELETE FROM rule_executions
            WHERE document_id = :document_id
            """),
            {"document_id": document["id"]},
        )

        result = self.db.execute(
            text("""
            SELECT id, conditions
            FROM rules
            WHERE tenant_id = :tenant_id AND enabled = TRUE
            ORDER BY id
            """),
            {"tenant_id": document["tenant_id"]},
        )

        rule_results = []
        for rule in result.fetchall():
            conditions = rule.conditions if isinstance(rule.conditions, dict) else {}
            matched = self.rule_evaluator.evaluate(conditions, document)
            rule_results.append(
                {
                    "rule_id": rule.id,
                    "document_id": document["id"],
                    "matched": matched,
                }
            )

        if not rule_results:
            return

        self.db.execute(
            text("""
            INSERT INTO rule_executions(rule_id, document_id, matched)
            VALUES(:rule_id, :document_id, :matched)
            """),
            rule_results,
        )

    def _mark_completed(self, job_id: int, document_id: int):
        self.db.execute(
            text("""
            UPDATE jobs
            SET status = 'completed',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :job_id
            """),
            {"job_id": job_id},
        )
        self.db.execute(
            text("""
            UPDATE documents
            SET status = 'completed'
            WHERE id = :document_id
            """),
            {"document_id": document_id},
        )

    def _mark_failed(self, job_id: int, document_id: int):
        self.db.rollback()
        self.db.execute(
            text("""
            UPDATE jobs
            SET status = 'failed',
                retry_count = retry_count + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = :job_id
            """),
            {"job_id": job_id},
        )
        self.db.execute(
            text("""
            UPDATE documents
            SET status = 'failed'
            WHERE id = :document_id
            """),
            {"document_id": document_id},
        )
        self.db.commit()
