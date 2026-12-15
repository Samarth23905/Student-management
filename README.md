# GM University Student Management Portal - DevOps Project

Flask + Waitress app, Pytest suite, Docker, Docker Compose (Prometheus, Node Exporter, Grafana),
GitHub Actions CI, deployed on AWS EC2 (eu-north-1).

## Run locally
    python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    pytest -v
    python run.py                                          # http://localhost:5000

## Run the full stack
    docker compose up -d --build
    docker compose ps

| Service       | URL                            |
|---------------|--------------------------------|
| Portal        | http://localhost:5000          |
| Metrics       | http://localhost:5000/metrics  |
| Prometheus    | http://localhost:9090          |
| Node Exporter | http://localhost:9100/metrics  |
| Grafana       | http://localhost:3000 (admin / admin123) |

Sample roster: `sample_data/section_a.csv` (upload it on the portal).
Assumption to verify: USN format `1GM<yy><DEPT><nnn>`, e.g. 1GM23CS001 (edit `USN_PATTERN` in app/main.py).
