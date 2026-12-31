"""Local crash recovery uses a private test folder and never starts OCR."""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer"))
from recovery import Recovery, CHUNK, LIMIT, encode


def sample(input_bytes=b"original", reference=b"answer"):
    item = dict(saved=dict(status="pending", name="page.txt"), refError="",
                bytes=len(input_bytes), hash=sha256(input_bytes).hexdigest(),
                answerBytes=len(reference), answerHash=sha256(reference).hexdigest())
    metadata = encode(dict(kind="text", settings=None, index=0, items=[item]))
    return (b"OCRJOB1\n" + f"{len(metadata):08d}".encode() + sha256(metadata).hexdigest().encode()
            + metadata + input_bytes + reference)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Recovery(tmp.name)
        self.source = sample()
        self.settings = dict(kind="text", engine=None, project="default", allowed="", closed_catalog=False)

    def save(self, expected=""):
        return self.store.save(BytesIO(self.source), len(self.source), expected)["revision"]

    def update(self, revision, answer="answer"):
        item = dict(position=0, saved=dict(status="ok", name="page.txt", final="已改"),
                    answer=answer, refError="")
        return dict(revision=revision, index=0, done=1, items=[item], settings=self.settings)

    def read(self, revision):
        sizes = []
        out = BytesIO()
        self.store.download(revision, sizes.append, out.write)
        data = out.getvalue()
        self.assertEqual(sizes, [len(data)])
        offset = 8 + int(data[:8])
        self.assertEqual(data[offset:], self.source)
        return [json.loads(line) for line in data[8:offset].splitlines()]

    def test_status_is_read_only_until_enabled(self):
        self.assertEqual(self.store.status(), {})
        self.assertFalse(self.store.path.exists())
        self.assertRaises(ValueError, self.read, "")
        self.assertRaises(ValueError, self.store.discard, "")
        self.assertFalse(self.store.path.exists())

    def test_restart_keeps_original_inputs_and_only_the_latest_change(self):
        revision = self.save()
        self.assertEqual(self.store.status()["done"], 0)
        revision = self.store.update(self.update(revision))["revision"]
        latest = self.store.update(self.update(revision, "new answer"))
        self.store = Recovery(self.store.path.parent)
        metadata, change = self.read(latest["revision"])
        self.assertEqual(change["answer"], "new answer")
        self.assertEqual(metadata["settings"], self.settings)
        self.assertEqual(latest["changed_bytes"], len(encode(change)) + 1)
        self.assertEqual(latest["done"], 1)
        self.assertNotIn("answer", str(self.store.status()))

    def test_stale_tabs_cannot_replace_edit_read_or_delete_a_newer_batch(self):
        stale = self.save()
        current = self.store.update(self.update(stale))["revision"]
        self.assertRaises(ValueError, self.save, stale)
        self.assertRaises(ValueError, self.save)
        self.assertRaises(ValueError, self.store.update, self.update(stale))
        self.assertRaises(ValueError, self.store.discard, stale)
        self.assertRaises(ValueError, self.read, stale)
        self.assertEqual(self.read(current)[1]["answer"], "answer")

    def test_bad_or_interrupted_upload_preserves_the_previous_batch(self):
        original = self.save()
        data = self.source
        for damaged in (data[:-1], data+b"x", data[:-1]+b"x", b"x"+data[1:],
                        data[:81]+b"x"+data[82:], data[:-7]+b"x"+data[-6:]):
            self.assertRaises(ValueError, self.store.save, BytesIO(damaged), len(damaged), original)
            self.assertEqual(self.store.status()["revision"], original)
        self.assertRaises(ValueError, self.store.save, BytesIO(data[:-5]), len(data), original)
        self.assertRaises(ValueError, self.store.save, BytesIO(data), LIMIT + 1, original)
        self.read(original)

    def test_invalid_updates_rollback_and_never_advance_the_checkpoint(self):
        original = self.save()
        update = self.update(original)
        for patch_data in (dict(index=1), dict(done=-1), dict(done=2), dict(settings=None),
                           dict(items=[]), dict(items=[dict(position=1)])):
            self.assertRaises(ValueError, self.store.update, {**update, **patch_data})
        with patch("recovery.MAX_CHANGES", 12):
            self.assertRaises(ValueError, self.store.update, update)
        self.assertEqual(len(self.read(original)), 1)
        current = self.store.update(update)["revision"]
        self.assertRaises(ValueError, self.store.update, dict(self.update(current), settings={"project": "other"}))

    def test_corrupt_changes_fail_before_any_bytes_are_sent(self):
        revision = self.store.update(self.update(self.save()))["revision"]
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute("UPDATE changes SET payload=?", (b"damaged",))
        sent = []
        self.assertRaises(ValueError, self.store.download, revision, sent.append, sent.append)
        self.assertEqual(sent, [])

    def test_multichunk_source_round_trip_and_delete(self):
        self.source = sample(b"x"*(CHUNK+5), b"")
        revision = self.save()
        self.read(revision)
        self.store.discard(revision)
        self.assertEqual(self.store.status(), {})
        self.assertLess(self.store.path.stat().st_size, CHUNK)
        self.assertRaises(ValueError, self.read, revision)
        self.assertNotEqual(revision, self.save())
