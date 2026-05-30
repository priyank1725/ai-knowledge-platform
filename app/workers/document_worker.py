import time

from app.db.database import SessionLocal
from app.services.document_processor import DocumentProcessor


def process_one_job() -> dict | None:
    db = SessionLocal()
    try:
        processor = DocumentProcessor(db)
        return processor.process_next_job()
    finally:
        db.close()


def run_forever(poll_interval_seconds: int = 5):
    while True:
        try:
            process_one_job()
        except Exception as exc:
            print(f"Document worker failed: {exc}")

        time.sleep(poll_interval_seconds)


if __name__ == "__main__":
    process_one_job()
