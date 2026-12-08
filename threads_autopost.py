"""
Threads auto-poster. Reads posts.csv and publishes every post whose time has come.

posts.csv columns:
  scheduled_at  - "2026-12-10 09:00" in Malaysia time (Asia/Kuala_Lumpur)
  text          - post copy (max 500 characters)
  image_url     - optional, PUBLIC jpg/png URL (leave blank for text-only)
  topic_tag     - optional, one topic tag without '#'
  status        - leave blank; script writes "posted" or "error: ..."
  post_id       - filled in by the script

Commands:
  python threads_autopost.py            # publish due posts
  python threads_autopost.py --dry-run  # show what would post, publish nothing
  python threads_autopost.py --refresh  # refresh the long-lived token (prints new token)
  python threads_autopost.py --now "Hello Threads"   # post one thing immediately
"""
import argparse
import csv
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

BASE = "https://graph.threads.net/v1.0"
TZ = ZoneInfo(os.environ.get("POST_TIMEZONE", "Asia/Kuala_Lumpur"))
CSV_PATH = os.environ.get("POSTS_CSV", "posts.csv")
MAX_PER_RUN = int(os.environ.get("MAX_POSTS_PER_RUN", "3"))  # avoid spam-like bursts
FIELDS = ["scheduled_at", "text", "image_url", "topic_tag", "status", "post_id"]


def env(name):
    val = os.environ.get(name)
    if not val:
        sys.exit(f"Missing environment variable {name}")
    return val


def api(method, path, **params):
    params["access_token"] = env("THREADS_ACCESS_TOKEN")
    r = requests.request(method, f"{BASE}{path}", data=params if method == "POST" else None,
                         params=params if method == "GET" else None, timeout=60)
    data = r.json()
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(data.get("error", {}).get("message", r.text))
    return data


def wait_until_ready(container_id, tries=12):
    """Image/video containers need processing before publishing."""
    for _ in range(tries):
        status = api("GET", f"/{container_id}", fields="status,error_message")
        if status.get("status") == "FINISHED":
            return
        if status.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Container {status.get('status')}: {status.get('error_message')}")
        time.sleep(5)
    raise RuntimeError("Container not ready after 60s")


def publish(text, image_url="", topic_tag=""):
    if len(text) > 500:
        raise ValueError(f"Text is {len(text)} chars; Threads max is 500")
    user_id = os.environ.get("THREADS_USER_ID") or "me"
    payload = {"text": text}
    if topic_tag:
        payload["topic_tag"] = topic_tag.lstrip("#")
    if image_url:
        payload.update(media_type="IMAGE", image_url=image_url)
    else:
        payload["media_type"] = "TEXT"

    container = api("POST", f"/{user_id}/threads", **payload)["id"]
    if image_url:
        wait_until_ready(container)
    else:
        time.sleep(2)
    return api("POST", f"/{user_id}/threads_publish", creation_id=container)["id"]


def refresh_token():
    r = requests.get("https://graph.threads.net/refresh_access_token", params={
        "grant_type": "th_refresh_token",
        "access_token": env("THREADS_ACCESS_TOKEN")}, timeout=30)
    data = r.json()
    if "access_token" not in data:
        sys.exit(f"Refresh failed: {data}")
    print(data["access_token"])  # printed alone so CI can capture it
    print(f"Valid for {data.get('expires_in', 0) // 86400} days", file=sys.stderr)


def run_queue(dry_run=False):
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    now = datetime.now(TZ)
    posted = 0

    for row in rows:
        for k in FIELDS:
            row.setdefault(k, "")
        if row["status"].strip() or not row["text"].strip():
            continue
        try:
            when = datetime.strptime(row["scheduled_at"].strip(), "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        except ValueError:
            row["status"] = "error: bad date format, use YYYY-MM-DD HH:MM"
            continue
        if when > now:
            continue
        if posted >= MAX_PER_RUN:
            print("Hit MAX_POSTS_PER_RUN; the rest will go next run.")
            break

        preview = row["text"][:60].replace("\n", " ")
        if dry_run:
            print(f"[DRY RUN] would post ({row['scheduled_at']}): {preview}...")
            posted += 1
            continue
        try:
            row["post_id"] = publish(row["text"], row["image_url"].strip(), row["topic_tag"].strip())
            row["status"] = f"posted {now:%Y-%m-%d %H:%M}"
            print(f"Posted {row['post_id']}: {preview}...")
            posted += 1
            time.sleep(10)
        except Exception as e:  # keep going with the rest of the queue
            row["status"] = f"error: {e}"[:200]
            print(f"FAILED: {preview}... -> {e}")

    if not dry_run:
        with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    print(f"Done. {posted} post(s) {'would be ' if dry_run else ''}published.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--refresh", action="store_true")
    p.add_argument("--now", metavar="TEXT")
    a = p.parse_args()
    if a.refresh:
        refresh_token()
    elif a.now:
        print("Posted:", publish(a.now))
    else:
        run_queue(a.dry_run)
