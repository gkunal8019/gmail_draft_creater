# gmail_draft_only.py
# pip install --upgrade google-api-python-client google-auth-httplib2 google-auth-oauthlib

import os
import sys
import base64
from email.message import EmailMessage

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# ─────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────
CREDENTIALS_FILE = "credentials.json"
TOKEN_FILE       = "token.json"
SCOPES           = ["https://www.googleapis.com/auth/gmail.compose"]

# ─────────────────────────────────────────
# READ TO, SUBJECT & BODY FROM TXT FILE
# ─────────────────────────────────────────
def read_draft_from_file(filepath):
    """
    Reads a .txt file and extracts To, Subject, and Body.

    Expected format:
    ─────────────────────────────
    To: recipient@example.com
    Subject: Your Subject Here

    Body line 1
    Body line 2
    ─────────────────────────────
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"\n❌ File '{filepath}' not found. Please check the path.\n")

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    lines = content.splitlines()

    # --- Extract To ---
    if not lines[0].lower().startswith("to:"):
        raise ValueError(
            "\n❌ Invalid format! First line must start with 'To:'\n"
            "Example:\n"
            "  To: recipient@example.com\n"
            "  Subject: Hello World\n\n"
            "  Body goes here...\n"
        )
    to_addr = lines[0][len("to:"):].strip()

    # --- Extract Subject ---
    if len(lines) < 2 or not lines[1].lower().startswith("subject:"):
        raise ValueError(
            "\n❌ Invalid format! Second line must start with 'Subject:'\n"
            "Example:\n"
            "  To: recipient@example.com\n"
            "  Subject: Hello World\n\n"
            "  Body goes here...\n"
        )
    subject = lines[1][len("subject:"):].strip()

    # --- Extract Body (everything after the first blank line) ---
    body_start = 2
    for i, line in enumerate(lines[2:], start=2):
        if line.strip() == "":
            body_start = i + 1
            break

    body = "\n".join(lines[body_start:]).strip()

    # --- Validate ---
    if not to_addr:
        raise ValueError("❌ 'To:' address is empty!")
    if not subject:
        raise ValueError("❌ 'Subject:' is empty!")
    if not body:
        raise ValueError("❌ Body is empty! Add content after the blank line.")

    return to_addr, subject, body

# ─────────────────────────────────────────
# AUTHENTICATION
# ─────────────────────────────────────────
def get_gmail_service():
    """Authenticates and returns an authorized Gmail service object."""
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            print("✅ Token refreshed.")
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(f"❌ Missing '{CREDENTIALS_FILE}'.")

            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            flow.redirect_uri = "urn:ietf:wg:oauth:2.0:oob"
            auth_url, _ = flow.authorization_url(prompt="consent")

            print("\n" + "=" * 60)
            print("🔐 AUTHENTICATION REQUIRED")
            print("=" * 60)
            print("1️⃣  Open this URL in your browser:\n")
            print(f"   {auth_url}\n")
            print("2️⃣  Sign in and copy the authorization code.")
            print("=" * 60)

            auth_code = input("\n📋 Paste the authorization code here: ").strip()
            flow.fetch_token(code=auth_code)
            creds = flow.credentials

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)

# ─────────────────────────────────────────
# CREATE DRAFT (SAVES ONLY — DOES NOT SEND)
# ─────────────────────────────────────────
def create_draft_only(service, to_addr, subject, body_text):
    message = EmailMessage()
    message["To"] = to_addr
    message["Subject"] = subject
    message.set_content(body_text)

    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()

    draft = service.users().drafts().create(
        userId="me",
        body={"message": {"raw": raw_message}}
    ).execute()

    return draft

# ─────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────
def main():
    print("📧 Gmail Draft Creator (Save-Only)")
    print("=" * 50)

    # Accept txt file path as argument or prompt user
    txt_file = "/content/draft.txt"

    try:
        # Step 1: Read To, Subject & Body from file
        to_addr, subject, body = read_draft_from_file(txt_file)

        print(f"\n📄 File loaded: {txt_file}")
        print(f"   To      : {to_addr}")
        print(f"   Subject : {subject}")
        print(f"   Body    : {body[:60]}{'...' if len(body) > 60 else ''}")

        # Step 2: Authenticate
        service = get_gmail_service()
        print("\n✅ Authenticated with Gmail")

        # Step 3: Create the draft
        draft = create_draft_only(service, to_addr, subject, body)

        print("\n✅ Draft created successfully!")
        print(f"   Draft ID : {draft['id']}")
        print(f"   To       : {to_addr}")
        print(f"   Subject  : {subject}")
        print("\n📬 Go to Gmail → Drafts to view it.")

    except (FileNotFoundError, ValueError) as e:
        print(e)
    except HttpError as e:
        print(f"\n❌ Gmail API Error: {e}")
    except Exception as e:
        print(f"\n❌ Unexpected Error: {e}")

if __name__ == "__main__":
    main()
