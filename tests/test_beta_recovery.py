"""Release checks that do not require a real Windows OCR installation."""
from io import BytesIO
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"installer"),str(ROOT/"skills/ocr-context-corrector/scripts")]
from wizard import Session
from batch_server import BatchJob


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder=Path(folder.name)
        with patch("wizard.recommend", return_value="light"):
            self.session=Session(self.folder,discover=False)

    def test_stale_batch_does_not_consume_the_next_batch(self):
        call=self.session.route
        stale=call("batch/open",{"kind":"text"})["token"]
        self.session.end_batch()
        current=call("batch/open",{"kind":"text"})["token"]
        self.assertNotEqual(stale,current)
        with self.assertRaises(ValueError):
            call("batch/item",dict(token=stale,data=b"wrong",extension=".txt"))
        self.assertRaises(ValueError,call,"batch/end",{"token":stale})
        page=call("batch/item",dict(token=current,data=b"right",extension=".txt"))
        self.assertEqual(page["raw"],"right")
        call("batch/end",{"token":current})
        self.assertFalse(self.session.busy)

    def test_worker_disconnect_then_retry_reuses_no_stale_response(self):
        def process(stdout):
            return SimpleNamespace(stdin=BytesIO(),stdout=BytesIO(stdout),wait=lambda timeout:0,kill=lambda:None)
        old=process(b'{"text":"truncated"')
        new=process(b'{"text":"next"}\n')
        job=BatchJob(self.session.install,dict(kind="text"))
        job.engine="windows"
        with patch("batch_server.subprocess.Popen",side_effect=[old,new]) as start:
            self.assertRaises(ValueError,job._read,b"first")
            self.assertIsNone(job.proc)
            self.assertTrue(old.stdout.closed)
            self.assertEqual(job._read(b"second"),{"text":"next"})
            self.assertEqual(start.call_count,2)
        job.close()
        self.assertTrue(new.stdout.closed)

    def test_torn_backup_cannot_modify_settings_or_saved_feedback(self):
        s=self.session
        settings=s.install.save_settings("fixed",["windows"],False)
        s.route("learning/create",dict(project="old"))
        archive=s.route("learning/backup",dict(project="old"))
        missing=dict(archive)
        del missing["processing"]
        before=(self.folder/"learning.sqlite3").read_bytes()
        self.assertRaises((ValueError,KeyError),s.route,"learning/restore",dict(project="new",backup=missing))
        self.assertEqual((self.folder/"learning.sqlite3").read_bytes(),before)
        self.assertEqual(s.install.settings(),settings)
        self.assertNotIn("new",s.route("learning/list",{})["projects"])
