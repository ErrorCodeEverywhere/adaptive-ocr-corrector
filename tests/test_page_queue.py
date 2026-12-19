"""The optional queue ranks image results without editing them or reading again."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/ocr-context-corrector/scripts"))
from adaptive_ocr import MixedPage, image_cli


def sample(text, warnings=("check-small-text",)):
    return MixedPage((200, 30), (), text, text, warnings, bool(warnings), "single")


class PageQueueTests(unittest.TestCase):
    def test_order_is_stable_and_keeps_source_flags(self):
        from adaptive_ocr import rank_pages
        clean = sample("The boy went home.")
        broken = sample("The b0y w•nt h0me.")
        missing = sample("", ("region-failed",))
        unflagged = sample("Normal text here.", ())
        rows = rank_pages(iter([clean, broken, missing, clean, unflagged]))
        self.assertEqual([row.index for row in rows], [2, 1, 0, 3, 4])
        self.assertTrue(rows[2].review_required)
        self.assertFalse(rows[-1].review_required)
        self.assertEqual(rows[0].warnings, ("region-failed",))
        self.assertEqual(clean.text, clean.raw)
        self.assertEqual(broken.warnings, ("check-small-text",))
        self.assertEqual(rank_pages([]), [])

    def test_cli_rank_only_output_has_no_text_and_one_read_per_image(self):
        reader = unittest.mock.MagicMock()
        reader.read_page.side_effect = [sample("Private reference one."), sample("Unre•dable zzzxwq.")]
        output = io.TextIOWrapper(io.BytesIO(), encoding="utf8")
        argv = ["image", __file__, __file__, "--engine", "auto", "--page", "--review-queue"]
        with patch.object(sys, "argv", argv), patch.object(image_cli, "_reader",
                return_value=contextlib.nullcontext(reader)), contextlib.redirect_stdout(output):
            image_cli.main()
        data = output.buffer.getvalue()
        self.assertNotIn(b"Private", data)
        self.assertNotIn(b"zzzxwq", data)
        self.assertNotIn(str(__file__).encode(), data)
        self.assertEqual(reader.read_page.call_count, 2)
        self.assertEqual([row["index"] for row in json.loads(data)], [1, 0])

    def test_cli_queue_requires_page(self):
        with patch.object(sys, "argv", ["image", __file__, "--review-queue"]), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            image_cli.main()
