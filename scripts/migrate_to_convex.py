#!/usr/bin/env python3
"""One-time migration: load links.jsonl into Convex"""
import json, os, httpx
from dateutil.parser import parse as parse_date
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'client', '.env.local'))

CONVEX_URL = os.getenv('NEXT_PUBLIC_CONVEX_URL')

def convex_mutation(name, args):
    r = httpx.post(f"{CONVEX_URL}/api/mutation", json={"path": name, "args": args})
    r.raise_for_status()
    return r.json()

def main():
    if not CONVEX_URL:
        print("Error: NEXT_PUBLIC_CONVEX_URL not set")
        return

    jsonl_path = os.path.join(os.path.dirname(__file__), '..', 'links.jsonl')
    with open(jsonl_path) as f:
        items = [json.loads(line) for line in f if line.strip()]

    print(f"Migrating {len(items)} links to Convex ({CONVEX_URL})...")

    total_added = 0
    batch = []
    for i, item in enumerate(items):
        ogdate = None
        if item.get('date'):
            try:
                ogdate = parse_date(item['date']).isoformat()
            except:
                pass

        batch.append({
            'title': item.get('subject', item.get('title', item['link'])),
            'link': item['link'],
            'ogdate': ogdate,
        })

        if len(batch) >= 50:
            result = convex_mutation("links:insertBatch", {"items": batch})
            added = result.get("value", 0)
            total_added += added
            print(f"  {i+1}/{len(items)} processed, {added} new in this batch")
            batch = []

    if batch:
        result = convex_mutation("links:insertBatch", {"items": batch})
        added = result.get("value", 0)
        total_added += added
        print(f"  {len(items)}/{len(items)} processed, {added} new in this batch")

    print(f"\nDone! {total_added} links added to Convex.")

if __name__ == '__main__':
    main()
