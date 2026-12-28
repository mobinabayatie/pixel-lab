import os
from contextlib import asynccontextmanager
from uuid import UUID, uuid4
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from redis import Redis
from starlette.concurrency import run_in_threadpool
from jobs import root, initialize, connect, process


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield


app = FastAPI(lifespan=lifespan)


@app.get('/api/health')
def health():
    try:
        with connect() as db:
            db.execute('SELECT 1')
        with Redis.from_url(os.environ['REDIS_URL'], socket_connect_timeout=2, socket_timeout=2) as client:
            client.ping()
    except Exception:
        raise HTTPException(503, 'Dependency unavailable')
    return {'status': 'ok'}


def enqueue(job):
    with connect() as db:
        db.execute("INSERT INTO jobs(id,status) VALUES (%s,'PENDING')", (job,))
    try:
        process.apply_async(args=[str(job)], retry=False)
    except Exception:
        with connect() as db:
            db.execute("UPDATE jobs SET status='FAILED' WHERE id=%s", (job,))
        raise HTTPException(503, 'Queue unavailable')


@app.post('/api/jobs', status_code=202)
async def upload(request: Request):
    job = uuid4()
    source = root / f'{job}.src'
    size = 0
    try:
        with source.open('xb') as file:
            async for chunk in request.stream():
                size += len(chunk)
                if size > 10 * 1024**2:
                    raise HTTPException(413, 'Max 10 MiB')
                file.write(chunk)
        if not size:
            raise HTTPException(400, 'Empty file')
        await run_in_threadpool(enqueue, job)
    except Exception:
        source.unlink(missing_ok=True)
        raise
    return {'id': job}


@app.get('/api/jobs/{job}')
def status(job: UUID):
    with connect() as db:
        row = db.execute('SELECT status FROM jobs WHERE id=%s', (job,)).fetchone()
    if not row:
        raise HTTPException(404, 'Unknown job')
    return {'id': job, 'status': row[0]}


@app.get('/api/jobs/{job}/download')
def download(job: UUID):
    if status(job)['status'] != 'COMPLETED':
        raise HTTPException(409, 'Not ready')
    return FileResponse(root / f'{job}.jpg', filename='compressed.jpg', media_type='image/jpeg')
