"""Minimal Slack notifier used by the Airflow DAG on DQ failure."""
from __future__ import annotations

import json
import os

import requests


def post(text: str, webhook_url: str | None = None) -> bool:
    url = webhook_url or os.getenv("SLACK_WEBHOOK_URL")
    if not url:
        print("[slack] no webhook configured, skipping")
        return False
    resp = requests.post(url, data=json.dumps({"text": text}),
                         headers={"Content-Type": "application/json"}, timeout=10)
    return resp.status_code == 200
