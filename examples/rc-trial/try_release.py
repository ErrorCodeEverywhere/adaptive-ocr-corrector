"""Offline example using a temporary database. No user settings or history."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

SCRIPTS = Path(__file__).resolve().parents[2]/"skills/ocr-context-corrector/scripts"


def invoke(script, *options, request=None):
    command = [sys.executable, "-I", "-B", str(SCRIPTS/script), *map(str,options)]
    payload = json.dumps(request).encode() if request is not None else None
    return json.loads(subprocess.check_output(command, input=payload))


def require(ok, label):
    if not ok:
        raise RuntimeError("Trial failed at " + label)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db, backup, copy = [root/name for name in ("trial.db","snapshot.db","restored.db")]
        profile = ["--project","trial","--db",db]
        run = ["-",*profile,"--save"]
        test = invoke("context.py","--self-test")
        require(test["ok"],"self-test")
        print("1. Offline checks passed",test["version"])
        report = invoke("context.py",*run,request={"fields":[
            {"id":"food","raw":"HOM","context":"火腿"},
            {"id":"code","raw":"H0M"},
            {"id":"ambiguous","raw":"FUN","context":"粉丝们玩得开心"},
            {"id":"new","raw":"MISQ","context":"soybean"}]})
        rows = report["fields"]
        require([x["status"] for x in rows[:3]]==["suggestion","protected","review"],"review")
        require(rows[0]["raw"]=="HOM" and rows[0]["value"]=="HAM","preserving input")
        print("2. HOM -> HAM, protected identifier unchanged, ambiguous field flagged")
        invoke("context.py",*run,request={"feedback":[
            {"id":"new","raw":"MISQ","actual":"MISO","cues":["soybean"],"source":"user"}]})
        result = invoke("context.py","-",*profile,request={"fields":[
            {"id":"later","raw":"MISQ","context":"soybean"}]})
        require(result["fields"][0]["value"]=="MISO","persistence")
        print("3. Confirmed feedback survived a new process")
        before = invoke("database.py","backup",db,backup)
        invoke("context.py",*run,request={"retract":["new"]})
        after = invoke("database.py","check",db)
        require(before["confirmed"]==1 and after["confirmed"]==0,"retraction")
        print("4. Retracted one confirmation")
        restored = invoke("database.py","restore",backup,copy)
        require(restored["confirmed"]==1,"restore")
        require(invoke("database.py","check",db)["confirmed"]==0,"separate copy")
        print("5. Restored the original label to a new file")
    print("PASS. Temporary trial data removed.")


if __name__=="__main__":
    main()
