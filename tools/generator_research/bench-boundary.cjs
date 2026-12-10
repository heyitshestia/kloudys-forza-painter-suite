"use strict";
const {performance}=require("node:perf_hooks");
const {boundaryIndex,nearest}=require("./trace-core.js");
// Repeatable dense crossing-band workload; excludes browser/image decode/GPU memory.
for (const n of [384,2048]) {
  const data=new Uint8ClampedArray(n*n*4);
  for(let i=0;i<n*n;i++){
    const x=i%n, y=Math.floor(i/n);
    data[i*4]=(x+2*y)%19<4?232:32;
    data[i*4+1]=(2*x+y)%29<6?212:18;
    data[i*4+3]=255;
  }
  const start=performance.now(),index=boundaryIndex({width:n,height:n,data}), build_ms=performance.now()-start;
  for(const [zoom,tolerance] of [[1,7],[.125,24]]) {
    let previous=null;
    const times=[];
    for(let i=0;i<200;i++){
      const t=performance.now();
      previous=nearest(index,{x:(i*91.25)%n,y:(i*43.6)%n},zoom,tolerance,previous).id;
      times.push(performance.now()-t);
    }
    times.sort((a,b)=>a-b);
    console.log(JSON.stringify({n,zoom,tolerance,build_ms,frame_bytes:data.byteLength,index_bytes:index.edges.byteLength,
      query_p50_ms:times[100],query_p95_ms:times[190],process_peak_rss_KiB:process.resourceUsage().maxRSS}));
  }
}
