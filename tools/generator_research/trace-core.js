// Classic script as well as CommonJS: file:// needs no server, modules or network.
(() => {
  "use strict";
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const world = (p, view) => ({x: (p.x-view.x)/view.k, y: (p.y-view.y)/view.k});
  const screen = (p, view) => ({x: p.x*view.k+view.x, y: p.y*view.k+view.y});
  function zoomAt(view, mouse, k) {
    const p = world(mouse, view);
    return {k, x: mouse.x-p.x*k, y: mouse.y-p.y*k};
  }
  function boundaryIndex({width:w, height:h, data}, threshold=24) {
    if (!w || !h || data.length !== 4*w*h) throw Error("Invalid composited frame");
    const edges = new Uint8Array(w*h);
    const differs = (a,b) => Math.max(Math.abs(data[a]-data[b]),
      Math.abs(data[a+1]-data[b+1]),Math.abs(data[a+2]-data[b+2])) >= threshold;
    for (let i=0; i<edges.length; ++i) {
      if (data[i*4+3] !== 255) throw Error("Composite against the visible matte first");
      if (i%w !== w-1 && differs(i*4,i*4+4)) edges[i] |= 1;
      if (i+w < edges.length && differs(i*4,(i+w)*4)) edges[i] |= 2;
    }
    return {w,h,edges};
  }
  function nearest(index, raw, zoom, tolerance, previous=null, override=false, clip=null) {
    const free = {...raw,id:null,cssDistance:0};
    if (override || tolerance <= 0) return free;
    const {w,h,edges} = index, radius = tolerance/zoom;
    const [left,top,right,bottom]=clip??[0,0,w,h];
    let best=null, prior=null;
    function consider(x,y,id) {
      const d = Math.hypot(raw.x-x,raw.y-y)*zoom;
      if (d>tolerance) return;
      if (!best || d<best.cssDistance || (d===best.cssDistance && id<best.id)) {
        best={x,y,id,cssDistance:d};
      }
      if (id===previous) prior={x,y,id,cssDistance:d};
    }
    for (let y=Math.max(0,Math.floor(raw.y-radius)-1); y<=Math.min(h-1,raw.y+radius); ++y) {
      for (let x=Math.max(0,Math.floor(raw.x-radius)-1); x<=Math.min(w-1,raw.x+radius); ++x) {
        const i=y*w+x, bits=edges[i];
        if ((bits&1) && x+1>left && x+1<right && y+1>top && y<bottom)
          consider(x+1,clamp(raw.y,Math.max(y,top),Math.min(y+1,bottom)),2*i);
        if ((bits&2) && y+1>top && y+1<bottom && x+1>left && x<right)
          consider(clamp(raw.x,Math.max(x,left),Math.min(x+1,right)),y+1,2*i+1);
      }
    }
    // At near-ties keep the previous segment, but never outside screen tolerance.
    return prior && prior.cssDistance <= best.cssDistance+.4 ? prior : best || free;
  }
  const steps=(a,b)=>a ? clamp(Math.ceil(Math.min(Math.abs(a.width-b.width)/1.5,
    Math.hypot(a.x-b.x,a.y-b.y)/2)),1,8) : 0;
  function trace(index, events, {snap,variable,zoom=1,tolerance=6,width=4}) {
    let previous=null;
    return events.map((e,i) => {
      const hit=nearest(index,e,zoom,tolerance,previous,!snap || e.free);
      previous=hit.id;
      return {...hit, width:variable ? e.width : width, steps:steps(events[i-1],e)};
    });
  }
  function primitives(points, colour) {
    const shapes=[], scale=4;
    const emit=(type,x,y,a,b,angle=0) => shapes.push({type,
      data:[Math.round(x*scale),Math.round(y*scale),Math.max(1,Math.round(a*scale)),
        Math.max(1,Math.round(b*scale)),(Math.round(angle)+360)%360],color:[...colour,255],score:0});
    for (let i=0;i<points.length;i++) {
      const p=points[i], q=points[i-1];
      if (!Number.isFinite(p.x+p.y+p.width) || p.width<=0) throw Error("Invalid pen point");
      if (q) {
        const dx=p.x-q.x,dy=p.y-q.y;
        // A stepped taper along the centreline. Use the raw gesture's subdivision
        // count even when snap/pressure is disabled, so comparisons have equal cost.
        const n=p.steps??steps(q,p);
        for(let j=0;j<n;j++){
          const t=(j+.5)/n;
          emit(2,q.x+t*dx,q.y+t*dy,Math.hypot(dx,dy)/n,q.width+t*(p.width-q.width),
            Math.atan2(dy,dx)*180/Math.PI);
        }
      }
      emit(8,p.x,p.y,p.width/2,p.width/2);
    }
    return shapes;
  }
  function payload(w,h,shapes) {
    if (shapes.length>3000) throw Error("Native limit: 3000 drawable layers");
    return {shapes:[{type:1,data:[0,0,w*4,h*4],color:[0,0,0,0],score:0},...shapes]};
  }
  function draw(ctx, shapes) {
    for (const {type,data:[x,y,a,b,angle],color} of shapes) {
      ctx.save(); ctx.translate(x/4,y/4); ctx.rotate(angle*Math.PI/180);
      ctx.fillStyle="rgb("+color.slice(0,3).join(",")+")";
      if (type===2) ctx.fillRect(-a/8,-b/8,a/4,b/4);
      else {ctx.beginPath();ctx.ellipse(0,0,a/4,b/4,0,0,2*Math.PI);ctx.fill();}
      ctx.restore();
    }
  }
  const api={world,screen,zoomAt,boundaryIndex,nearest,trace,primitives,payload,draw,clamp,steps};
  if (typeof module!=="undefined") module.exports=api;
  else globalThis.TraceCore=api;
})();
