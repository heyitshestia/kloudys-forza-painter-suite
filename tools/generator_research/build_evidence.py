"""Build compact publishable numeric/visual evidence from completed external run directories."""
import base64
import html
import io
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import Image, ROOT, digest
from trace_data import new_output


def read(path):
    return json.loads(path.read_text())


def compact(value):
    return json.dumps(value,ensure_ascii=True,separators=(",",":"),allow_nan=False)


def image_tag(im,desc):
    buf=io.BytesIO()
    im.convert("RGB").save(buf,format="WEBP",quality=74,method=4)
    with Image.open(io.BytesIO(buf.getvalue())) as check:
        check.load()
        if check.size!=im.size: raise ValueError("evidence image dimensions changed")
    data=base64.b64encode(buf.getvalue()).decode("ascii")
    return f'<img width="{im.width}" height="{im.height}" alt="{html.escape(desc)}" src="data:image/webp;base64,{data}">'


def assemble(dataset,capture,replay,scores,browser,memory,out):
    out=new_output(out)
    data=read(dataset/"dataset.json")
    baseline=read(capture/"capture.json")
    report=read(scores/"summary.json")
    if report["capture_sha256"]!=digest(capture/"capture.json") or report["dataset_sha256"]!=digest(dataset/"dataset.json"):
        raise ValueError("mismatched study artifacts")
    # One row per algorithm and exact case/budget. Keep full precision in run summary.
    keys=["rmse","mae","edge_mae"]
    line_keys=["stations","excluded","hits","longest_hit_px","longest_miss_px","longest_reference_px",
               "width_mae_px","cross_section_rgb_mae"]
    rows=[]
    def values(obj,fields): return [round(obj[k],5) if isinstance(obj[k],float) else obj[k] for k in fields]
    for r in report["rows"]:
        rows.append(dict(case=r["case"],budget=r["budget"],method=r["method"],edited=r["edited"],
                         full=values(r["whole"],keys),crops={k:values(v,keys) for k,v in r["crops"].items()},
                         lines={k:values(v,line_keys) for k,v in r["lines"].items()},
                         rt=[r["changed_2x_pixels"],r["max_channel_delta"]],
                         png=r["native_sha256"],group=r["group_sha256"]))
    methods=["genesis","free-fixed","free-width","snap-fixed","snap-width"]
    receipts={}
    for label,root in [("prepare",dataset.parent),("capture",capture.parent),("replay",replay.parent),
                       ("score",scores.parent),("browser",browser.parent),("lookup",memory.parent)]:
        fp=root/"instrumentation.txt"
        if fp.is_file():
            match=re.search(r"exit=(\d+) job_pids_seen=(\d+) foreground_matches=(\d+)",fp.read_text())
            if not match or match[1]!="0" or match[3]!="0":raise ValueError("invalid private runner receipt")
            receipts[label]=[int(x) for x in match.groups()]
    source_files=["trace-core.js","trace-ui.js","tracer.html","replay-traces.cjs","trace_data.py","trace_score.py",
                  "line_fidelity.py","genesis_capture.py","benchmark.py","test-browser.cjs","build_evidence.py"]
    header=dict(schema="kfps-tracer-evidence/1",fields=keys,line_fields=line_keys,
        rt_fields=["changed_pixels_at_2x","max_channel_delta"],methods=methods,
        dataset=data,summary_sha256=digest(scores/"summary.json"),replay_sha256=report["replay_sha256"],
        sources={s:digest(Path(__file__).parent/s) for s in source_files},excluded=report["excluded"],
        capture=baseline,browser=read(browser/"browser.json"),resources=read(scores/"resources.json"),
        boundary_lookup=[json.loads(l) for l in memory.read_text().splitlines() if l.startswith("{")],
        receipts_exit_pids_foreground=receipts)
    head=json.dumps(header,ensure_ascii=True,indent=2,allow_nan=False)
    (out/"rows.json").write_text(head[:-2]+',\n  "rows":[\n'+",\n".join(compact(r) for r in rows)+"\n  ]\n}\n",encoding="ascii")
    parts=['''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<title>Boundary pen: native comparisons</title><style>body{background:#202526;color:#eee;font:15px system-ui;margin:1.2rem}section{overflow:auto;border-top:1px solid #576160}figure{margin:8px 0}img{display:block;height:auto}p,figcaption{max-width:76ch}figcaption{color:#bdcdc9}</style>
<h1>Boundary pen: native comparisons</h1><p>Each strip, left to right: source, untouched Genesis, free/fixed, free/variable, snap/fixed, snap/variable. The four edits have supplied operator gestures. These are compact lossy previews, not the pixels used to score.</p>''']
    for c in data["cases"]:
        case=c["name"]
        budget=max(r["budget"] for r in rows if r["case"]==case)
        folder=scores/f"{case}-{budget}"
        paths=[dataset/case/"reference.png"]+[folder/m/"native.png" for m in methods]
        parts.append(f'<section><h2>{case} | {budget} paid layers</h2>')
        for key,bounds in [("Full frame",None),*c["crops"].items()]:
            thumbs=[]
            for path in paths:
                with Image.open(path) as src:
                    im=src.convert("RGB") if bounds is None else src.crop(bounds).convert("RGB")
                    w=152; h=round(im.height*w/im.width)
                    thumbs.append(im.resize((w,h),Image.Resampling.LANCZOS if bounds is None else Image.Resampling.NEAREST))
            strip=Image.new("RGB",(w*len(thumbs),h))
            for i,im in enumerate(thumbs):strip.paste(im,(i*w,0))
            parts.append('<figure><figcaption>'+key+(' | '+str(bounds) if bounds else '')+
                         '</figcaption>'+image_tag(strip,case+" "+key)+'</figure>')
        parts.append('</section>')
    parts.append('<section><h2>Headless shell | actual UI</h2>')
    for name in ("desktop","mobile"):
        with Image.open(browser/(name+".png")) as im:
            im.thumbnail((570,360),Image.Resampling.LANCZOS)
            parts.append(image_tag(im,name+" viewport"))
    parts.append('</section></html>')
    (out/"gallery.html").write_text("\n".join(parts)+"\n",encoding="ascii")
    print(len(rows),"rows; compact gallery bytes:",(out/"gallery.html").stat().st_size)


if __name__=="__main__":
    assemble(*(Path(v).resolve() for v in sys.argv[1:]))
