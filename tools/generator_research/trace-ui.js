(() => {
  "use strict";
  const T=TraceCore, el=id=>document.getElementById(id);
  for (const b of document.querySelectorAll("[data-icon]")) {
    const nodes=window.KfpsIconNodes?.[b.dataset.icon];
    if (!nodes) continue;
    const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
    for (const [k,v] of Object.entries({viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":2,"aria-hidden":true})) svg.setAttribute(k,v);
    for (const [name,attrs] of nodes) {
      const child=document.createElementNS(svg.namespaceURI,name);
      for (const [k,v] of Object.entries(attrs)) child.setAttribute(k,v);
      svg.appendChild(child);
    }
    b.replaceChildren(svg);
  }
  const display=el("canvas"), ctx=display.getContext("2d");
  const ref=document.createElement("canvas"), composite=document.createElement("canvas");
  const paint=composite.getContext("2d",{willReadFrequently:true});
  let view={k:1,x:0,y:0}, strokes=[], redo=[], draft=[], colour=null, field, hover=null;
  let drag=null, anchor=null, last=null, previous=null, frame=0, loading=0, draftCost=0;
  const rgb=()=>[1,3,5].map(i=>parseInt(el("ink").value.substr(i,2),16));
  const val=(id,min,max)=>T.clamp(Number(el(id).value)||min,min,max);
  function compose() {
    composite.width=ref.width;composite.height=ref.height;
    paint.fillStyle="#202020";paint.fillRect(0,0,ref.width,ref.height);
    if (el("source").checked) paint.drawImage(ref,0,0);
    if (el("marks").checked) for (const s of strokes) T.draw(paint,s.shapes);
    field=T.boundaryIndex(paint.getImageData(0,0,ref.width,ref.height));
    previous=null;hover=null;invalidate();
  }
  function fit() {
    const r=display.getBoundingClientRect();
    const k=T.clamp(.92*Math.min(r.width/ref.width,r.height/ref.height),.125,32);
    view={k,x:(r.width-k*ref.width)/2,y:(r.height-k*ref.height)/2};hover=null;invalidate();
  }
  const layerCount=()=>strokes.reduce((n,s)=>n+s.shapes.length,0);
  function invalidate(){if(!frame) frame=requestAnimationFrame(render);}
  function render() {
    frame=0;
    const r=display.getBoundingClientRect(), dpr=window.devicePixelRatio||1;
    const w=Math.max(1,Math.round(r.width*dpr)), h=Math.max(1,Math.round(r.height*dpr));
    if(display.width!==w||display.height!==h){display.width=w;display.height=h;}
    ctx.setTransform(w/Math.max(1,r.width),0,0,h/Math.max(1,r.height),0,0);
    ctx.fillStyle="#16191a";ctx.fillRect(0,0,r.width,r.height);
    ctx.save();ctx.translate(view.x,view.y);ctx.scale(view.k,view.k);
    ctx.imageSmoothingEnabled=false;ctx.drawImage(composite,0,0);
    if (draft.length) T.draw(ctx,T.primitives(draft,colour));
    ctx.restore();
    if(el("tool").value==="nodes") for(const point of draft){
      const p=T.screen(point,view);ctx.fillStyle="#192423";ctx.strokeStyle="#8ce5bb";
      ctx.fillRect(p.x-3,p.y-3,6,6);ctx.strokeRect(p.x-3,p.y-3,6,6);
    }
    if (hover) {
      const a=T.screen(hover.raw,view), b=T.screen(hover.hit,view);
      ctx.lineWidth=1.5;ctx.strokeStyle="#ffe080";ctx.beginPath();
      ctx.moveTo(a.x-4,a.y);ctx.lineTo(a.x+4,a.y);ctx.moveTo(a.x,a.y-4);ctx.lineTo(a.x,a.y+4);
      ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();ctx.beginPath();
      ctx.strokeStyle=hover.hit.id===null?"#f6eee0":"#51f2bb";ctx.arc(b.x,b.y,5,0,Math.PI*2);ctx.stroke();
    }
    el("stats").textContent=ref.width+" x "+ref.height+" | "+Math.round(view.k*100)+"% | "+layerCount()+" layers";
    el("finish").disabled=!draft.length;el("undo").disabled=!strokes.length&&!draft.length;
    el("redo").disabled=!redo.length;el("export").disabled=!strokes.length||!!draft.length;
    el("session").disabled=el("export").disabled;
  }
  function position(e){const r=display.getBoundingClientRect();return {x:e.clientX-r.left,y:e.clientY-r.top};}
  function sample(e,append) {
    const css=position(e),raw=T.world(css,view);
    if(raw.x<0||raw.y<0||raw.x>=field.w||raw.y>=field.h){hover=null;previous=null;invalidate();return;}
    const rect=display.getBoundingClientRect();
    const clip=[-view.x/view.k,-view.y/view.k,(rect.width-view.x)/view.k,(rect.height-view.y)/view.k];
    const hit=T.nearest(field,raw,view.k,val("tol",0,24),previous,!el("snap").checked||e.altKey,clip);
    hover={raw,hit};previous=hit.id;
    el("message").textContent=e.altKey?"Free placement (Alt)":hit.id===null?"Free placement":
      "Boundary "+hit.id+" | "+hit.cssDistance.toFixed(1)+" CSS px";
    const pen=e.pointerType==="pen"&&el("pressure").checked;
    if(drag?.edit!==undefined && append){
      const updated=draft.slice();
      updated[drag.edit]={...updated[drag.edit],...hit,raw:{...raw},zoom:view.k,tolerance:val("tol",0,24),free:e.altKey||!el("snap").checked};
      const events=updated.map(p=>({...p.raw,width:p.width}));
      const next=updated.map((p,i)=>({...p,steps:T.steps(events[i-1],events[i])}));
      const cost=next.reduce((n,p)=>n+1+p.steps,0);
      if(layerCount()+cost<=3000){draft=next;draftCost=cost;last=events.at(-1);}
    }else if(append && (!last||Math.hypot(last.x-raw.x,last.y-raw.y)>=Math.max(.5,2/view.k))) {
      const width=e.type==="pointerup"&&last ? last.width : val("width",.5,64)*(pen?Math.max(.08,e.pressure):1);
      const point={...raw,width},steps=T.steps(last,point);
      if(layerCount()+draftCost+steps+1>3000){el("message").textContent="3000 layer limit";return;}
      if(!draft.length) colour=rgb();
      draft.push({...hit,width,steps,raw:{...raw},zoom:view.k,tolerance:val("tol",0,24),free:e.altKey||!el("snap").checked});
      draftCost+=steps+1;last=point;
    }
    invalidate();
  }
  function finish() {
    if(draft.length){strokes.push({points:draft,colour,shapes:T.primitives(draft,colour)});redo=[];}
    draft=[];draftCost=0;last=null;compose();
  }
  function cancel(){draft=[];draftCost=0;last=null;hover=null;previous=null;invalidate();}
  function undo(){if(draft.length)cancel();else if(strokes.length){redo.push(strokes.pop());compose();}}
  display.onpointerdown=e=>{
    if(drag||e.button>1)return;
    display.focus();display.setPointerCapture(e.pointerId);
    if(e.button===1||el("tool").value==="pan"){drag={id:e.pointerId,pan:true};anchor={...position(e),view};}
    else {
      drag={id:e.pointerId,pan:false};
      if(el("tool").value==="nodes"){
        const p=position(e);
        const edit=draft.findLastIndex(q=>{const a=T.screen(q,view);return Math.hypot(p.x-a.x,p.y-a.y)<=6;});
        if(edit>=0)drag.edit=edit;
      }
      sample(e,drag.edit===undefined);
    }
  };
  display.onpointermove=e=>{
    if(drag&&drag.id!==e.pointerId)return;
    if(drag?.pan){const p=position(e);view={...view,x:anchor.view.x+p.x-anchor.x,y:anchor.view.y+p.y-anchor.y};hover=null;invalidate();}
    else sample(e,!!drag&&(el("tool").value==="pen"||drag.edit!==undefined));
  };
  display.onpointerup=e=>{
    if(drag?.id!==e.pointerId)return;
    if(!drag.pan&&el("tool").value==="pen"){sample(e,true);finish();}
    drag=null;
  };
  display.onpointercancel=()=>{drag=null;cancel();};
  display.onlostpointercapture=()=>{if(drag){drag=null;cancel();}};
  display.onpointerleave=()=>{if(!drag){hover=null;previous=null;invalidate();}};
  display.onwheel=e=>{
    e.preventDefault();view=T.zoomAt(view,position(e),T.clamp(view.k*Math.exp(-.0015*e.deltaY),.125,32));
    previous=null;sample(e,false);
  };
  el("open").onclick=()=>el("file").click();
  el("file").onchange=async e=>{
    const f=e.target.files[0],ticket=++loading;if(!f)return;
    let bitmap;
    try {
      if(f.size>32*1024*1024||!["image/png","image/jpeg","image/webp"].includes(f.type))throw Error("Unsupported or oversized raster");
      bitmap=await createImageBitmap(f);
      if(ticket!==loading)return;
      const factor=Math.min(1,2048/Math.max(bitmap.width,bitmap.height));
      ref.width=Math.max(1,Math.round(factor*bitmap.width));ref.height=Math.max(1,Math.round(factor*bitmap.height));
      ref.getContext("2d").drawImage(bitmap,0,0,ref.width,ref.height);
      strokes=[];redo=[];cancel();compose();fit();el("message").textContent=f.name;
    } catch(err){el("message").textContent=String(err.message);}
    finally{bitmap?.close();e.target.value="";}
  };
  el("undo").onclick=undo;el("redo").onclick=()=>{if(redo.length){strokes.push(redo.pop());compose();}};
  el("finish").onclick=finish;el("fit").onclick=fit;el("tool").onchange=finish;
  for (const id of ["marks","source"]) el(id).onchange=()=>{cancel();compose();};
  function download(name,data){
    const blob=new Blob([JSON.stringify(data)],{type:"application/json"});
    const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  }
  el("export").onclick=()=>download("boundary-trace.json",T.payload(ref.width,ref.height,strokes.flatMap(s=>s.shapes)));
  el("session").onclick=()=>download("centrelines.json",{schema:"kfps-centreline/1",size:[ref.width,ref.height],
    strokes:strokes.map(({points,colour})=>({points,colour}))});
  display.onkeydown=e=>{
    if(e.key==="Escape")cancel();if(e.key==="Enter")finish();
    if(e.ctrlKey&&e.key==="z"){e.preventDefault();undo();}
  };
  const altFeedback=e=>{
    if(e.key!=="Alt"||!hover)return;
    const p=T.screen(hover.raw,view),r=display.getBoundingClientRect();
    sample({clientX:r.left+p.x,clientY:r.top+p.y,altKey:e.type!=="keyup"},false);
  };
  display.addEventListener("keydown",altFeedback);display.addEventListener("keyup",altFeedback);
  ref.width=640;ref.height=360;
  const c=ref.getContext("2d");
  c.fillStyle="#283638";c.fillRect(0,0,640,360);
  c.strokeStyle="#e9b955";c.lineWidth=18;c.lineCap="round";
  c.beginPath();c.moveTo(58,245);c.lineTo(120,98);c.lineTo(188,216);c.moveTo(84,181);c.lineTo(160,168);
  c.moveTo(246,199);c.lineTo(247,75);c.bezierCurveTo(366,43,376,160,249,143);c.lineTo(344,202);
  c.moveTo(550,122);c.bezierCurveTo(409,12,357,254,542,221);c.stroke();
  c.fillStyle="#ac536c";c.fillRect(460,160,99,19);
  compose();fit();new ResizeObserver(invalidate).observe(display);
})();
