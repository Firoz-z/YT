"""
Run this ONCE locally to obtain your YouTube OAuth refresh token.

Steps:
  1. Go to https://console.cloud.google.com/
  2. Create a project → enable "YouTube Data API v3"
  3. Credentials → Create → OAuth client ID → Desktop app
  4. Download the JSON file and save it as  client_secret.json  in this folder
  5. Run:  python setup_oauth.py
  6. A browser window will open — sign in and grant access
  7. Copy the three values printed at the end into your GitHub repo Secrets
"""
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",   # needed for playlist management
]

flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
creds = flow.run_local_server(port=0)

print("\n=== Add these three values to GitHub → Settings → Secrets ===\n")
print(f"YOUTUBE_CLIENT_ID={creds.client_id}")
print(f"YOUTUBE_CLIENT_SECRET={creds.client_secret}")
print(f"YOUTUBE_REFRESH_TOKEN={creds.refresh_token}")
print("\nDone — you can delete client_secret.json now.\n")
