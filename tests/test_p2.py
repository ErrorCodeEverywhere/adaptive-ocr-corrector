"""Speed changes must preserve word geometry and learning restores must be additive."""
from contextlib import closing
from importlib.util import find_spec
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"installer"),str(ROOT/"skills/ocr-context-corrector/scripts")]
from adaptive_ocr import OCRLine
from adaptive_ocr.adaptive import _desktop_input
from adaptive_ocr.engines import _Worker
from adaptive_ocr.windows_preview import review_words
from learning import dispatch,project_id
from setup_core import processing_history
import project_archive
from wizard import Session


class ProjectBackups(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.project="Kitchen A"
        rating=dispatch(self.root,"list",dict(project=self.project))
        rating=dispatch(self.root,"term",dict(project=self.project,revision=rating["revision"],
                        terms={"LUMEN":{"cues":["lamp"],"variants":["LUMEM"]}}))
        for raw,actual in (("MISQ","MISO"),("Vox","Vox")):
            rating=dispatch(self.root,"confirm",dict(project=self.project,revision=rating["revision"],
                            raw=raw,actual=actual,cues=["soybean"]))
        history=processing_history(self.root,project_id(self.project),"windows")
        for i in range(3):
            history._record("1-9",format(i,"064x"),"bad","bad","Verified line of example text",
                            "Verified line of example text")
        history.pause()
        self.data=project_archive.backup(self.root,self.project)

    def test_project_roundtrip_independent_restore(self):
        copy=json.loads(json.dumps(self.data))
        result=project_archive.restore(self.root,"新项目",copy)
        self.assertEqual(result["project"],"新项目")
        self.assertEqual(copy["terms"],result["terms"])
        self.assertEqual(copy["history"],result["history"])
        history=processing_history(self.root,result["scope"],"windows")
        self.assertTrue(history.snapshot()["paused"])
        records=history.snapshot()["records"]
        self.assertEqual(len(records),3)
        self.assertEqual(records[0]["prepared"],0)
        self.assertNotIn("Verified line",json.dumps(copy))
        self.assertEqual(dispatch(self.root,"review",dict(project="新项目",
                         text="lamp LUMEM. soybean MISQ."))["preview"],"lamp LUMEN. soybean MISO.")
        history.retract(records[0]["id"])
        self.assertEqual(self.data,project_archive.backup(self.root,self.project))

    def test_same_project_cannot_be_overwritten(self):
        self.assertRaises(ValueError,project_archive.restore,self.root,self.project,self.data)
        self.assertEqual(self.data,project_archive.backup(self.root,self.project))

    def test_invalid_data_is_not_partially_applied(self):
        self.data["processing"]["windows"]["records"][1]["direct"]=-1
        self.assertRaises(ValueError,project_archive.restore,self.root,"invalid",self.data)
        self.assertNotIn("invalid",dispatch(self.root,"list",{})["projects"])

    def test_rollback_in_both_databases(self):
        with closing(sqlite3.connect(self.root/"processing.sqlite3")) as db,db:
            db.execute("CREATE TRIGGER stop BEFORE INSERT ON trials BEGIN SELECT RAISE(ABORT,'busy'); END")
        self.assertRaises(sqlite3.Error,project_archive.restore,self.root,"new",self.data)
        self.assertNotIn("new",dispatch(self.root,"list",{})["projects"])
        self.assertFalse(processing_history(self.root,"new","windows").snapshot()["records"])

    def test_uninitialized_backup_is_read_only(self):
        dest=self.root/"empty"
        empty=project_archive.backup(dest,"default")
        self.assertFalse(dest.exists())
        project_archive.restore(dest,"new",empty)
        self.assertEqual(dispatch(dest,"list",{"project":"new"})["history"],[])

    def test_read_only_during_batch(self):
        with patch("wizard.recommend",return_value="light"):
            s=Session(self.root,discover=False)
        token=s.route("batch/open",dict(kind="text"))["token"]
        self.assertRaises(ValueError,s.route,"learning/restore",dict(project="new",backup=self.data))
        s.route("batch/end",dict(token=token))
        self.assertEqual(s.route("learning/backup",dict(project=self.project)),self.data)

    def test_windows_reuse_is_scoped_to_one_project(self):
        with patch("wizard.recommend",return_value="light"), patch("wizard.BatchJob") as job:
            s=Session(self.root,discover=False)
            job.return_value._read.return_value={"text":"ok"}
            job.return_value.project="first"
            s.read_windows(b"page A","first")
            s.read_windows(b"page B","first")
            self.assertEqual(job.call_count,1)
            s.read_windows(b"page C","other")
            self.assertEqual(job.call_count,2)
            job.return_value.close.assert_called_once()
            s.release_single()
            self.assertIsNone(s.single)


@unittest.skipUnless(all(find_spec(m) for m in ("numpy","cv2","PIL")), "Image extras")
class FastReview(unittest.TestCase):
    def setUp(self):
        import numpy as np
        self.frame=np.full((34,150,3),255,np.uint8)
        for y in (5,17):
            self.frame[y:y+6,8:142:4]=110
        self.prepared,self.plan,self.restored=_desktop_input(self.frame,6,details=True)

    def test_packed_and_serial_views_are_pixel_identical(self):
        import numpy as np
        record=[]
        class Serial:
            def windows_details(self,pixels):
                record.append(pixels)
                line=(OCRLine("word",(33,33,66,52)),)
                return line,line
        class Fast(Serial):
            def windows_views(self,frames):
                return [self.windows_details(f) for f in frames]
        args=(self.frame,self.prepared,self.plan,self.restored)
        first=review_words(Serial(),*args)
        second=review_words(Fast(),*args)
        self.assertEqual(first,second)
        self.assertEqual(len(record),10)
        for a,b in zip(record[:5],record[5:]):
            self.assertTrue(np.array_equal(a,np.repeat(b[:,:,None],3,axis=2)))

    def test_incomplete_batch_falls_back_without_losing_original(self):
        class Broken:
            calls=0
            def windows_views(self,frames):
                return []
            def windows_details(self,pixels):
                self.calls+=1
                line=(OCRLine("original",(32,32,48,46)),)
                return line,line
        backend=Broken()
        result=review_words(backend,self.frame,self.prepared,self.plan,self.restored)
        self.assertEqual(backend.calls,5)
        self.assertEqual(result.raw,"original")

    def test_invalid_view_counts_not_accepted(self):
        backend=_Worker([],backend="windows")
        with patch.object(backend,"_exchange",return_value=[[]]*4):
            self.assertRaises(ValueError,backend.windows_views,[self.frame]*5)
        self.assertRaises(ValueError,backend.windows_views,[self.frame]*4)
