"""API de gestion de tâches, instrumentée pour Prometheus."""
import os
import sqlite3
import time
from contextlib import asynccontextmanager, contextmanager

from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Gauge, Histogram,
                               generate_latest)
from pydantic import BaseModel, Field

DB_PATH = os.getenv("DB_PATH", "tasks.db")

REQUESTS = Counter("http_requests_total", "Requêtes HTTP", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Latence des requêtes", ["path"])
TASKS_GAUGE = Gauge("tasks_total", "Nombre de tâches", ["done"])



@contextmanager
def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with db() as c:
        c.execute(
            "CREATE TABLE IF NOT EXISTS tasks ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0)"
        )


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None


def refresh_gauge() -> None:
    with db() as c:
        for done in (0, 1):
            n = c.execute("SELECT COUNT(*) FROM tasks WHERE done=?", (done,)).fetchone()[0]
            TASKS_GAUGE.labels(done=str(bool(done)).lower()).set(n)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    refresh_gauge()
    yield


app = FastAPI(title="Task API", version=os.getenv("APP_VERSION", "dev"), lifespan=lifespan)


@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    path = route.path if route else "unmatched"  # évite une série par URL inconnue
    if path != "/metrics":
        LATENCY.labels(path).observe(time.perf_counter() - start)
        REQUESTS.labels(request.method, path, response.status_code).inc()
    return response


@app.get("/health")
def health():
    return {"status": "ok", "version": app.version}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/tasks", status_code=201)
def create_task(task: TaskIn):
    with db() as c:
        cur = c.execute("INSERT INTO tasks(title) VALUES (?)", (task.title,))
        new_id = cur.lastrowid
    refresh_gauge()
    return {"id": new_id, "title": task.title, "done": False}


@app.get("/tasks")
def list_tasks():
    with db() as c:
        rows = c.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()
    return [{"id": r["id"], "title": r["title"], "done": bool(r["done"])} for r in rows]


@app.patch("/tasks/{task_id}")
def update_task(task_id: int, patch: TaskPatch):
    with db() as c:
        row = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Tâche introuvable")
        title = patch.title if patch.title is not None else row["title"]
        done = int(patch.done) if patch.done is not None else row["done"]
        c.execute("UPDATE tasks SET title=?, done=? WHERE id=?", (title, done, task_id))
    refresh_gauge()
    return {"id": task_id, "title": title, "done": bool(done)}


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int):
    with db() as c:
        cur = c.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        if cur.rowcount == 0:
            raise HTTPException(404, "Tâche introuvable")
    refresh_gauge()
