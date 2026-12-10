"""Serial capture of the shipped console generator. On Windows fail closed off a private job desktop."""
import argparse
import configparser
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import psutil

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BINARY_SHA="40f362aa4fafcef3f9985a064b3bc32accd8ff46ed330dcecb2d2b41f1444f11"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def isolated_windows():
    if sys.platform!="win32":
        raise RuntimeError("capture requires the isolated Windows GPU host; offline scoring does not")
    from ctypes import wintypes as W
    u,k=ctypes.windll.user32,ctypes.windll.kernel32
    u.GetThreadDesktop.restype=W.HANDLE
    desktop=u.GetThreadDesktop(k.GetCurrentThreadId())
    name=ctypes.create_unicode_buffer(256)
    used=W.DWORD()
    if not u.GetUserObjectInformationW(W.HANDLE(desktop),2,name,ctypes.sizeof(name),ctypes.byref(used)):
        raise RuntimeError("cannot identify generator desktop")
    import win32job
    limits=win32job.QueryInformationJobObject(None,win32job.JobObjectExtendedLimitInformation)
    flags=limits["BasicLimitInformation"]["LimitFlags"]
    if (not name.value.startswith("KFPS-check-") or not flags & 0x2000 or flags & (0x800|0x1000)):
        raise RuntimeError("private desktop and kill-on-close non-breakaway job required")
    k.SetErrorMode(0x0001|0x0002|0x8000)


def gpu():
    exe=Path(os.environ["SystemRoot"])/"System32/nvidia-smi.exe"
    line=subprocess.check_output([str(exe),"--query-gpu=temperature.gpu,memory.used,memory.total",
        "--format=csv,noheader,nounits"],creationflags=subprocess.CREATE_NO_WINDOW,
        stdin=subprocess.DEVNULL,timeout=5,text=True)
    readings=[list(map(float,l.split(","))) for l in line.strip().splitlines()]
    if not readings or any(not all(map(math.isfinite,(t,mem,cap))) or
                           t>=80 or cap<=0 or mem>=.9*cap for t,mem,cap in readings):
        raise RuntimeError(f"GPU guard: {readings}")
    if psutil.virtual_memory().available < 2*(1024**3):
        raise RuntimeError("less than 2 GiB available")
    return readings


def capture(dataset,out,smoke,recipe=False):
    if out.is_relative_to(ROOT): raise ValueError("use a fresh external output")
    if not recipe:
        isolated_windows()
        lane=Path(os.environ["TEMP"]).resolve().parent
        if not (out.is_relative_to(lane) and Path.cwd().resolve().is_relative_to(lane)):
            raise RuntimeError("capture cwd and output must be in the private job lane")
    exe=ROOT/"KloudysGalateaGenesis.exe"
    profile=ROOT/"settings/b.shaded-art.ini"
    if sha(exe)!=BINARY_SHA:
        raise ValueError("unreviewed generator executable")
    doc=json.loads((dataset/"dataset.json").read_text())
    out.mkdir()
    rows=[]
    for case in doc["cases"][:1] if smoke else doc["cases"]:
        budgets=doc["budgets"]+(doc["complex_budgets"] if case["split"]=="holdout" else [])
        for budget in budgets[:1] if smoke else budgets:
            folder=out/(case["name"]+"-"+str(budget))
            folder.mkdir()
            source=dataset/case["name"]/"reference.png"
            if sha(source)!=case["hashes"]["reference.png"]:
                raise ValueError("input drift")
            shutil.copyfile(source,folder/"input.png")
            ini=configparser.ConfigParser(interpolation=None)
            ini.optionxform=str
            ini.read_string("[profile]\n"+profile.read_text())
            stop=budget-1  # opaque Genesis backdrop is a paid native rectangle
            ini["profile"].update(dict(maxThreads="2",maxResolution="384",randomSamples="8192",
                mutatedSamples="1024",stopAt=str(stop),saveAt=str(stop),saveEvery=str(stop),
                previewEvery=str(stop),randomRefineTopK="1024"))
            (folder/"settings.ini").write_bytes("".join(f"{k} = {v}\r\n" for k,v in ini["profile"].items()).encode("ascii"))
            args=[str(exe),"--settings","settings.ini","--output","original","--seed",str(doc["seed"]),"input.png"]
            if recipe:
                rows.append(dict(cwd=folder.name,executable_sha256=BINARY_SHA,args=args[1:],
                                 input_sha256=sha(folder/"input.png"),settings_sha256=sha(folder/"settings.ini")))
                continue
            env=dict(os.environ,GOMAXPROCS="2",CUDA_CACHE_DISABLE="1",CUDA_CACHE_PATH=str(folder/"cuda-cache"))
            telemetry=[gpu()]
            start=time.monotonic()
            peak=0
            with (folder/"genesis.log").open("wb") as log:
                with subprocess.Popen(args,cwd=folder,env=env,stdin=subprocess.DEVNULL,
                        stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|
                        subprocess.BELOW_NORMAL_PRIORITY_CLASS) as proc:
                    try:
                        worker=psutil.Process(proc.pid)
                        while proc.poll() is None:
                            try:
                                mem=worker.memory_info()
                                peak=max(peak,mem.peak_wset)
                            except psutil.NoSuchProcess:
                                break
                            if time.monotonic()-start>180 or peak>1.5*1024**3:
                                raise RuntimeError("Genesis time/RSS guard")
                            if time.monotonic()-start > 2*len(telemetry):
                                telemetry.append(gpu())
                            time.sleep(.10)
                    finally:
                        if proc.poll() is None:
                            proc.kill()
                    if proc.wait()!=0:
                        raise RuntimeError(f"Genesis failed; see {folder/'genesis.log'}")
            raw=json.loads((folder/"original.json").read_text())
            if raw["shapes"][0]["color"][3]!=255:
                raise ValueError("unexpected Genesis backdrop")
            rows.append(dict(case=case["name"],budget=budget,actual=len(raw["shapes"]),seed=doc["seed"],argv=args[1:],
                binary_sha256=BINARY_SHA,profile_sha256=sha(profile),input_sha256=sha(source),
                settings_sha256=sha(folder/"settings.ini"),geometry_sha256=sha(folder/"original.json"),
                elapsed_s=time.monotonic()-start,peak_working_set_bytes=peak,gpu_samples=telemetry))
            print(case["name"],budget,round(rows[-1]["elapsed_s"],2),flush=True)
    (out/("commands.json" if recipe else "capture.json")).write_text(json.dumps(rows,indent=2))


def verify_frozen(out,evidence):
    # Accept only bytes matching the durable observed captures, never a look-alike image.
    records=json.loads(evidence.read_text())["capture"]
    for r in records:
        folder=out/f"{r['case']}-{r['budget']}"
        for filename,key in (("settings.ini","settings_sha256"),("input.png","input_sha256"),("original.json","geometry_sha256")):
            if sha(folder/filename)!=r[key]: raise ValueError(f"unmatched frozen artifact: {folder.name}/{filename}")
    with (out/"capture.json").open("x") as f:json.dump(records,f,indent=2)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("dataset",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("--smoke",action="store_true")
    ap.add_argument("--recipe-only",action="store_true",help="write isolated cwd inputs and argv, run nothing")
    ap.add_argument("--verify-frozen",type=Path,help="bind existing recipe outputs to an exact numeric evidence receipt")
    a=ap.parse_args()
    if a.verify_frozen:
        if a.output.resolve().is_relative_to(ROOT): raise ValueError("external capture required")
        verify_frozen(a.output.resolve(),a.verify_frozen)
    else:
        capture(a.dataset.resolve(),a.output.resolve(),a.smoke,a.recipe_only)
