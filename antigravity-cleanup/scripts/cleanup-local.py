#!/usr/bin/env python3
"""Audit, archive, and clean up local Antigravity profile data and conversations.

Safe by default: mutating commands run in dry-run mode unless ``--apply`` is
explicitly provided, and the active ``$ANTIGRAVITY_CONVERSATION_ID`` is always
excluded. Never touches Gemini consumer web data.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sys
import time
import urllib.error
import urllib.request
from typing import Any


PROTECTED_ENV_KEY = "ANTIGRAVITY_CONVERSATION_ID"
LS_ADDR_ENV_KEY = "ANTIGRAVITY_LS_ADDRESS"
CSRF_ENV_KEY = "ANTIGRAVITY_CSRF_TOKEN"

PROFILE_SUBDIRS = (
    "brain",
    "conversations",
    "annotations",
    "context_state",
    "browser_recordings",
)


@dataclass(frozen=True)
class DirStats:
    """Disk usage and entry counts for a local Antigravity subdirectory."""

    name: str
    exists: bool
    entries: int
    files: int
    total_bytes: int


def format_bytes(num_bytes: int) -> str:
    """Format a byte count into a human-readable string."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{num_bytes} B"


def measure_path(path: Path) -> tuple[int, int]:
    """Return ``(file_count, total_bytes)`` recursively under ``path``."""
    if not path.exists():
        return (0, 0)
    if path.is_file() or path.is_symlink():
        try:
            return (1, path.lstat().st_size)
        except OSError:
            return (1, 0)
    file_count = 0
    total_bytes = 0
    for root, _, filenames in os.walk(path, followlinks=False):
        for fname in filenames:
            file_count += 1
            try:
                total_bytes += (Path(root) / fname).lstat().st_size
            except OSError:
                pass
    return (file_count, total_bytes)


def get_latest_mtime(path: Path) -> float:
    """Return the newest modification timestamp of ``path`` or its descendants."""
    try:
        newest = path.lstat().st_mtime
    except OSError:
        return 0.0
    if not path.is_dir() or path.is_symlink():
        return newest
    for root, dirnames, filenames in os.walk(path, followlinks=False):
        for name in (*dirnames, *filenames):
            try:
                mtime = (Path(root) / name).lstat().st_mtime
                if mtime > newest:
                    newest = mtime
            except OSError:
                pass
    return newest


def is_older_than(mtime: float, older_than_days: int, now: float | None = None) -> bool:
    """Return True when ``mtime`` is at least ``older_than_days`` days old."""
    if older_than_days <= 0:
        return True
    current = time.time() if now is None else now
    cutoff = current - (older_than_days * 86400)
    return mtime <= cutoff


def parse_rfc3339(value: str) -> float | None:
    """Parse an RFC 3339 timestamp string into UNIX epoch seconds."""
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def is_protected_entry(entry: Path, active_id: str) -> bool:
    """Return True when ``entry`` belongs to the protected ``active_id``."""
    if not active_id:
        return False
    return entry.name == active_id or entry.name.startswith(f"{active_id}.")


def get_known_conversation_ids(root: Path) -> set[str]:
    """Collect conversation IDs present in ``<root>/conversations``."""
    conv_dir = root / "conversations"
    if not conv_dir.is_dir():
        return set()
    ids: set[str] = set()
    for entry in conv_dir.iterdir():
        if entry.name.startswith("."):
            continue
        ids.add(entry.stem)
    return ids


def find_orphaned_brain_ids(
    root: Path,
    active_id: str,
    older_than_days: int,
    now: float | None = None,
) -> list[Path]:
    """Return ``brain/<id>`` directories that have no matching conversation file."""
    brain_dir = root / "brain"
    if not brain_dir.is_dir():
        return []
    known_ids = get_known_conversation_ids(root)
    orphans: list[Path] = []
    for entry in sorted(brain_dir.iterdir()):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        if active_id and entry.name == active_id:
            continue
        if entry.name in known_ids:
            continue
        if is_older_than(get_latest_mtime(entry), older_than_days, now=now):
            orphans.append(entry)
    return orphans


def collect_cache_targets(
    root: Path,
    active_id: str,
    older_than_days: int,
    now: float | None = None,
) -> list[Path]:
    """Collect disposable cache directories/files while keeping chat history."""
    targets: list[Path] = []

    brain_dir = root / "brain"
    if brain_dir.is_dir():
        for conv_dir in sorted(brain_dir.iterdir()):
            if not conv_dir.is_dir() or conv_dir.name.startswith("."):
                continue
            if active_id and conv_dir.name == active_id:
                continue
            for rel in ("scratch", ".system_generated/logs"):
                candidate = conv_dir / rel
                if candidate.exists() and is_older_than(
                    get_latest_mtime(candidate), older_than_days, now=now
                ):
                    targets.append(candidate)

    for folder_name in ("browser_recordings", "context_state"):
        folder = root / folder_name
        if not folder.is_dir():
            continue
        for entry in sorted(folder.iterdir()):
            if entry.name.startswith("."):
                continue
            if active_id and entry.stem == active_id:
                continue
            if is_older_than(get_latest_mtime(entry), older_than_days, now=now):
                targets.append(entry)

    return targets


def collect_purge_targets(
    root: Path,
    active_id: str,
    older_than_days: int = 0,
    cli_root: Path | None = None,
    now: float | None = None,
) -> list[Path]:
    """Collect all local Antigravity history entries across all projects."""
    targets: list[Path] = []
    scan_dirs = [root / name for name in PROFILE_SUBDIRS]
    if cli_root is not None:
        scan_dirs.append(cli_root / "brain")

    for folder in scan_dirs:
        if not folder.is_dir():
            continue
        for entry in sorted(folder.iterdir()):
            if entry.name.startswith("."):
                continue
            if is_protected_entry(entry, active_id):
                continue
            if is_older_than(get_latest_mtime(entry), older_than_days, now=now):
                targets.append(entry)

    return targets


def remove_path(path: Path, apply: bool) -> int:
    """Remove a file or directory tree when ``apply`` is True; return bytes freed."""
    _, size_bytes = measure_path(path)
    if not apply:
        return size_bytes
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()
    return size_bytes


def audit_profile(root: Path, active_id: str, older_than_days: int) -> dict[str, Any]:
    """Compute disk usage and orphan statistics for ``root``."""
    subdirs: list[DirStats] = []
    for name in PROFILE_SUBDIRS:
        sub = root / name
        exists = sub.exists()
        entries = len(list(sub.iterdir())) if sub.is_dir() else 0
        files, total_bytes = measure_path(sub)
        subdirs.append(
            DirStats(
                name=name,
                exists=exists,
                entries=entries,
                files=files,
                total_bytes=total_bytes,
            )
        )

    orphans = find_orphaned_brain_ids(root, active_id, older_than_days)
    caches = collect_cache_targets(root, active_id, older_than_days)
    orphan_bytes = sum(measure_path(p)[1] for p in orphans)
    cache_bytes = sum(measure_path(p)[1] for p in caches)

    return {
        "root": str(root),
        "exists": root.exists(),
        "active_conversation_id": active_id or None,
        "older_than_days": older_than_days,
        "subdirs": [s.__dict__ for s in subdirs],
        "total_bytes": sum(s.total_bytes for s in subdirs),
        "orphaned_brain_dirs": [str(p) for p in orphans],
        "orphaned_brain_bytes": orphan_bytes,
        "disposable_cache_targets": [str(p) for p in caches],
        "disposable_cache_bytes": cache_bytes,
    }


def _api_config(
    ls_address: str | None = None,
    csrf_token: str | None = None,
) -> tuple[str, str]:
    addr = (ls_address if ls_address is not None else os.environ.get(LS_ADDR_ENV_KEY, "")).strip()
    token = (csrf_token if csrf_token is not None else os.environ.get(CSRF_ENV_KEY, "")).strip()
    if not addr or not token:
        raise RuntimeError(
            f"Missing {LS_ADDR_ENV_KEY} or {CSRF_ENV_KEY}; run inside an Antigravity "
            "session or pass them explicitly."
        )
    return (addr, token)


def call_conversation_service(
    method: str,
    payload: dict[str, Any],
    ls_address: str | None = None,
    csrf_token: str | None = None,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Send a Connect HTTP+JSON POST request to ``ConversationService``."""
    addr, token = _api_config(ls_address, csrf_token)
    url = f"http://{addr}/product.v1.ConversationService/{method}"
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": token,
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"ConversationService/{method} HTTP {exc.code}: {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"ConversationService/{method} connection failed: {exc.reason}") from exc


def list_all_conversations(
    include_archived: bool = True,
    project_id: str | None = None,
    ls_address: str | None = None,
    csrf_token: str | None = None,
) -> list[dict[str, Any]]:
    """Paginate through all conversations returned by ``ListConversations``."""
    conversations: list[dict[str, Any]] = []
    page_token = ""
    while True:
        payload: dict[str, Any] = {
            "pageSize": 100,
            "includeArchived": include_archived,
        }
        if project_id:
            payload["projectId"] = project_id
        if page_token:
            payload["pageToken"] = page_token
        resp = call_conversation_service("ListConversations", payload, ls_address, csrf_token)
        conversations.extend(resp.get("conversations", []))
        page_token = resp.get("nextPageToken", "")
        if not page_token:
            break
    return conversations


def filter_conversations(
    conversations: list[dict[str, Any]],
    active_id: str,
    older_than_days: int,
    only_unarchived: bool = False,
    now: float | None = None,
) -> list[dict[str, Any]]:
    """Filter conversations by active exclusion, archive status, and age."""
    matched: list[dict[str, Any]] = []
    for conv in conversations:
        conv_id = conv.get("id", "")
        if not conv_id or (active_id and conv_id == active_id):
            continue
        annotations = conv.get("annotations") or {}
        if only_unarchived and annotations.get("archived"):
            continue
        update_ts = parse_rfc3339((conv.get("state") or {}).get("updateTime", ""))
        if older_than_days > 0:
            if update_ts is None or not is_older_than(update_ts, older_than_days, now=now):
                continue
        matched.append(conv)
    return matched


def delete_local_conversation_files(root: Path, conv_id: str, apply: bool) -> list[tuple[str, int]]:
    """Delete local brain, conversation, and annotation files for ``conv_id``."""
    candidates: list[Path] = []
    brain_path = root / "brain" / conv_id
    if brain_path.exists():
        candidates.append(brain_path)
    for subdir in ("conversations", "annotations", "context_state", "browser_recordings"):
        parent = root / subdir
        if not parent.is_dir():
            continue
        for entry in sorted(parent.iterdir()):
            if entry.stem == conv_id or entry.name == conv_id:
                candidates.append(entry)

    results: list[tuple[str, int]] = []
    for path in candidates:
        freed = remove_path(path, apply=apply)
        results.append((str(path), freed))
    return results


def print_audit_human(report: dict[str, Any]) -> None:
    """Print a readable local profile audit summary."""
    print(f"Antigravity Profile Root: {report['root']}")
    if not report["exists"]:
        print("  Directory does not exist (nothing stored locally here).")
        return
    if report["active_conversation_id"]:
        print(f"  Protected Active ID: {report['active_conversation_id']}")
    print("\nSubdirectories:")
    for item in report["subdirs"]:
        status = f"{item['entries']} entries, {item['files']} files, {format_bytes(item['total_bytes'])}"
        if not item["exists"]:
            status = "missing"
        print(f"  - {item['name']:<20} {status}")
    print(f"\nTotal Local Size:        {format_bytes(report['total_bytes'])}")
    print(
        f"Disposable Cache Items:  {len(report['disposable_cache_targets'])} "
        f"({format_bytes(report['disposable_cache_bytes'])})"
    )
    print(
        f"Orphaned Brain Dirs:     {len(report['orphaned_brain_dirs'])} "
        f"({format_bytes(report['orphaned_brain_bytes'])})"
    )


def print_conversations_human(conversations: list[dict[str, Any]], active_id: str) -> None:
    """Print conversations grouped cleanly by project."""
    print(f"Conversations Found: {len(conversations)}")
    for conv in conversations:
        conv_id = conv.get("id", "<unknown>")
        meta = conv.get("metadata") or {}
        ann = conv.get("annotations") or {}
        state = conv.get("state") or {}
        project = meta.get("projectId") or "<no-project>"
        title = ann.get("title") or state.get("summary") or "<untitled>"
        updated = state.get("updateTime") or meta.get("createTime") or ""
        flags = []
        if conv_id == active_id:
            flags.append("ACTIVE")
        if ann.get("archived"):
            flags.append("archived")
        if ann.get("pinned"):
            flags.append("pinned")
        if ann.get("starred"):
            flags.append("starred")
        flag_str = f" [{', '.join(flags)}]" if flags else ""
        print(f"  - {conv_id} | project={project} | updated={updated}{flag_str} | {title}")


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        description="Audit, archive, and clean up Antigravity local profile data and conversations."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path.home() / ".gemini" / "antigravity",
        help="Path to local Antigravity profile dir (default: ~/.gemini/antigravity)",
    )
    parser.add_argument(
        "--cli-root",
        type=Path,
        default=None,
        help="Path to Antigravity CLI dir (defaults to ~/.gemini/antigravity-cli when --root is default)",
    )
    parser.add_argument(
        "--older-than-days",
        type=int,
        default=0,
        help="Only target items older than N days (default: 0 = no age filter)",
    )
    parser.add_argument("--project", default=None, help="Filter API calls by projectId")
    parser.add_argument(
        "--include-archived",
        action="store_true",
        help="Include archived conversations when listing via ConversationService",
    )
    parser.add_argument(
        "--active-id",
        default=os.environ.get(PROTECTED_ENV_KEY, ""),
        help=f"Protected conversation ID (defaults to ${PROTECTED_ENV_KEY})",
    )
    parser.add_argument("--audit", action="store_true", help="Audit local profile storage")
    parser.add_argument("--list-api", action="store_true", help="List conversations via API")
    parser.add_argument(
        "--clean-caches",
        action="store_true",
        help="Remove disposable scratch, logs, browser_recordings, and context_state",
    )
    parser.add_argument(
        "--clean-orphans",
        action="store_true",
        help="Remove brain/<id> directories with no matching file in conversations/",
    )
    parser.add_argument(
        "--archive-api",
        action="store_true",
        help="Archive matching conversations via ConversationService/UpdateConversation",
    )
    parser.add_argument(
        "--purge-all-local",
        action="store_true",
        help="Delete all local Antigravity history across all local projects in one step",
    )
    parser.add_argument(
        "--delete-ids",
        nargs="+",
        default=[],
        help="Permanently delete specific conversation IDs via API (if available) and local files",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes (omit for safe dry-run preview)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = build_parser().parse_args(argv)
    default_root = Path.home() / ".gemini" / "antigravity"
    root = args.root.expanduser()
    cli_root = args.cli_root.expanduser() if args.cli_root is not None else None
    if cli_root is None and root.resolve() == default_root.resolve():
        cli_root = Path.home() / ".gemini" / "antigravity-cli"
    active_id = args.active_id.strip()

    if not any(
        (
            args.audit,
            args.list_api,
            args.clean_caches,
            args.clean_orphans,
            args.archive_api,
            args.purge_all_local,
            args.delete_ids,
        )
    ):
        args.audit = True

    output: dict[str, Any] = {"dry_run": not args.apply}

    if args.audit:
        report = audit_profile(root, active_id, args.older_than_days)
        output["audit"] = report
        if not args.json:
            print_audit_human(report)

    if args.list_api:
        convs = list_all_conversations(
            include_archived=args.include_archived,
            project_id=args.project,
        )
        output["conversations"] = convs
        if not args.json:
            print_conversations_human(convs, active_id)

    if args.clean_caches:
        targets = collect_cache_targets(root, active_id, args.older_than_days)
        freed = sum(remove_path(p, apply=args.apply) for p in targets)
        output["clean_caches"] = {
            "count": len(targets),
            "bytes": freed,
            "targets": [str(p) for p in targets],
        }
        if not args.json:
            mode = "APPLIED" if args.apply else "DRY-RUN"
            print(f"\n[{mode}] clean-caches: {len(targets)} items, {format_bytes(freed)}")
            for t in targets:
                print(f"  - {t}")

    if args.clean_orphans:
        orphans = find_orphaned_brain_ids(root, active_id, args.older_than_days)
        freed = 0
        removed: list[str] = []
        for brain_dir in orphans:
            freed += remove_path(brain_dir, apply=args.apply)
            removed.append(str(brain_dir))
            ann_file = root / "annotations" / f"{brain_dir.name}.pbtxt"
            if ann_file.exists():
                freed += remove_path(ann_file, apply=args.apply)
                removed.append(str(ann_file))
        output["clean_orphans"] = {
            "count": len(orphans),
            "bytes": freed,
            "targets": removed,
        }
        if not args.json:
            mode = "APPLIED" if args.apply else "DRY-RUN"
            print(f"\n[{mode}] clean-orphans: {len(orphans)} dirs, {format_bytes(freed)}")
            for r in removed:
                print(f"  - {r}")

    if args.archive_api:
        convs = list_all_conversations(include_archived=False, project_id=args.project)
        targets = filter_conversations(
            convs,
            active_id=active_id,
            older_than_days=args.older_than_days,
            only_unarchived=True,
        )
        archived_ids: list[str] = []
        for conv in targets:
            cid = conv["id"]
            if args.apply:
                call_conversation_service(
                    "UpdateConversation",
                    {"conversationId": cid, "annotations": {"archived": True}},
                )
            archived_ids.append(cid)
        output["archive_api"] = {"count": len(archived_ids), "ids": archived_ids}
        if not args.json:
            mode = "APPLIED" if args.apply else "DRY-RUN"
            print(f"\n[{mode}] archive-api: {len(archived_ids)} conversations")
            for cid in archived_ids:
                print(f"  - {cid}")

    if args.purge_all_local:
        has_api = bool(os.environ.get(LS_ADDR_ENV_KEY) and os.environ.get(CSRF_ENV_KEY))
        api_deleted_ids: list[str] = []
        api_error = ""
        if has_api:
            try:
                convs = list_all_conversations(include_archived=True, project_id=args.project)
                conv_targets = filter_conversations(
                    convs,
                    active_id=active_id,
                    older_than_days=args.older_than_days,
                )
                for conv in conv_targets:
                    cid = conv["id"]
                    if args.apply:
                        call_conversation_service("DeleteConversation", {"conversationId": cid})
                    api_deleted_ids.append(cid)
            except RuntimeError as exc:
                api_error = str(exc)

        targets = collect_purge_targets(
            root,
            active_id=active_id,
            older_than_days=args.older_than_days,
            cli_root=cli_root,
        )
        freed = sum(remove_path(p, apply=args.apply) for p in targets)
        output["purge_all_local"] = {
            "api_available": has_api,
            "api_deleted_count": len(api_deleted_ids),
            "api_deleted_ids": api_deleted_ids,
            "api_error": api_error or None,
            "local_count": len(targets),
            "bytes": freed,
            "targets": [str(p) for p in targets],
            "protected_active_id": active_id or None,
        }
        if not args.json:
            mode = "APPLIED" if args.apply else "DRY-RUN"
            print(
                f"[{mode}] purge-all-local: {len(targets)} local items ({format_bytes(freed)}), "
                f"{len(api_deleted_ids)} API conversations"
            )
            if active_id:
                print(f"  Protected active ID: {active_id}")
            if api_error:
                print(f"  API warning (local files still processed): {api_error}")
            for t in targets:
                print(f"  - {t}")

    if args.delete_ids:
        has_api = bool(os.environ.get(LS_ADDR_ENV_KEY) and os.environ.get(CSRF_ENV_KEY))
        deleted: list[dict[str, Any]] = []
        for cid in args.delete_ids:
            if active_id and cid == active_id:
                raise RuntimeError(f"Refusing to delete active conversation ID: {cid}")
            api_deleted = False
            if args.apply and has_api:
                call_conversation_service("DeleteConversation", {"conversationId": cid})
                api_deleted = True
            local_results = delete_local_conversation_files(root, cid, apply=args.apply)
            deleted.append(
                {
                    "id": cid,
                    "api_deleted": api_deleted,
                    "local_paths": [p for p, _ in local_results],
                    "bytes": sum(b for _, b in local_results),
                }
            )
        output["delete_ids"] = deleted
        if not args.json:
            mode = "APPLIED" if args.apply else "DRY-RUN"
            print(f"\n[{mode}] delete-ids: {len(deleted)} conversations")
            for item in deleted:
                print(
                    f"  - {item['id']} (api_deleted={item['api_deleted']}, "
                    f"local_files={len(item['local_paths'])}, {format_bytes(item['bytes'])})"
                )

    if args.json:
        print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
