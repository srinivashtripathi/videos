#!/usr/bin/env python3
"""
Upload a rendered A8 Stickman video to YouTube via YouTube Data API v3 (OAuth2 refresh token).
Requires environment variables:
  YOUTUBE_CLIENT_ID
  YOUTUBE_CLIENT_SECRET
  YOUTUBE_REFRESH_TOKEN
"""

import argparse
import json
import os
import sys
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload MP4 to YouTube via Data API v3.")
    parser.add_argument("--video", required=True, help="Path to MP4 file")
    parser.add_argument("--title", required=True, help="YouTube video title (max 100 chars)")
    parser.add_argument("--description", default="", help="YouTube video description")
    parser.add_argument("--tags", default="stickman,animation,studio ghibli,explainer", help="Comma-separated tags")
    parser.add_argument("--category-id", default="27", help="YouTube category ID (27=Education, 24=Entertainment)")
    parser.add_argument("--privacy", default=os.environ.get("YOUTUBE_PRIVACY_STATUS", "public"), choices=["public", "unlisted", "private"])
    args = parser.parse_args()

    client_id = os.environ.get("YOUTUBE_CLIENT_ID")
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        print("Missing YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN", file=sys.stderr)
        return 1

    video_path = Path(args.video).resolve()
    if not video_path.exists():
        print(f"Video file not found: {video_path}", file=sys.stderr)
        return 1

    creds = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )

    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": args.title[:100],
            "description": args.description,
            "tags": [t.strip() for t in args.tags.split(",") if t.strip()],
            "categoryId": args.category_id,
        },
        "status": {
            "privacyStatus": args.privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response.get("id")
    print(json.dumps({
        "uploaded": True,
        "videoId": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "privacyStatus": args.privacy,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
