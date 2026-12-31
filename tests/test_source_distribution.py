"""Source distribution tests for the frozen b22 snapshot."""
import csv
import hashlib
from pathlib import Path
import re
import unittest
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "skills/ocr-context-corrector/scripts/adaptive_ocr"



def check_download_targets(case, filename, text):
    """Allow only the four release files named on the two 1.1.0 landing pages."""
    from pathlib import Path
    name = Path(filename).name
    if name not in ("README.md", "README.zh-CN.md"):
        case.assertNotIn("releases/download/", text)
        return
    project = "https://github.com/ErrorCodeEverywhere/adaptive-ocr-corrector"
    prefix = project + "/releases/download/v1.1.0/"
    assets = {
        "win": "Adaptive-OCR-1.1.0-Setup-x64.exe",
        "wheel": "adaptive_ocr_corrector-1.1.0-py3-none-any.whl",
        "source": "adaptive-ocr-corrector-1.1.0-source.zip",
        "hashes": "SHA256SUMS.txt",
    }
    found = [line for line in text.splitlines() if "releases/download/" in line]
    case.assertCountEqual(found, [f"[{key}]: {prefix}{file}" for key, file in assets.items()])
    case.assertIn("[release]: " + project + "/releases/tag/v1.1.0", text.splitlines())
    for key in [*assets, "release"]:
        case.assertIn(f"][{key}]", text)
    case.assertNotIn("untagged-", text)


class DistributionTests(unittest.TestCase):
    def test_notices_and_license(self):
        self.assertEqual((ROOT / "THIRD-PARTY.md").read_bytes(), (LIB / "THIRD-PARTY.md").read_bytes())
        for path in [ROOT / "LICENSE", ROOT / "skills/ocr-context-corrector/LICENSE"]:
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                             "d5cc3f93b16bc0a9e293e4cf3c4d8631cd44aa560b76abc9c6f95bc0b68d663b")
        for filename in ("CMU-LICENSE.txt", "cmudict-package-LICENSE.txt", "jieba-LICENSE.txt", "DejaVu-LICENSE.txt"):
            self.assertGreater((LIB / filename).stat().st_size, 500)

    def test_source_only_entry_points(self):
        for filename in ("README.md", "README.zh-CN.md", "START-HERE.md", "RELEASE.md"):
            doc = (ROOT / filename).read_text("utf8")
            check_download_targets(self, filename, doc)
            for target in re.findall(r"\]\(([^)\s]+)\)", doc):
                path = target.split("#")[0]
                if path and ":" not in path:
                    self.assertTrue((ROOT / path).exists(), path)
        self.assertFalse(list((ROOT / "benchmarks").glob("sample-*.png")))

    def test_snapshot_measurements_and_bars(self):
        with (ROOT / "results/b22-methods.csv").open(encoding="utf8") as f:
            records = list(csv.DictReader(f))
        self.assertEqual(len(records), 144)
        names = sorted({r["engine"] for r in records})
        self.assertEqual(len(names), 6)
        for size in ("pooled", "100", "75", "50"):
            scale = "all" if size == "pooled" else size
            for mobile in (False, True):
                filename = "engines-" + scale + ("-mobile" if mobile else "") + ".svg"
                doc = ET.parse(ROOT / "figures" / filename)
                text = [e.text for e in doc.iter() if e.tag.endswith("}text")]
                for name in names:
                    rows = {r["method"]: r for r in records
                            if r["engine"] == name and r["scale_percent_or_pooled"] == size}
                    self.assertEqual(len(rows), 6)
                    labels = text[text.index(name) + 1:text.index(name) + 4]
                    for i, key in enumerate(("Engine alone", "Engine with 2x enlargement only",
                                             "Engine with Adaptive OCR b22 and English review")):
                        r = rows[key]
                        self.assertEqual(int(r["inputs"]), 144 if scale == "all" else 48)
                        count = int(r["reference_characters"])
                        self.assertEqual(count, 28956 if scale == "all" else 9652)
                        self.assertEqual(labels[i], f"{100 * (1 - int(r['edits']) / count):.2f}%")

    def test_matching_asset_checksums(self):
        with (ROOT / "results/asset-checksums.csv").open(encoding="utf8") as f:
            hashes = {r["filename"]: r["sha256"] for r in csv.DictReader(f)}
        self.assertEqual(len(hashes), 15)
        for filename, digest in hashes.items():
            self.assertEqual(hashlib.sha256((LIB / filename).read_bytes()).hexdigest(), digest, filename)

