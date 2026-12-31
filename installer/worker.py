"""Private subprocess for a single task or a sequential batch of images."""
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


def limit_image_threads():
    if os.environ.get("AOC_LOW_RESOURCE")=="1":
        import cv2
        cv2.setNumThreads(1)


def prepare(data, mode, source, output):
    from dataclasses import asdict
    from setup_core import Installation, SCRIPTS
    sys.path.insert(0, str(Installation(data).package_dir("image")))
    sys.path.insert(0, str(SCRIPTS))
    from adaptive_ocr import preprocess_image
    limit_image_threads()
    from adaptive_ocr.batch import decode_image
    prepared = preprocess_image(decode_image(Path(source).read_bytes()), mode=mode)
    prepared.save(output)
    return asdict(prepared.plan)


def main(action, data, name, config, *paths):
    from setup_core import Installation, SCRIPTS, PREPARATION
    from functools import partial
    installation=Installation(data)
    installation.require_engine(name)
    sys.path.insert(0,str(installation.package_dir("image")))
    sys.path.insert(0,str(SCRIPTS))
    import cv2
    import numpy as np
    limit_image_threads()
    if action=="probe":
        frame=np.full((110,730,3),255,np.uint8)
        cv2.putText(frame,"Adaptive OCR example",(22,72),cv2.FONT_HERSHEY_SIMPLEX,1.7,(5,5,5),3,cv2.LINE_AA)
        source=frame
    elif action=="read" or (action=="compare" and name in PREPARATION):
        from adaptive_ocr.batch import decode_image
        source=decode_image(Path(paths[0]).read_bytes())
    else:
        raise ValueError("Unknown action")
    return read_page(installation, name, config, source, action, partial(open_reader, installation))


def read_page(installation, name, config, source, action, acquire, *, small_text=False):
    from setup_core import PROFILES, PREPARATION, processing_history
    from adaptive_ocr import OCRRouter, Pipeline
    from contextlib import ExitStack
    from adaptive_ocr.page_review import checked
    from functools import partial
    data = installation.data
    choice = None
    if small_text:
        if name != "windows" or action != "read":
            raise ValueError("Small text requires a fixed Windows read")
        from time import perf_counter
        started = perf_counter()
        from adaptive_ocr.small_text import identifier_lines, prepare
        from adaptive_ocr.pipeline import PreparedImage
        import numpy as np
        extra = {}
        with acquire(name, config) as reader:
            pipeline = Pipeline(reader, preprocessing="small-text", correction=False)
            prepared = pipeline.preprocess(source)
            run = pipeline.run(prepared)
            if small_text == "verify":
                # Reuse one reading when the pixels are identical. Never send a
                # second request to an unselected engine or use learned choices.
                prior, plan = prepare(source, legacy=True)
                same = np.array_equal(prior, prepared.image)
                old = run if same else pipeline.run(PreparedImage(prior, plan, 0.0))
                extra = dict(id_comparison=dict(candidate=run.reading, baseline=old.reading,
                                                 matches=run.reading==old.reading, calls=1 if same else 2))
                if run.reading != old.reading:
                    run = old
        conflict = extra and not extra["id_comparison"]["matches"]
        spans = ((0,len(run.reading)),) if conflict and run.reading else identifier_lines(run.reading)
        flags = (*run.warnings,"check-id-conflict") if conflict else run.warnings
        return dict(text=run.reading, raw=run.raw, engine=PROFILES[name],
                    protected_lines=spans, **extra,
                    used=[PROFILES[name]], review=True, warnings=flags,
                    small_text=run.plan.reason, scale=run.plan.scale,
                    horizontal_scale=run.plan.horizontal_scale,
                    page_ms=(perf_counter()-started)*1000)
    if action == "read" and name in PREPARATION and config.get("processing_project"):
        from dataclasses import asdict
        history = processing_history(data, config["processing_project"], name)
        choice = asdict(history.choose(source))
        if choice["method"] != "default":
            from time import perf_counter
            start = perf_counter()
            try:
                with acquire(name, config) as reader:
                    mode = "direct" if choice["method"] == "direct" else history.mode
                    run = Pipeline(reader, preprocessing=mode, correction=False).run(source)
                if run.reading.strip() and not run.warnings:
                    return checked(dict(text=run.reading, raw=run.raw, engine=PROFILES[name], used=[PROFILES[name]],
                                review=True, warnings=["check-learned-reading"], processing=choice,
                                page_ms=(perf_counter()-start)*1000))
            except (ValueError, RuntimeError, OSError):
                pass
            choice.update(method="default", reason="fallback")
    from time import perf_counter
    with ExitStack() as stack:
        if name == "auto":
            if action != "read":
                raise ValueError("Choose individual engines to install")
            factories = {PROFILES[k]: partial(acquire, k) for k in installation.ready_engines()}
            router = OCRRouter(factories=factories, strategy="adaptive")
        elif name == "windows" and action != "probe":
            reader = stack.enter_context(acquire(name,config))
            # An adapter supplied by a host may implement line reads without
            # the Windows view API. Retain its routed path without opting it in.
            router = (None if getattr(reader.engine,"backend",None)=="windows"
                      else OCRRouter({PROFILES[name]:reader},strategy="adaptive"))
        else:
            router = OCRRouter(factories={PROFILES[name]: partial(acquire, name, config)},
                               strategy="adaptive")
        started=perf_counter()
        # Project corrections are applied by the desktop learning pane after review.
        if router is None:
            run=Pipeline(reader,review_policy="shared",correction=False).run(source)
        else:
            stack.enter_context(router)
            run=Pipeline(router,correction=False).run(source)
        result = run.recognition
        used = list(dict.fromkeys(r.result.primary for r in result.regions if r.result))
        output = dict(text=result.text,raw=result.raw,engine=PROFILES.get(name, "auto"),
                      used=used,review=result.review_required,warnings=result.warnings,
                      page_ms=run.timings_ms["ocr"])
        if action!="probe":
            if run.review_evidence is not None:
                output.update(review_evidence=run.review_evidence,
                              warnings=run.warnings,review=run.review_required)
            else:
                checked(output)
            output["page_ms"]=(perf_counter()-started)*1000
    if choice:
        output["processing"] = choice
    if action == "compare":
        # The comparison must never replace the regular page preview.
        try:
            with acquire(name, config) as reader:
                trial = Pipeline(reader, preprocessing=PREPARATION[name], correction=False)
                pair = trial.evaluate(source, compare_direct=True)
                from adaptive_ocr.processing import image_profile, sample_id
                output["pair"] = dict(direct=pair.direct.reading, prepared=pair.result.reading,
                                      times=pair.report.timings_ms)
                if result.decision == "single" and result.text.strip():
                    profile = image_profile(source)
                    if profile:
                        output["sample"] = dict(profile=profile, fingerprint=sample_id(source))
        except (ValueError, RuntimeError, OSError):
            output["comparison_failed"] = True
    return output


def batch_loop(data, name, project, *, single=False, small_text=False):
    """Keep native libraries isolated. Only the current image crosses the pipe."""
    from contextlib import ExitStack, nullcontext, redirect_stdout
    from setup_core import Installation, SCRIPTS, VERSION
    installation = Installation(data)
    installation.require_engine(name)
    sys.path.insert(0,str(installation.package_dir("image")))
    sys.path.insert(0,str(SCRIPTS))
    from adaptive_ocr.batch import IMAGE_BYTES, decode_image
    config = (dict(engine=name,version=VERSION,models=str(installation.models))
              if name=="auto" else installation.config(name))
    if small_text and (not single or name != "windows"):
        raise ValueError("Small text requires a fixed Windows read")
    output = sys.stdout.buffer
    with redirect_stdout(sys.stderr), ExitStack() as stack:
        readers = {}
        limits_applied = False
        def acquire(key, cfg=None):
            if key not in readers:
                readers[key] = stack.enter_context(open_reader(installation,key,cfg))
            return nullcontext(readers[key])
        while True:
            header = sys.stdin.buffer.readline(32)
            if not header:
                return
            size = int(header)
            if not 0 < size <= IMAGE_BYTES:
                raise ValueError("Invalid frame size")
            payload = sys.stdin.buffer.read(size)
            if len(payload)!=size:
                return
            try:
                if (data/"processing.sqlite3").is_file():
                    config["processing_project"] = project
                else:
                    config.pop("processing_project",None)
                if name=="windows" and not readers:
                    # Only the explicitly selected Windows reader can start
                    # here. Importing image libraries can overlap WinRT startup.
                    with acquire(name,config) as reader:
                        start=getattr(reader.engine,"start_windows",None)
                        if callable(start):
                            start()
                if not limits_applied:
                    limit_image_threads()
                    limits_applied = True
                frame = decode_image(payload)
                result = read_page(installation,name,config,frame,"read",acquire,small_text=small_text)
            except Exception as exc:
                result = dict(error=type(exc).__name__)
            finally:
                frame=payload=None
            output.write((json.dumps(result,ensure_ascii=True)+"\n").encode("ascii"))
            output.flush()
            result=None


def open_reader(installation, name, config=None):
    from setup_core import PROFILES, VERSION
    from assets import VISION, trusted_binary, LOCK, matches, tree_digest
    from discovery import valid_reference
    from adaptive_ocr import OCR
    installation.require_engine(name)
    config = config or installation.config(name)
    models = Path(config["models"])
    source = config.get("source")
    group = "vision" if name in VISION else name
    folder = installation.package_dir(group)
    if source:
        if not valid_reference(name,source,VERSION):
            raise ValueError("The original installation is no longer available")
        if source["kind"] == "portable":
            folder = Path(source["path"])/"packages"/(group+"-"+VERSION)
            models = Path(source.get("models") or installation.models)
            if group in ("tess", "paddle"):
                expected = json.loads((HERE/"reuse.json").read_bytes())
                if expected["version"] != VERSION or tree_digest(folder) != expected[group]:
                    raise ValueError("Existing OCR files have changed. No replacement downloaded.")
    key = PROFILES[name]
    if name in ("rapidocr","easyocr"):
        from existing import hashes
        from adaptive_ocr.engines import _Worker
        if not source or source.get("hashes")!=hashes(source):
            raise ValueError("Local Python or OCR weights changed. Verify the original reader again.")
        return OCR(_Worker([source["path"],"-I","-S","-B","-X","utf8",
                            str(HERE/"python_reader.py"),json.dumps(source)],key))
    if name=="umi":
        if not source:
            raise ValueError("Missing Umi-OCR port")
        return OCR.umi(source["port"])
    if name in VISION:
        app=folder/"llama.exe"
        trusted_binary(app,("Hugging Face",))
        for file,spec in LOCK['models'][name].items():
            if not matches(models/file,spec):
                raise ValueError("Model validation failed. Run setup to check the files.")
        manager=OCR.from_gguf(key,server=app,model_dir=models,mode="direct",timeout=120)
    elif name=="windows":
        manager=OCR.windows()
    elif name=="native":
        if not source or not matches(Path(source["path"]), {"sha256":source["sha256"]}):
            raise ValueError("Tesseract executable changed. Check the original installation.")
        manager=OCR.tesseract(source["path"])
    elif name=="tess":
        node=folder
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
        if source and source["kind"] == "python":
            from adaptive_ocr.engines import _Worker
            if not matches(Path(source["path"]), {"sha256":source["sha256"]}):
                raise ValueError("The selected Python executable changed. Check the environment.")
            return OCR(_Worker([source["path"], "-I", "-B", "-X", "utf8",
                                str(HERE/"paddle_environment.py"), str(models)], "paddle"))
        sys.path.insert(0,str(folder))
        threads = 1 if os.environ.get("AOC_LOW_RESOURCE")=="1" else 4
        manager=OCR.from_local(models/'PP-OCRv5_mobile_det',models/'en_PP-OCRv5_mobile_rec',threads=threads)
    else:
        raise ValueError("Unknown engine")
    return manager


if __name__=="__main__":
    if sys.argv[1] in ("batch","single"):
        batch_loop(Path(sys.argv[2]),sys.argv[3],sys.argv[4],single=sys.argv[1]=="single",
                   small_text="verify" if sys.argv[5:]==["--verify-ids"] else sys.argv[5:]==["--small-text"])
    elif sys.argv[1]=="unpack":
        decompress(Path(sys.argv[2]),Path(sys.argv[3]))
    elif sys.argv[1]=="prepare":
        print(json.dumps(prepare(Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5])))
    else:
        try:
            import contextlib
            with contextlib.redirect_stdout(sys.stderr):
                r=main(sys.argv[1],Path(sys.argv[2]),sys.argv[3],json.loads(sys.argv[4]),*sys.argv[5:])
            print(json.dumps(r,ensure_ascii=True))
        except Exception as exc:
            import traceback
            traceback.print_exc()
            sys.exit(1)
