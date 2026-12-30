#!/usr/bin/env python3
"""Unit tests for antigravity-cleanup/scripts/cleanup-local.py using isolated temp directories."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest import mock


SCRIPT_PATH = Path(__file__).resolve().parent / "cleanup-local.py"
SPEC = importlib.util.spec_from_file_location("cleanup_local", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
cleanup_local = importlib.util.module_from_spec(SPEC)
import sys

sys.modules["cleanup_local"] = cleanup_local
SPEC.loader.exec_module(cleanup_local)


class CleanupLocalTests(unittest.TestCase):
    """Verify dry-run safety, active-session protection, orphan detection, and API mocks."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for sub in ("brain", "conversations", "annotations", "context_state", "browser_recordings"):
            (self.root / sub).mkdir(parents=True)

        now = time.time()
        self.old_mtime = now - (40 * 86400)
        self.recent_mtime = now - (2 * 86400)

        # Active conversation (must NEVER be touched)
        self.active_id = "active-conv-1"
        (self.root / "conversations" / f"{self.active_id}.pb").write_bytes(b"active-pb")
        (self.root / "brain" / self.active_id / "scratch").mkdir(parents=True)
        (self.root / "brain" / self.active_id / "scratch" / "tmp.txt").write_bytes(b"keep-me")
        self._set_mtime_tree(self.root / "brain" / self.active_id, self.old_mtime)

        # Old conversation with disposable scratch/logs
        self.old_id = "old-conv-2"
        (self.root / "conversations" / f"{self.old_id}.pb").write_bytes(b"old-pb-data")
        (self.root / "annotations" / f"{self.old_id}.pbtxt").write_text("ann")
        (self.root / "brain" / self.old_id / "scratch").mkdir(parents=True)
        (self.root / "brain" / self.old_id / "scratch" / "note.txt").write_bytes(b"12345")
        (self.root / "brain" / self.old_id / ".system_generated" / "logs").mkdir(parents=True)
        (self.root / "brain" / self.old_id / ".system_generated" / "logs" / "transcript.jsonl").write_bytes(b"logs")
        (self.root / "brain" / self.old_id / "plan.md").write_text("keep summary")
        self._set_mtime_tree(self.root / "brain" / self.old_id, self.old_mtime)

        # Orphaned brain dir (no file in conversations/)
        self.orphan_id = "orphan-conv-3"
        (self.root / "brain" / self.orphan_id).mkdir(parents=True)
        (self.root / "brain" / self.orphan_id / "artifact.md").write_bytes(b"orphan-data")
        (self.root / "annotations" / f"{self.orphan_id}.pbtxt").write_text("orphan-ann")
        self._set_mtime_tree(self.root / "brain" / self.orphan_id, self.old_mtime)

        # Recent browser recording (should be skipped when --older-than-days 14)
        rec = self.root / "browser_recordings" / "recent.jpg"
        rec.write_bytes(b"img")
        os.utime(rec, (self.recent_mtime, self.recent_mtime))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _set_mtime_tree(self, path: Path, mtime: float) -> None:
        for root, dirs, files in os.walk(path):
            for name in (*dirs, *files):
                os.utime(Path(root) / name, (mtime, mtime))
        os.utime(path, (mtime, mtime))

    def test_audit_and_dry_run_do_not_delete(self) -> None:
        report = cleanup_local.audit_profile(self.root, self.active_id, older_than_days=14)
        self.assertEqual(len(report["orphaned_brain_dirs"]), 1)
        self.assertIn(self.orphan_id, report["orphaned_brain_dirs"][0])
        self.assertEqual(len(report["disposable_cache_targets"]), 2)

        rc = cleanup_local.main(
            ["--root", str(self.root), "--active-id", self.active_id, "--clean-caches", "--clean-orphans"]
        )
        self.assertEqual(rc, 0)
        self.assertTrue((self.root / "brain" / self.orphan_id).exists())
        self.assertTrue((self.root / "brain" / self.old_id / "scratch" / "note.txt").exists())

    def test_apply_cleans_caches_and_orphans_but_protects_active_and_recent(self) -> None:
        rc = cleanup_local.main(
            [
                "--root",
                str(self.root),
                "--active-id",
                self.active_id,
                "--older-than-days",
                "14",
                "--clean-caches",
                "--clean-orphans",
                "--apply",
            ]
        )
        self.assertEqual(rc, 0)
        # Active scratch preserved
        self.assertTrue((self.root / "brain" / self.active_id / "scratch" / "tmp.txt").exists())
        # Old caches removed, plan.md and conversations/*.pb preserved
        self.assertFalse((self.root / "brain" / self.old_id / "scratch").exists())
        self.assertFalse((self.root / "brain" / self.old_id / ".system_generated" / "logs").exists())
        self.assertTrue((self.root / "brain" / self.old_id / "plan.md").exists())
        self.assertTrue((self.root / "conversations" / f"{self.old_id}.pb").exists())
        # Orphan removed
        self.assertFalse((self.root / "brain" / self.orphan_id).exists())
        self.assertFalse((self.root / "annotations" / f"{self.orphan_id}.pbtxt").exists())
        # Recent browser recording preserved
        self.assertTrue((self.root / "browser_recordings" / "recent.jpg").exists())

    def test_refuses_deleting_active_id(self) -> None:
        with self.assertRaises(RuntimeError):
            cleanup_local.main(
                [
                    "--root",
                    str(self.root),
                    "--active-id",
                    self.active_id,
                    "--delete-ids",
                    self.active_id,
                    "--apply",
                ]
            )

    def test_conversation_service_archive_and_delete(self) -> None:
        calls: list[tuple[str, dict]] = []

        class MockResponse:
            def __init__(self, body: dict) -> None:
                self._raw = json.dumps(body).encode("utf-8")

            def read(self) -> bytes:
                return self._raw

            def __enter__(self) -> MockResponse:
                return self

            def __exit__(self, *args: object) -> None:
                return None

        def fake_urlopen(req: object, timeout: float = 15.0) -> MockResponse:
            method = req.full_url.rsplit("/", 1)[-1]
            payload = json.loads(req.data.decode("utf-8"))
            calls.append((method, payload))
            if method == "ListConversations":
                return MockResponse(
                    {
                        "conversations": [
                            {
                                "id": "active-conv-1",
                                "metadata": {"projectId": "p1"},
                                "annotations": {"archived": False},
                                "state": {"updateTime": "2020-01-01T00:00:00Z"},
                            },
                            {
                                "id": "old-conv-2",
                                "metadata": {"projectId": "p1"},
                                "annotations": {"archived": False},
                                "state": {"updateTime": "2020-01-01T00:00:00Z"},
                            },
                        ],
                        "nextPageToken": "",
                    }
                )
            return MockResponse({})

        with (
            mock.patch.dict(
                os.environ,
                {
                    "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:9999",
                    "ANTIGRAVITY_CSRF_TOKEN": "test-token",
                },
            ),
            mock.patch("urllib.request.urlopen", side_effect=fake_urlopen),
        ):
            cleanup_local.main(
                [
                    "--root",
                    str(self.root),
                    "--active-id",
                    self.active_id,
                    "--older-than-days",
                    "30",
                    "--archive-api",
                    "--apply",
                ]
            )
            cleanup_local.main(
                [
                    "--root",
                    str(self.root),
                    "--active-id",
                    self.active_id,
                    "--delete-ids",
                    self.old_id,
                    "--apply",
                ]
            )

        methods = [m for m, _ in calls]
        self.assertEqual(methods, ["ListConversations", "UpdateConversation", "DeleteConversation"])
        self.assertEqual(calls[1][1]["conversationId"], self.old_id)
        self.assertEqual(calls[2][1]["conversationId"], self.old_id)
        self.assertFalse((self.root / "conversations" / f"{self.old_id}.pb").exists())
        self.assertFalse((self.root / "brain" / self.old_id).exists())

    def test_purge_all_local_removes_all_projects_and_protects_active_and_settings(self) -> None:
        cli_tmp = tempfile.TemporaryDirectory()
        self.addCleanup(cli_tmp.cleanup)
        cli_root = Path(cli_tmp.name)
        (cli_root / "brain" / "cli-conv-1").mkdir(parents=True)
        (cli_root / "brain" / "cli-conv-1" / "notes.md").write_bytes(b"cli-notes")
        (cli_root / "brain" / self.active_id).mkdir(parents=True)
        (cli_root / "brain" / self.active_id / "keep.md").write_bytes(b"keep")
        (cli_root / "settings.json").write_text("{}")

        # Active WAL/SHM files must be protected; similarly prefixed ID must NOT be protected
        (self.root / "conversations" / f"{self.active_id}.db-wal").write_bytes(b"wal")
        (self.root / "conversations" / f"{self.active_id}0.pb").write_bytes(b"other-conv")
        (self.root / "context_state" / f"{self.old_id}.bin").write_bytes(b"ctx")
        (self.root / "context_state" / f"{self.active_id}.bin").write_bytes(b"active-ctx")

        calls: list[tuple[str, dict]] = []

        class MockResponse:
            def __init__(self, body: dict) -> None:
                self._raw = json.dumps(body).encode("utf-8")

            def read(self) -> bytes:
                return self._raw

            def __enter__(self) -> MockResponse:
                return self

            def __exit__(self, *args: object) -> None:
                return None

        def fake_urlopen(req: object, timeout: float = 15.0) -> MockResponse:
            method = req.full_url.rsplit("/", 1)[-1]
            payload = json.loads(req.data.decode("utf-8"))
            calls.append((method, payload))
            if method == "ListConversations":
                return MockResponse(
                    {
                        "conversations": [
                            {
                                "id": self.active_id,
                                "metadata": {"projectId": "p1"},
                                "annotations": {"archived": False},
                                "state": {"updateTime": "2026-01-01T00:00:00Z"},
                            },
                            {
                                "id": self.old_id,
                                "metadata": {"projectId": "p1"},
                                "annotations": {"archived": True},
                                "state": {"updateTime": "2026-01-01T00:00:00Z"},
                            },
                            {
                                "id": f"{self.active_id}0",
                                "metadata": {"projectId": "p2"},
                                "annotations": {"archived": False},
                                "state": {"updateTime": "2026-01-01T00:00:00Z"},
                            },
                        ],
                        "nextPageToken": "",
                    }
                )
            return MockResponse({})

        with (
            mock.patch.dict(
                os.environ,
                {
                    "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:9999",
                    "ANTIGRAVITY_CSRF_TOKEN": "test-token",
                },
            ),
            mock.patch("urllib.request.urlopen", side_effect=fake_urlopen),
        ):
            rc = cleanup_local.main(
                [
                    "--root",
                    str(self.root),
                    "--cli-root",
                    str(cli_root),
                    "--active-id",
                    self.active_id,
                    "--purge-all-local",
                    "--apply",
                ]
            )

        self.assertEqual(rc, 0)
        # API deleted both non-active conversations across p1 and p2 (including archived)
        deleted_api_ids = [p["conversationId"] for m, p in calls if m == "DeleteConversation"]
        self.assertEqual(deleted_api_ids, [self.old_id, f"{self.active_id}0"])
        # Active files protected
        self.assertTrue((self.root / "conversations" / f"{self.active_id}.pb").exists())
        self.assertTrue((self.root / "conversations" / f"{self.active_id}.db-wal").exists())
        self.assertTrue((self.root / "brain" / self.active_id / "scratch" / "tmp.txt").exists())
        self.assertTrue((self.root / "context_state" / f"{self.active_id}.bin").exists())
        self.assertTrue((cli_root / "brain" / self.active_id / "keep.md").exists())
        # Settings preserved
        self.assertTrue((cli_root / "settings.json").exists())
        # All other local history across all subdirs removed (including recent browser recording)
        self.assertFalse((self.root / "conversations" / f"{self.old_id}.pb").exists())
        self.assertFalse((self.root / "conversations" / f"{self.active_id}0.pb").exists())
        self.assertFalse((self.root / "annotations" / f"{self.old_id}.pbtxt").exists())
        self.assertFalse((self.root / "annotations" / f"{self.orphan_id}.pbtxt").exists())
        self.assertFalse((self.root / "brain" / self.old_id).exists())
        self.assertFalse((self.root / "brain" / self.orphan_id).exists())
        self.assertFalse((self.root / "context_state" / f"{self.old_id}.bin").exists())
        self.assertFalse((self.root / "browser_recordings" / "recent.jpg").exists())
        self.assertFalse((cli_root / "brain" / "cli-conv-1").exists())

    def test_purge_all_local_continues_when_api_fails(self) -> None:
        with (
            mock.patch.dict(
                os.environ,
                {
                    "ANTIGRAVITY_LS_ADDRESS": "127.0.0.1:9999",
                    "ANTIGRAVITY_CSRF_TOKEN": "test-token",
                },
            ),
            mock.patch(
                "cleanup_local.list_all_conversations",
                side_effect=RuntimeError("connection refused"),
            ),
        ):
            rc = cleanup_local.main(
                [
                    "--root",
                    str(self.root),
                    "--active-id",
                    self.active_id,
                    "--purge-all-local",
                    "--apply",
                ]
            )

        self.assertEqual(rc, 0)
        self.assertFalse((self.root / "conversations" / f"{self.old_id}.pb").exists())
        self.assertFalse((self.root / "brain" / self.orphan_id).exists())
        self.assertTrue((self.root / "conversations" / f"{self.active_id}.pb").exists())


if __name__ == "__main__":
    unittest.main()
