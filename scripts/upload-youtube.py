#!/usr/bin/env python3
"""
Upload an approved documentary video to YouTube via YouTube Data API v3 (OAuth2 refresh token).

Enforces a strict Human Approval Gate before uploading:
  1. Valid metadata.json (--metadata-json /renders/{video_id}/metadata.json)
  2. metadata["approval_status"] == "approved"
  3. verification_summary["requires_human_review"] is False (or --human-approved-flagged is explicitly passed)
  4. qc_report.json exists and passed == True
"""

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def resolve_repo_path(raw_path: str | None, fallback: Path) -> Path:
    if not raw_path:
        return fallback
    p = Path(raw_path)
    return p if p.is_absolute() else (REPO_ROOT / p)


def load_json_safe(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def enforce_approval_gate(
    metadata_path: Path,
    human_approved_flagged: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if not metadata_path.exists():
        raise PermissionError(
            f"HUMAN APPROVAL GATE BLOCKED: metadata.json not found at {metadata_path}. "
            "Run the pipeline (Steps A-D) first and pass --metadata-json renders/<video_id>/metadata.json."
        )

    metadata = load_json_safe(metadata_path)
    video_id = str(metadata.get("video_id") or metadata_path.parent.name)

    approval_status = metadata.get("approval_status")
    if approval_status != "approved":
        raise PermissionError(
            f"HUMAN APPROVAL GATE BLOCKED: metadata.json approval_status is '{approval_status}' "
            f"(expected 'approved'). Review final.mp4, captions.srt, qc_report.json, and verification notes "
            f"before setting approval_status='approved' in {metadata_path}."
        )

    # Cross-check verification_summary from both metadata.json and scripts/{video_id}.json (strict OR)
    paths = metadata.get("paths") if isinstance(metadata.get("paths"), dict) else {}
    script_path = resolve_repo_path(paths.get("script"), REPO_ROOT / "scripts" / f"{video_id}.json")
    meta_vs = metadata.get("verification_summary") if isinstance(metadata.get("verification_summary"), dict) else {}
    script_vs: dict[str, Any] = {}
    if script_path.exists():
        script_data = load_json_safe(script_path)
        if isinstance(script_data.get("verification_summary"), dict):
            script_vs = script_data["verification_summary"]

    has_vs = ("requires_human_review" in meta_vs) or ("requires_human_review" in script_vs)
    if not has_vs:
        raise PermissionError(
            "HUMAN APPROVAL GATE BLOCKED: verification_summary.requires_human_review is missing. "
            f"Ensure Step A & Step D completed cleanly for {video_id}."
        )

    flagged_count = max(int(meta_vs.get("flagged_count") or 0), int(script_vs.get("flagged_count") or 0))
    requires_review = bool(meta_vs.get("requires_human_review")) or bool(script_vs.get("requires_human_review")) or flagged_count > 0
    if requires_review and not human_approved_flagged:
        raise PermissionError(
            f"HUMAN APPROVAL GATE BLOCKED: verification_summary.requires_human_review is true "
            f"(flagged_count={flagged_count}). "
            f"Audit flagged claims in {script_path} and pass --human-approved-flagged only after explicit human sign-off."
        )

    # Enforce QC pass
    qc_path = resolve_repo_path(paths.get("qc_report"), metadata_path.parent / "qc_report.json")
    if not qc_path.exists():
        raise PermissionError(
            f"HUMAN APPROVAL GATE BLOCKED: qc_report.json not found at {qc_path}. Run Step D before uploading."
        )

    qc_report = load_json_safe(qc_path)
    qc_passed = bool(qc_report.get("passed") is True and qc_report.get("qc_passed", True) is True)
    if metadata.get("qc_passed") is False:
        qc_passed = False
    if isinstance(metadata.get("qc_report"), dict) and metadata["qc_report"].get("passed") is False:
        qc_passed = False
    meta_qc_summary = metadata.get("qc_summary")
    if isinstance(meta_qc_summary, dict) and meta_qc_summary.get("passed") is not True:
        qc_passed = False

    if not qc_passed:
        failed_checks = [k for k, v in (qc_report.get("checks") or {}).items() if not v]
        raise PermissionError(
            f"HUMAN APPROVAL GATE BLOCKED: Automated QC failed for {video_id} "
            f"(failed checks: {failed_checks or 'see qc_report.json'}). Fix issues and re-run Step D."
        )

    return metadata, qc_report


def extract_seo_fields(
    args: argparse.Namespace,
    metadata: dict[str, Any],
) -> tuple[str, str, list[str], str]:
    title = args.title
    description = args.description
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    category_id = args.category_id

    sources: list[dict[str, Any]] = []
    if isinstance(metadata.get("seo"), dict):
        sources.append(metadata["seo"])
    sources.append(metadata)
    if args.seo_json and Path(args.seo_json).exists():
        sources.append(load_json_safe(Path(args.seo_json)))

    for src in sources:
        if src.get("title"):
            title = str(src["title"])
        if src.get("description"):
            description = str(src["description"])
        if isinstance(src.get("tags"), list) and src["tags"]:
            tags = [str(t).strip() for t in src["tags"] if str(t).strip()]
        hashtags = src.get("hashtags") or []
        if isinstance(hashtags, list) and hashtags and not any(str(h) in description for h in hashtags):
            description = f"{description}\n\n{' '.join(str(h) for h in hashtags)}".strip()
        if src.get("categoryId"):
            category_id = str(src["categoryId"])

    if not description and metadata.get("topic"):
        description = str(metadata["topic"])
    if title == "Documentary Video" and metadata.get("topic"):
        title = str(metadata["topic"])

    return title, description, tags, category_id


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload approved documentary MP4 to YouTube via Data API v3.")
    parser.add_argument("--metadata-json", help="Path to renders/<video_id>/metadata.json (required for approval gate)")
    parser.add_argument("--video", help="Path to MP4 file (defaults to paths.final_mp4 in metadata.json)")
    parser.add_argument("--seo-json", help="Optional path to external seo.json override")
    parser.add_argument("--title", default="Documentary Video", help="YouTube video title (max 100 chars)")
    parser.add_argument("--description", default="", help="YouTube video description")
    parser.add_argument("--tags", default="documentary,facts,science,space,world history,education", help="Comma-separated tags")
    parser.add_argument("--category-id", default="27", help="YouTube category ID (27=Education, 24=Entertainment)")
    parser.add_argument("--privacy", default=os.environ.get("YOUTUBE_PRIVACY_STATUS", "public"), choices=["public", "unlisted", "private"])
    parser.add_argument(
        "--human-approved-flagged",
        action="store_true",
        help="Explicit human override allowing upload when verification_summary.requires_human_review is true",
    )
    args = parser.parse_args()

    metadata_path: Path | None = None
    if args.metadata_json:
        metadata_path = Path(args.metadata_json).resolve()
    elif args.video:
        candidate = Path(args.video).resolve().parent / "metadata.json"
        if candidate.exists():
            metadata_path = candidate

    if metadata_path is None:
        print(
            "HUMAN APPROVAL GATE BLOCKED: --metadata-json renders/<video_id>/metadata.json is required. "
            "Refusing to upload without verified human approval and QC report.",
            file=sys.stderr,
        )
        return 1

    try:
        metadata, _ = enforce_approval_gate(metadata_path, args.human_approved_flagged)
    except PermissionError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    paths = metadata.get("paths") if isinstance(metadata.get("paths"), dict) else {}
    video_path = Path(args.video).resolve() if args.video else resolve_repo_path(
        paths.get("final_mp4"),
        metadata_path.parent / "final.mp4",
    ).resolve()

    if not video_path.exists():
        print(f"Video file not found: {video_path}", file=sys.stderr)
        return 1

    client_id = os.environ.get("YOUTUBE_CLIENT_ID")
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET")
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN")

    if not all([client_id, client_secret, refresh_token]):
        print("Missing YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN", file=sys.stderr)
        return 1

    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError as exc:
        print(
            f"Missing Google API client packages ({exc}). Install with: "
            "pip install google-api-python-client google-auth",
            file=sys.stderr,
        )
        return 1

    title, description, tags, category_id = extract_seo_fields(args, metadata)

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
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:25],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": args.privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    try:
        response = None
        while response is None:
            _, response = request.next_chunk()
    except Exception as exc:  # googleapiclient.errors.HttpError, network, auth, etc.
        print(f"YouTube upload failed for {video_path}: {exc}", file=sys.stderr)
        return 1

    yt_video_id = response.get("id")
    yt_url = f"https://www.youtube.com/watch?v={yt_video_id}"

    # Optional custom thumbnail upload if thumbnail.png exists
    thumb_path = resolve_repo_path(paths.get("thumbnail_png"), metadata_path.parent / "thumbnail.png").resolve()
    thumbnail_uploaded = False
    if yt_video_id and thumb_path.exists():
        try:
            thumb_media = MediaFileUpload(str(thumb_path), mimetype="image/png")
            youtube.thumbnails().set(videoId=yt_video_id, media_body=thumb_media).execute()
            thumbnail_uploaded = True
        except Exception as exc:
            print(f"Warning: thumbnail upload skipped ({exc})", file=sys.stderr)

    metadata["published"] = True
    metadata["ready_for_upload"] = True
    metadata["youtube_video_id"] = yt_video_id
    metadata["youtube_url"] = yt_url
    metadata["published_at"] = utc_now_iso()
    metadata["human_approved_flagged"] = bool(args.human_approved_flagged)
    metadata_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "uploaded": True,
        "videoId": yt_video_id,
        "url": yt_url,
        "title": body["snippet"]["title"],
        "privacyStatus": args.privacy,
        "thumbnailUploaded": thumbnail_uploaded,
        "metadataJson": str(metadata_path),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
