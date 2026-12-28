"""Capacity test: every simulated client sends its next request as soon as the last one returns.

    EARLYLIGHT_ADMIN_PASSWORD=... locust -f loadtest/locustfile.py --headless \
        --users 30 --spawn-rate 10 --run-time 60s --host http://localhost:8080

Raise the rate limits for the run (see .github/workflows/load-test.yml), or you measure the limiter.
"""

import os
from pathlib import Path

import requests
from locust import HttpUser, constant, events, task

SESSION: dict = {}
PICTURE = (Path(__file__).parent.parent / "frontend/public/examples/breast.png").read_bytes()
PATIENT = {"type": "BRCA", "age": 55, "sex": "female", "stage": "II"}


@events.test_start.add_listener
def sign_in(environment, **_):
    # One shared token: this measures the checks, not the sign-in limit.
    credentials = {"username": "admin", "password": os.environ["EARLYLIGHT_ADMIN_PASSWORD"]}
    response = requests.post(f"{environment.host}/api/v1/auth/login", json=credentials, timeout=15)
    response.raise_for_status()
    SESSION["headers"] = {"Authorization": f"Bearer {response.json()['access_token']}"}
    headers = SESSION["headers"] | {"Content-Type": "image/png"}
    address = f"{environment.host}/api/v1/analyse/breast"
    found = requests.post(address, data=PICTURE, headers=headers, timeout=60)
    found.raise_for_status()
    SESSION["receipt"] = found.json()["receipt"]  # the server keeps only what it said itself


class Client(HttpUser):
    wait_time = constant(0)

    @task(3)
    def picture(self):
        headers = SESSION["headers"] | {"Content-Type": "image/png"}
        self.client.post("/api/v1/analyse/breast", data=PICTURE, headers=headers)

    @task(3)
    def survival(self):
        self.client.post("/api/v1/outlook", json=PATIENT, headers=SESSION["headers"])

    @task(2)
    def worklist(self):
        self.client.get("/api/v1/cases", headers=SESSION["headers"])

    @task(1)
    def save_and_remove(self):
        body = {"title": "load", "receipt": SESSION["receipt"]}
        saved = self.client.post("/api/v1/cases", json=body, headers=SESSION["headers"])
        if saved.ok:  # what is added is taken away again
            path = f"/api/v1/cases/{saved.json()['id']}"
            self.client.delete(path, headers=SESSION["headers"], name="/api/v1/cases/{id}")

    @task(1)
    def models(self):
        self.client.get("/api/v1/models")
