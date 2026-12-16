"""Private subprocess for a single OCR task. Print only the requested result."""
from pathlib import Path
import json
import os
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))


def decompress(folder,source):
    sys.path.insert(0,str(folder))
    import zstandard
    with source.open('rb') as archive, (folder/'llama.exe').open('xb') as out:
        with zstandard.ZstdDecompressor().stream_reader(archive) as reader:
            for block in iter(lambda:reader.read(1024*1024),b""):
                if out.tell()+len(block)>512*1024**2:
                    raise ValueError("Unexpected runtime size")
                out.write(block)


def main(action, data, name, models, *paths):
    from setup_core import Installation, SCRIPTS, PROFILES
    from assets import VISION, trusted_binary, LOCK, matches
    installation=Installation(data)
    sys.path.insert(0,str(installation.package_dir("image")))
    sys.path.insert(0,str(SCRIPTS))
    if name=="paddle":
        sys.path.insert(0,str(installation.package_dir("paddle")))
    import cv2
    import numpy as np
    from adaptive_ocr import OCR, OCRRouter
    key=PROFILES[name]
    if action=="probe":
        frame=np.full((110,730,3),255,np.uint8)
        cv2.putText(frame,"Adaptive OCR example",(22,72),cv2.FONT_HERSHEY_SIMPLEX,1.7,(5,5,5),3,cv2.LINE_AA)
        source=frame
    elif action=="read":
        source=paths[0]
    else:
        raise ValueError("Unknown action")
    if name in VISION:
        app=installation.package_dir("vision")/"llama.exe"
        trusted_binary(app,("Hugging Face",))
        for file,spec in LOCK['models'][name].items():
            if not matches(models/file,spec):
                raise ValueError("Model validation failed. Run setup to check the files.")
        manager=OCR.from_gguf(key,server=app,model_dir=models,mode="direct",timeout=120)
    elif name=="windows":
        manager=OCR.windows()
    elif name=="tess":
        node=installation.package_dir("tess")
        if not matches(node/'node.exe',LOCK['node']):
            raise ValueError("Node verification failed")
        trusted_binary(node/'node.exe',("OpenJS Foundation","Node.js Foundation"))
        os.environ['PATH']=str(node)+os.pathsep+os.environ.get('PATH','')
        modules=node/'node_modules'
        manager=OCR.tesseract_js(modules/'tesseract.js',modules/'@tesseract.js-data/eng/4.0.0/eng.traineddata.gz')
    elif name=="paddle":
        for file,spec in LOCK['models'][name].items():
            if not matches(models/file,spec):
                raise ValueError("Paddle model verification failed")
        manager=OCR.from_local(models/'PP-OCRv5_mobile_det',models/'en_PP-OCRv5_mobile_rec',threads=4)
    else:
        raise ValueError("Unknown engine")
    with manager as engine, OCRRouter({key:engine},strategy="adaptive") as router:
        result=router.read_page(source,smart=True)
        return dict(text=result.text,raw=result.raw,engine=key,review=result.review_required,warnings=result.warnings)


if __name__=="__main__":
    if sys.argv[1]=="unpack":
        decompress(Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        try:
            import contextlib
            with contextlib.redirect_stdout(sys.stderr):
                r=main(sys.argv[1],Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]),*sys.argv[5:])
            print(json.dumps(r,ensure_ascii=True))
        except Exception as exc:
            import traceback
            traceback.print_exc()
            sys.exit(1)
