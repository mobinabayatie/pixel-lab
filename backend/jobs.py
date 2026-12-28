import os
from pathlib import Path
from uuid import UUID, uuid4
import psycopg
from celery import Celery
from imaging import compress

root = Path(os.getenv('DATA_DIR', '/data'))
queue = Celery('jobs', broker=os.environ['REDIS_URL'])
queue.conf.update(task_acks_late=True, worker_prefetch_multiplier=1,
                  task_reject_on_worker_lost=True, broker_connection_retry_on_startup=True,
                  broker_transport_options={'visibility_timeout': 300})


def connect():
    return psycopg.connect(os.environ['DATABASE_URL'], connect_timeout=3)


def initialize():
    root.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS jobs (id uuid PRIMARY KEY, status text NOT NULL, created timestamptz DEFAULT now())')


@queue.task(bind=True, autoretry_for=(psycopg.OperationalError,), retry_backoff=True, max_retries=None)
def process(self, key):
    job = UUID(key)
    with connect() as db:
        if not db.execute("UPDATE jobs SET status='PROCESSING' WHERE id=%s AND status IN ('PENDING','PROCESSING')", (job,)).rowcount:
            return
    tmp = root / f'{job}.{uuid4()}.tmp'
    try:
        compress(root / f'{job}.src', tmp)
        tmp.replace(root / f'{job}.jpg')
        status = 'COMPLETED'
    except Exception:
        status = 'FAILED'
    finally:
        tmp.unlink(missing_ok=True)
    with connect() as db:
        db.execute('UPDATE jobs SET status=%s WHERE id=%s AND status=%s', (status, job, 'PROCESSING'))


def cleanup():
    with connect() as db:
        rows = db.execute("DELETE FROM jobs WHERE created < now() - interval '24 hours' AND status IN ('COMPLETED','FAILED') RETURNING id")
        for (job,) in rows:
            for path in root.glob(f'{job}.*'):
                path.unlink(missing_ok=True)


if __name__ == '__main__':
    cleanup()
