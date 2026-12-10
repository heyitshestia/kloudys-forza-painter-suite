"""Reopen the two actual shell downloads with the product native codec and renderer."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from benchmark import Image,codec,io,json,render_typecode_layers_canvas
from trace_data import new_output

src=Path(sys.argv[1])
out=new_output(sys.argv[2])
for name in ("desktop","mobile"):
    path=src/(name+"-native.json")
    shapes=json.loads(path.read_text())["shapes"]
    w,h=shapes[0]["data"][2:]
    group=out/(name+".cgroup")
    codec.write_cgroup_file(group,codec.build_flat_cgroup_from_json(path))
    layers=codec.read_flat_cgroup(group)["layers"]
    assert len(layers)==len(shapes)-1
    decoded=[dict(type=0x100000+l["shape_id"],data=l["data"],color=l["color_rgba"]) for l in layers]
    body=render_typecode_layers_canvas(decoded,w//4,h//4,(0,-h,w,0),strict_assets=True)
    target=out/(name+".png")
    target.write_bytes(body)
    with Image.open(target) as im:
        assert im.size==(120,96) and im.getchannel("A").getextrema()==(0,255)
    print(name,len(layers),"paid layers; strict native artwork reopened")
