# Task API : CI/CD conteneurisée et observabilité

[![CI/CD](https://github.com/Ala012/cicd-docker-api/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/Ala012/cicd-docker-api/actions/workflows/ci-cd.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Grafana](https://img.shields.io/badge/Grafana-F46800?logo=grafana&logoColor=white)

Une API REST de gestion de tâches livrée par un pipeline CI/CD complet : chaque `git push` déclenche les tests, un scan de sécurité de l'image et sa publication. En exécution, l'API est supervisée par Prometheus et Grafana.

![Dashboard Grafana](docs/grafana-api.png)

## Architecture

```mermaid
flowchart LR
    dev[git push] --> gha[GitHub Actions]
    subgraph CI/CD
      gha --> lint[ruff + pytest] --> build[docker build] --> trivy[Scan Trivy<br/>CRITICAL/HIGH = échec] --> ghcr[(GHCR)]
    end
    subgraph Exécution
      api[FastAPI + SQLite] -- /metrics --> prom[Prometheus] --> graf[Grafana]
      traffic[générateur de trafic] --> api
    end
```

## Démarrage rapide

Prérequis : Docker Desktop.

```bash
git clone https://github.com/Ala012/cicd-docker-api.git && cd cicd-docker-api
docker compose --profile demo up --build
```

| Service | Adresse |
|---|---|
| API (Swagger) | http://localhost:8000/docs |
| Grafana | http://localhost:3000 (admin / admin), dashboard « Task API - Vue d'ensemble » |
| Prometheus | http://localhost:9090 |

Le profil `demo` lance un générateur de trafic qui crée, termine et supprime des tâches, et provoque quelques 404 pour alimenter le dashboard.

## API

| Méthode | Route | Rôle |
|---|---|---|
| `GET` | `/health` | état et version déployée |
| `POST` | `/tasks` | créer une tâche |
| `GET` | `/tasks` | lister les tâches |
| `PATCH` | `/tasks/{id}` | modifier le titre ou l'état |
| `DELETE` | `/tasks/{id}` | supprimer |
| `GET` | `/metrics` | métriques Prometheus |

## Pipeline CI/CD

[`.github/workflows/ci-cd.yml`](.github/workflows/ci-cd.yml)

1. **Qualité** : lint `ruff` et tests `pytest`.
2. **Build** : image Docker avec cache GitHub Actions ; le SHA du commit est injecté comme version (`/health` l'affiche).
3. **Sécurité** : Trivy bloque le pipeline si une vulnérabilité CRITICAL ou HIGH corrigeable est trouvée.
4. **Publication** : sur `main` uniquement, push vers `ghcr.io/ala012/task-api` (tags `sha` et `latest`).

## Observabilité

| Métrique | Type | Utilisation |
|---|---|---|
| `http_requests_total{method,path,status}` | Counter | débit et taux d'erreurs |
| `http_request_duration_seconds` | Histogram | latence p50, p95, p99 |
| `tasks_total{done}` | Gauge | indicateur métier |

Les routes inconnues sont regroupées sous `path="unmatched"`. Sans cela, chaque URL scannée par un robot créerait une nouvelle série dans Prometheus.

## Développement

```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS : source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check . && pytest -q
uvicorn app.main:app --reload
```

## Choix techniques

- **Conteneur durci** : utilisateur non-root, `HEALTHCHECK`, image `slim`.
- **SQLite sur volume** : les données survivent au redémarrage sans dépendre d'une base externe.
- **Dashboards versionnés** : Grafana est provisionné depuis `monitoring/` ; rien n'est configuré à la main.

## Suite

Ce service est déployé sur Kubernetes avec GitOps dans [kubernetes-gitops-iac](https://github.com/Ala012/kubernetes-gitops-iac).
