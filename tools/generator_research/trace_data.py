"""Prepare hash-pinned image/gesture pairs; never writes originals or uses a GUI."""
import json
import math
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from benchmark import CASES, ROOT, Image, ImageDraw, digest, dump, load_case


def new_output(path):
    path = Path(path).resolve()
    if path.is_relative_to(ROOT):
        raise ValueError("use a fresh directory outside the checkout")
    path.mkdir()
    return path


def gesture(points, colour):
    return {"events": [dict(x=x,y=y,width=w) for x,y,w in points], "colour":colour,
            "width":sum(w for _,_,w in points)/len(points)}


def lettering():
    # Hand-authored centreline glyphs on an arch, drawn independently of the tracer.
    im = Image.new("RGB",(320*4,160*4),(37,47,51))
    draw = ImageDraw.Draw(im)
    paths = [[(29,126),(47,64),(84,102)],[(39,102),(66,89)],
             [(115,85),(116,33),(143,31),(153,38),(156,49),(148,57),(121,59),(161,84)],
             [(273,75),(260,58),(239,54),(224,59),(218,75),(221,91),(234,104),(254,107),(269,99)]]
    traces=[]
    for j,path in enumerate(paths):
        pts = [(x,y,3.5+3*math.sin(math.pi*i/(len(path)-1))) for i,(x,y) in enumerate(path)]
        samples=[]
        for i in range(len(pts)-1):
            a,b,c,d=np.array([pts[max(0,i-1)],pts[i],pts[i+1],pts[min(len(pts)-1,i+2)]])
            # Interpolate the C and the R bowl, leaving stem junctions sharp.
            if j==3 or (j==2 and 1<=i<=5):
                samples.extend(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+
                                    (-a+3*b-3*c+d)*t**3) for t in np.arange(32)/32)
            else:
                samples.append(b)
        samples.append(pts[-1])
        for (x,y,w),(xx,yy,ww) in zip(samples,samples[1:]):
            draw.line((4*x,4*y,4*xx,4*yy),fill=(234,207,104),width=round(2*(w+ww)))
        for x,y,w in samples:
            draw.ellipse(((x-w/2)*4,(y-w/2)*4,(x+w/2)*4,(y+w/2)*4),fill=(234,207,104))
        traces.append(gesture([(x+2.25,y-1.5,w) for x,y,w in pts],[234,207,104]))
    return im.resize((320,160),Image.Resampling.LANCZOS),traces


def pinstripe():
    w,h,k=384,192,6
    hi=Image.new("RGB",(w*k,h*k))
    owner=Image.new("L",hi.size)
    draw,ids=ImageDraw.Draw(hi),ImageDraw.Draw(owner)
    for y in range(h*k):
        shade=round(14*math.exp(-((y/k-82)/38)**2))
        draw.line((0,y,w*k,y),fill=(25+shade,42+shade,52+shade))
    colours=[[252,184,68],[240,231,209],[48,193,177],[227,70,89]]
    lines=[];guides=[]
    for j,(rgb,width) in enumerate(zip(colours,[1.3,2.1,1.4,2.6])):
        def point(x):
            y=(120+43*math.sin(x/61)-.17*x+[-5,0,4][j] if j<3 else 37+.34*x+24*math.cos(x/73))
            return (x,y,width*(1+.25*math.sin(x/45)))
        pts=[point(x) for x in range(12,w-12)]
        if j==3:
            p=[(x*k,y*k) for x,y,_ in pts]
            draw.line(p,fill=(27,35,41),width=round(k*6))
            ids.line(p,fill=0,width=round(k*6))
        for (x,y,a),(xx,yy,b) in zip(pts,pts[1:]):
            coords=(x*k,y*k,xx*k,yy*k)
            draw.line(coords,fill=tuple(rgb),width=round(k*(a+b)/2))
            ids.line(coords,fill=j+1,width=round(k*(a+b)/2))
        lines.append(dict(name=["gold","ivory","teal","overcross"][j],owner=j+1,
                          points=[[x,y] for x,y,_ in pts]))
        xs=[18,42,72,102,135,166] if j<3 else [136,154,176,198,219,237]
        guides.append(gesture([(x+.8,y+1.15,a) for x,y,a in map(point,xs)],rgb))
    # A panel break occludes underlying ribbons. It is not a broken target line.
    draw.rectangle((242*k,0,247*k,h*k),fill=(17,29,34))
    ids.rectangle((242*k,0,247*k,h*k),fill=0)
    return (hi.resize((w,h),Image.Resampling.LANCZOS),guides,lines,
            owner)


def prepare(path):
    out=new_output(path)
    rows=[]
    for name in ("lettering","character","cables","pinstripe"):
        folder=out/name
        folder.mkdir()
        lines=[]
        if name=="lettering":
            image,traces=lettering()
            origin="authored ARC control"
            source_sha=digest(Path(__file__))
            crops={"curved-C":[206,47,281,114],"R-counter":[108,24,164,68]}
        elif name=="pinstripe":
            image,traces,lines,owner=pinstripe()
            owner.save(folder/"line-owner.png")
            origin="authored automotive coachline / overcross and panel break"
            source_sha=digest(Path(__file__))
            crops={"stripe-crossing":[133,57,209,139],"panel-gap":[223,29,267,122]}
        else:
            _,_,origin,source_sha=next(c for c in CASES if c[1]==name)
            image=Image.fromarray(load_case(ROOT/origin,source_sha))
            if name=="character":
                crops={"metal-pins":[181,30,293,99],"crossing-fringe":[130,84,219,168]}
                traces=[gesture([(197,40,4),(218,45,5),(238,55,3),(258,66,2)],[71,66,77]),
                        gesture([(150,88,2),(152,111,3),(163,135,2),(182,154,1)],[105,89,93])]
                lines=[dict(name="fringe",points=[[148,83],[147,96],[149,111],[158,130],[170,145],[183,157]]),
                       dict(name="pin-ridge",points=[[197,33],[210,35],[223,39],[236,45],[250,49],[265,52]])]
            else:
                crops={"heart-pin":[195,58,242,111],"cable-over-hair":[186,144,335,208]}
                traces=[gesture([(202,78,2),(210,73,3),(219,78,2),(226,76,2),(230,82,2),
                                 (224,92,3),(214,98,1)],[182,44,119]),
                        gesture([(200,200,4),(221,188,5),(249,180,4),(280,173,4),(306,162,3)],
                                [29,24,34])]
                lines=[dict(name="cable",points=[[199,199],[210,193],[226,185],[247,179],[272,175],[296,168],[312,160]]),
                       dict(name="pin",points=[[203,77],[208,74],[214,75],[219,79],[225,76],[231,79],[232,85],[227,92],[216,100]])]
        image.save(folder/"reference.png")
        (folder/"visible.rgba").write_bytes(image.convert("RGBA").tobytes())
        dump(folder/"gestures.json",traces)
        dump(folder/"lines.json",lines)
        rows.append(dict(name=name,split="dev" if name=="lettering" else "holdout",
                         source=origin,source_sha256=source_sha,size=image.size,crops=crops,
                         hashes={p.name:digest(p) for p in sorted(folder.iterdir())}))
    dump(out/"dataset.json",dict(cases=rows,budgets=[64,128,192],complex_budgets=[256,1024],seed=11061101))


if __name__=="__main__":
    prepare(sys.argv[1])
