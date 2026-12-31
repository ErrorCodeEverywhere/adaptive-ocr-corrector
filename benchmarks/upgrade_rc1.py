"""Test RC access and rollback using disposable databases made by trusted source trees."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path("skills/ocr-context-corrector/scripts")
SCOPES = (("shop",None), ("shop","windows"), ("shop","tesseract"), ("paper",None))


def run_client(source, path, action):
    sys.path.insert(0, str(source/SCRIPTS))
    from adaptive_ocr import Corrector, __version__
    for project, engine in SCOPES:
        with Corrector(project, path, engine=engine) as c:
            if action == "seed":
                c.add_term("MINT", context=["herb"], variants=["MlNT"])
                for i in range(12):
                    ident = "sample-"+str(i)
                    c.correct("MISQ", context="soybean", occurrence_id=ident)
                    if i < 8:
                        c.learn("MISQ","MISO",cues=["soybean"],source="user",occurrence_id=ident)
                c.correct("A104", protected=True, occurrence_id="locked")
            if action == "retract" and (project,engine)==SCOPES[0]:
                c.retract("sample-0")
                c.correct("CEN",context="size",occurrence_id="new")
                c.learn("CEN","CELL",source="image",cues=["size"],occurrence_id="new")
            info = c.inspect()
            updated = action in ("retract", "read-updated") and (project,engine)==SCOPES[0]
            assert info["confirmed"] == 8
            assert len(info["pending"]) == (5 if updated else 4)
            assert c.correct("MISQ",context="soybean").text == "MISO"
            assert "MINT" in info["terms"]
            assert ("new" in {x["id"] for x in info["feedback"]}) == updated
            assert ("sample-0" in {x["id"] for x in info["pending"]}) == updated
    with Corrector("clean", path) as other:
        assert other.inspect()["confirmed"] == 0
        assert other.correct("MISQ",context="soybean").text=="MISQ"
    print(__version__)


def trial(old):
    if not (old/SCRIPTS/"adaptive_ocr/__init__.py").is_file():
        raise ValueError("Supply a trusted checkout")
    with TemporaryDirectory() as folder:
        path = Path(folder)
        db, backup, restored = (path/f for f in ("history.db","backup.db","new.db"))

        def invoke(source, file, step):
            return subprocess.check_output([sys.executable,"-I","-B",__file__,"--client",str(source),
                                            str(file),step],text=True).strip()

        def tool(*args):
            return json.loads(subprocess.check_output([sys.executable,"-I","-B",
                str(ROOT/SCRIPTS/"database.py"),*map(str,args)]))

        before = invoke(old,db,"seed")
        counts = tool("backup",db,backup)
        assert (counts["events"],counts["scopes"],counts["confirmed"]) == (48,4,32)
        current = invoke(ROOT,db,"retract")
        assert tool("check",db)["events"] == 49
        invoke(old,db,"read-updated")
        assert tool("restore",backup,restored)["events"]==48
        invoke(ROOT,restored,"read")
        invoke(old,restored,"read")
        print(before,"->",current,"->",before,"PASS",flush=True)


if __name__=="__main__":
    if not __debug__:
        raise ValueError("Do not use optimized Python")
    if len(sys.argv)==5 and sys.argv[1]=="--client":
        run_client(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument("checkouts",type=Path,nargs="+")
        for source in parser.parse_args().checkouts:
            trial(source.resolve())
