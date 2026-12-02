"""Génère un trafic réaliste vers l'API (dépendances: stdlib uniquement)."""
import json
import random
import sys
import time
import urllib.error
import urllib.request

base = sys.argv[1]


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(base + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            raw = r.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError:
        return None


while True:
    try:
        action = random.choices(["create", "list", "done", "delete", "bad"], [3, 6, 2, 1, 1])[0]
        if action == "create":
            call("POST", "/tasks", {"title": f"tâche {random.randint(1, 9999)}"})
        elif action == "list":
            call("GET", "/tasks")
        elif action in ("done", "delete"):
            tasks = call("GET", "/tasks") or []
            if tasks:
                t = random.choice(tasks)
                if action == "done":
                    call("PATCH", f"/tasks/{t['id']}", {"done": True})
                else:
                    call("DELETE", f"/tasks/{t['id']}")
        else:
            call("PATCH", "/tasks/999999", {"done": True})  # génère des 404
    except Exception:
        pass
    time.sleep(random.uniform(0.05, 0.4))
