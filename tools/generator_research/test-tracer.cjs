"use strict";
// No DOM host, browser, window system, server or child process.
const assert=require("node:assert/strict"), fs=require("node:fs"), path=require("node:path"), vm=require("node:vm");
const T=require("./trace-core.js");
function frame(w,h,pixel) {
  const data=new Uint8ClampedArray(4*w*h);
  for(let y=0;y<h;y++)for(let x=0;x<w;x++)data.set(pixel(x,y),(y*w+x)*4);
  return {width:w,height:h,data};
}
const red=[255,0,0,255],blue=[0,0,255,255],gray=[48,48,48,255];
const f=T.boundaryIndex(frame(20,12,(x,y)=>y>=4&&y<8?gray:x<8?red:blue));
const near=(x,y,k=1,r=3,prev=null,free=false)=>T.nearest(f,{x,y},k,r,prev,free);
assert.equal(near(6.6,2).x,8);                     // projected onto the edge, not its nearby pixel
assert.equal(near(7.7,6,1,1).id,null);             // hidden red-blue boundary under opaque band
assert.equal(near(6.6,2,3,3).id,null);             // 1.4 document pixels = 4.2 CSS px
assert.equal(near(6.6,2,1,3,null,true).x,6.6);     // explicit override
assert.equal(T.nearest(f,{x:8.7,y:2},1,1,null,false,[8.5,0,20,12]).id,null); // edge panned offscreen
assert.throws(()=>T.boundaryIndex(frame(1,1,()=>[255,0,0,0])),/Composite/);
const tie=T.boundaryIndex(frame(7,4,x=>x===3?red:blue));
const l=T.nearest(tie,{x:3.5,y:1.6},1,2);
const r=T.nearest(tie,{x:3.9,y:1.6},1,2);
assert.equal(l.x,3);assert.equal(r.x,4);
assert.equal(T.nearest(tie,{x:3.49,y:1.6},1,2,r.id).x,4);
assert.equal(T.nearest(tie,{x:2.99,y:1.6},1,.2,r.id).x,3);
const v={k:2.5,x:-71,y:33},cursor={x:121,y:93},p=T.world(cursor,v);
assert.deepEqual(T.screen(p,v),cursor);assert.deepEqual(T.world(cursor,T.zoomAt(v,cursor,5)),p);
const events=[{x:1,y:1,width:1},{x:7,y:2,width:8},{x:17,y:2,width:3}];
let cost=null;
for(const snap of [false,true])for(const variable of [false,true]){
  const pts=T.trace(f,events,{snap,variable,width:4}), shapes=T.primitives(pts,[1,2,3]);
  cost??=shapes.length;assert.equal(shapes.length,cost);
  assert.equal(new Set(pts.map(p=>p.width)).size,variable?3:1);
  assert.ok(shapes.every(s=>[2,8].includes(s.type)&&s.color[3]===255));
  if(variable) assert.ok(new Set(shapes.filter(s=>s.type===2).map(s=>s.data[3])).size>2);
}
assert.throws(()=>T.payload(10,10,Array(3001)),/3000/);

async function controller(){
  const html=fs.readFileSync(path.join(__dirname,"tracer.html"),"utf8");
  const transforms=[],frames=[],downloads=[],boxes=new Map();
  const rect={left:17,top:21,width:640,height:360};
  function canvas(){
    const target={width:640,height:360,getBoundingClientRect:()=>rect,focus(){},setPointerCapture(){},addEventListener(){}};
    const fake={getImageData:(x,y,w,h)=>frame(w,h,(x)=>x<160?red:blue),
      setTransform:(...args)=>transforms.push(args)};
    target.getContext=()=>new Proxy(fake,{get:(o,k)=>o[k]??(()=>{})});
    return target;
  }
  for(const [,id] of html.matchAll(/\bid="([^"]+)"/g))boxes.set(id,id==="canvas"?canvas():{});
  const el=id=>boxes.get(id);
  Object.assign(el("width"),{value:"4"});el("ink").value="#ff0000";el("tol").value="7";
  for(const id of ["source","marks","snap","pressure"])el(id).checked=true;
  el("tool").value="nodes";
  let blob=null;
  const document={getElementById:el,querySelectorAll:()=>[],
    createElement:t=>t==="canvas"?canvas():{click(){downloads.push(blob);}}};
  const runtime={TraceCore:T,document,window:{devicePixelRatio:2},Blob,
    URL:{createObjectURL:b=>{blob=b;return "blob:test";}},setTimeout(){},
    ResizeObserver:class{observe(){}},requestAnimationFrame:f=>{frames.push(f);return 1;}};
  vm.runInNewContext(fs.readFileSync(path.join(__dirname,"trace-ui.js"),"utf8"),runtime);
  const redraw=()=>{while(frames.length)frames.shift()();};
  redraw();assert.deepEqual(transforms.at(-1),[2,0,0,2,0,0]);
  const c=el("canvas"),k=.92,ox=(640-640*k)/2,oy=(360-360*k)/2;
  const event=(x,y,extra={})=>({clientX:rect.left+ox+k*x,clientY:rect.top+oy+k*y,
    pointerId:1,pointerType:"mouse",pressure:.5,button:0,preventDefault(){},...extra});
  const click=(x,y,extra)=>{const e=event(x,y,extra);c.onpointerdown(e);c.onpointerup(e);};
  click(157,50);assert.match(el("message").textContent,/Boundary/);
  el("width").value="8";click(157,80,{altKey:true});assert.match(el("message").textContent,/Alt/);
  c.onpointerdown(event(157,80));c.onpointermove(event(154,84,{altKey:true}));c.onpointerup(event(154,84));
  c.onkeydown({key:"Enter"});redraw();el("session").onclick();el("export").onclick();
  const session=JSON.parse(await downloads[0].text()),geo=JSON.parse(await downloads[1].text());
  const s=session.strokes[0];assert.equal(s.points[0].x,160);assert.ok(Math.abs(s.points[1].x-154)<1e-8);
  assert.deepEqual(s.points.map(p=>p.width),[4,8]);
  assert.deepEqual(geo,T.payload(640,360,T.primitives(s.points,s.colour)));
  el("undo").onclick();redraw();assert.ok(el("export").disabled);
  el("redo").onclick();redraw();assert.ok(!el("export").disabled);
  c.onwheel(event(160,50,{deltaY:-300}));assert.match(el("message").textContent,/Boundary/);
  el("tool").value="pan";c.onpointerdown(event(160,50));c.onpointermove(event(178,50));c.onpointerup(event(178,50));
  c.onpointermove(event(178,50));assert.match(el("message").textContent,/Boundary/);
  el("tool").value="pen";c.onpointerdown(event(180,30));c.onpointercancel();redraw();
  el("session").onclick();assert.equal(JSON.parse(await downloads.at(-1).text()).strokes.length,1);
  console.log("Projection, occlusion, tolerance, tie/hysteresis, Alt, taper, budget, DPR, pan/zoom, placement, undo/redo, cancel and real UI export handlers passed.");
}
controller().catch(e=>{console.error(e);process.exitCode=1;});
