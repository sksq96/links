#!/usr/bin/env python3
import os, json, pickle, base64, re, sys
import httpx
from datetime import datetime, timedelta
from dateutil.parser import parse as parse_date
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
CONVEX_URL = os.getenv('NEXT_PUBLIC_CONVEX_URL') or os.getenv('CONVEX_URL')

def get_credentials():
    creds = None
    token_path = os.path.join(os.path.dirname(__file__), '..', 'token.pickle')
    creds_path = os.path.join(os.path.dirname(__file__), '..', 'credentials.json')
    if os.path.exists(token_path):
        with open(token_path, 'rb') as token:
            creds = pickle.load(token)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, 'wb') as token:
            pickle.dump(creds, token)
    return creds

def extract_link_from_body(message_body):
    link = message_body.strip()\
        .replace('Thanks,\r\nShubham', '')\
        .replace("Thanks and regards,\r\nShubham Chandel", "")\
        .replace("Thanks and Regards,\r\n\r\nShubham Chandel\r\nNew York University", "")\
        .replace("-- \r\nThis message (including any attachments) contains confidential information \r\nintended for a specific individual and purpose, and is protected by law. If \r\nyou are not the intended recipient, you should delete this message and are \r\nhereby notified that any disclosure, copying, or distribution of this \r\nmessage, or the taking of any action based on it, is strictly prohibited.", "")
    link = link.replace("<", "").replace(">", "").replace("\r\n", " ").strip()
    url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+(?:[/?#][^\s<>"{}|\\^`\[\]]*)?'
    urls = re.findall(url_pattern, link)
    return urls[0] if urls else link

def get_recent_emails(service, labels, days_back=7):
    emails = []
    date_after = (datetime.now() - timedelta(days=days_back)).strftime('%Y/%m/%d')
    query = f'after:{date_after}'
    for label in labels:
        results = service.users().messages().list(userId='me', labelIds=[label], maxResults=500, q=query).execute()
        messages = results.get('messages', [])
        emails.extend(messages)
        while 'nextPageToken' in results:
            results = service.users().messages().list(userId='me', labelIds=[label], pageToken=results['nextPageToken'], maxResults=500, q=query).execute()
            emails.extend(results.get('messages', []))
        print(f"Found {len(emails)} emails from last {days_back} days in {label}")
    return emails

def process_email(service, email_id):
    try:
        msg = service.users().messages().get(userId='me', id=email_id).execute()
        payload = msg['payload']
        headers = {h['name']: h['value'] for h in payload['headers']}
        subject = headers.get('Subject', '')
        date = headers.get('Date', '')

        message_body = ""
        try:
            if 'parts' in payload:
                for part in payload['parts']:
                    if part['mimeType'] == 'text/plain':
                        message_body = base64.urlsafe_b64decode(part['body']['data']).decode('utf-8')
                        break
            elif payload.get('body', {}).get('data'):
                message_body = base64.urlsafe_b64decode(payload['body']['data']).decode('utf-8')
        except Exception as e:
            print(f"Error decoding email body: {e}")
            return None

        if not message_body or "intended for a specific individual and purpose" in message_body:
            return None

        link = extract_link_from_body(message_body)
        if not link or len(link.split()) > 5 or len(link) > 500:
            return None

        return {'subject': subject, 'date': date, 'link': link, 'gmail_id': email_id}
    except Exception as e:
        print(f"Error processing email {email_id}: {e}")
        return None

def convex_mutation(name, args):
    """Call a Convex mutation via HTTP API"""
    r = httpx.post(f"{CONVEX_URL}/api/mutation", json={"path": name, "args": args})
    r.raise_for_status()
    return r.json()

def sync_emails_to_convex(days_back=7):
    if not CONVEX_URL:
        print("Error: Set NEXT_PUBLIC_CONVEX_URL or CONVEX_URL env var")
        return

    print(f"Using Convex URL: {CONVEX_URL}")
    print("Connecting to Gmail...")
    creds = get_credentials()
    service = build('gmail', 'v1', credentials=creds)

    print(f"Fetching emails from last {days_back} days...")
    recent_emails = get_recent_emails(service, ['INBOX'], days_back)
    if not recent_emails:
        print("No emails found")
        return

    print(f"Processing {len(recent_emails)} emails...")
    batch = []
    skipped = 0

    for i, email in enumerate(recent_emails):
        if i % 50 == 0:
            print(f"Progress: {i}/{len(recent_emails)}")
        email_data = process_email(service, email['id'])
        if not email_data:
            continue

        ogdate = None
        if email_data['date']:
            try:
                ogdate = parse_date(email_data['date']).isoformat()
            except:
                pass

        batch.append({
            'title': email_data['subject'],
            'link': email_data['link'],
            'ogdate': ogdate,
            'gmail_id': email_data['gmail_id'],
        })

        # Send in batches of 50 (Convex mutation size limits)
        if len(batch) >= 50:
            result = convex_mutation("links:insertBatch", {"items": batch})
            added = result.get("value", 0)
            print(f"Batch: {added} new links added")
            batch = []

    # Send remaining
    if batch:
        result = convex_mutation("links:insertBatch", {"items": batch})
        added = result.get("value", 0)
        print(f"Batch: {added} new links added")

    print("Sync complete!")

if __name__ == '__main__':
    days_back = 7
    if len(sys.argv) > 1:
        try:
            days_back = int(sys.argv[1])
        except:
            print("Usage: python sync_emails_to_convex.py [days_back]")
            sys.exit(1)
    sync_emails_to_convex(days_back)
