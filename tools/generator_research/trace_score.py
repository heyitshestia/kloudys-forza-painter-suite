"""Replay captured Genesis plus matched guided replacements. No generator invocation."""
import json
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import psutil
from benchmark import ROOT, SCALE, Image, digest, dump, edge_mask, roundtrip
from trace_data import new_output
from line_fidelity import measure, stations


def load(path):
    return json.loads(path.read_text())


def native_base(raw, size):
    w,h=size
    header,*body=raw["shapes"]
    if header["type"]!=1 or header["data"]!=[0,0,w,h] or header["color"][3]!=255:
        raise ValueError("expected dimension header with opaque Genesis background")
    base=[dict(type=2,data=[SCALE*w//2,SCALE*h//2,SCALE*w,SCALE*h,0],color=header["color"])]
    for s in body:
        if s["type"] not in (2,16) or len(s["data"])!=5 or s["color"][3]!=255:
            raise ValueError("unsupported Genesis primitive; no silent approximation")
        base.append(dict(type=s["type"],data=[v*SCALE for v in s["data"][:4]]+[s["data"][4]],color=s["color"]))
    return base


def metrics(ref, actual):
    d=actual.astype(np.float64)-ref
    edges=edge_mask(ref)
    return dict(rmse=float(np.sqrt((d*d).mean())),mae=float(abs(d).mean()),
                edge_mae=float(abs(d[edges]).mean()) if edges.any() else None)


def run(dataset,capture,replay,output):
    out=new_output(output)
    doc=load(dataset/"dataset.json")
    captures=load(capture/"capture.json")
    actual_binary=digest(ROOT/"KloudysGalateaGenesis.exe")
    profile=digest(ROOT/"settings/b.shaded-art.ini")
    rows=[]; excluded=[]; times=[]
    for c in doc["cases"]:
        case=c["name"]
        src=dataset/case
        if any(digest(src/p)!=v for p,v in c["hashes"].items()):
            raise ValueError("source or gesture hash mismatch")
        with Image.open(src/"reference.png") as im:
            ref=np.array(im.convert("RGB"))
            if list(im.size)!=c["size"] or im.convert("RGBA").tobytes()!=(src/"visible.rgba").read_bytes():
                raise ValueError("visible snap frame differs from Genesis input")
        owner=None
        if (src/"line-owner.png").is_file():
            with Image.open(src/"line-owner.png") as im:
                owner=np.array(im)
        fields=stations(ref,load(src/"lines.json"),owner)
        control=measure(ref,fields)
        if any(m["stations"]!=m["hits"] or m["width_mae_px"] or m["cross_section_rgb_mae"]
               for m in control.values()): raise ValueError("reference self-control failed")
        blank=measure(np.zeros_like(ref),fields)
        if any(m["hits"] for m in blank.values()): raise ValueError("blank accepted as a continuous line")
        edits=load(replay/(case+".json"))
        if {(e["snap"],e["variable"]) for e in edits}!={(False,False),(False,True),(True,False),(True,True)} or len(edits)!=4:
            raise ValueError("expected paired 2x2 design")
        n=len(edits[0]["shapes"])
        if any(len(e["shapes"])!=n for e in edits):
            raise ValueError("unequal guided cost")
        for budget in doc["budgets"]+(doc["complex_budgets"] if c["split"]=="holdout" else []):
            (record,)=[r for r in captures if r["case"]==case and r["budget"]==budget]
            folder=capture/f"{case}-{budget}"
            if (record["seed"]!=doc["seed"] or record["binary_sha256"]!=actual_binary
                    or record["profile_sha256"]!=profile or record["input_sha256"]!=c["hashes"]["reference.png"]
                    or digest(folder/"input.png")!=record["input_sha256"]
                    or digest(folder/"original.json")!=record["geometry_sha256"]
                    or digest(folder/"settings.ini")!=record["settings_sha256"]):
                raise ValueError("Genesis capture fingerprint mismatch")
            base=native_base(load(folder/"original.json"),c["size"])
            if len(base)!=record["actual"]:
                raise ValueError("Genesis capture count mismatch")
            if len(base)!=budget or n>=budget:
                excluded.append([case,budget,len(base),n]);continue
            root=out/f"{case}-{budget}"
            root.mkdir()
            images=[ref]
            for name,shapes in [("genesis",base)]+[
                    (("snap" if e["snap"] else "free")+"-"+("width" if e["variable"] else "fixed"),
                     base[:-n]+e["shapes"]) for e in edits]:
                start=perf_counter()
                dest=root/name
                dest.mkdir()
                if len(shapes)!=budget: raise ValueError("paid layer count")
                native=roundtrip(dest,shapes,c["size"],raw_precision=True,check_pixels=True)
                crops={}
                for key,(x0,y0,x1,y1) in c["crops"].items():
                    crops[key]=metrics(ref[y0:y1,x0:x1],native[y0:y1,x0:x1])
                rows.append(dict(case=case,split=c["split"],budget=budget,method=name,
                                 paid=len(shapes),edited=0 if name=="genesis" else n,
                                 whole=metrics(ref,native),crops=crops,lines=measure(native,fields),
                                 **load(dest/"roundtrip.json"),
                                 native_sha256=digest(dest/"native.png"),group_sha256=digest(dest/"C_group")))
                times.append(perf_counter()-start)
                images.append(native)
            # Six columns in exact source order: target, Genesis, free/fixed,
            # free/width, snap/fixed, snap/width. Same coordinates and enlargement.
            for key,(x0,y0,x1,y1) in c["crops"].items():
                strip=np.concatenate([a[y0:y1,x0:x1] for a in images],axis=1)
                im=Image.fromarray(strip)
                path=root/(key+".png")
                im.resize((im.width*2,im.height*2),Image.Resampling.NEAREST).save(path)
                with Image.open(path) as saved:
                    if not np.array_equal(np.asarray(saved)[::2,::2],strip): raise ValueError("crop replay")
    peak=getattr(psutil.Process().memory_info(),"peak_wset",None)
    dump(out/"resources.json",dict(score_process_peak_working_set_bytes=peak,row_wall_seconds=times,
                                   replay_cli_memory=load(replay/"memory.json")))
    dump(out/"summary.json",dict(rows=rows,excluded=excluded,dataset_sha256=digest(dataset/"dataset.json"),
                                 capture_sha256=digest(capture/"capture.json"),
                                 replay_sha256={c["name"]:digest(replay/(c["name"]+".json")) for c in doc["cases"]}))
    print(f"{len(rows)} exact native rows; {len(excluded)} excluded")


if __name__=="__main__":
    run(*(Path(p).resolve() for p in sys.argv[1:]))
