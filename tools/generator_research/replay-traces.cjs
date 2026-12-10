"use strict";
const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
const T=require("./trace-core.js");
const [dataset,output]=process.argv.slice(2).map(p=>path.resolve(p));
if (!dataset||!output||!path.relative(path.resolve(__dirname,"../.."),output).startsWith("..")) throw Error("Fresh output outside checkout required");
fs.mkdirSync(output);
const doc=JSON.parse(fs.readFileSync(path.join(dataset,"dataset.json")));
for (const c of doc.cases) {
  const dir=path.join(dataset,c.name);
  const checked=name=>{
    const bytes=fs.readFileSync(path.join(dir,name));
    if(crypto.createHash("sha256").update(bytes).digest("hex")!==c.hashes[name]) throw Error("Dataset drift: "+name);
    return bytes;
  };
  const field=T.boundaryIndex({width:c.size[0],height:c.size[1],data:checked("visible.rgba")});
  const traces=JSON.parse(checked("gestures.json"));
  const variants=[];
  // Independent reference-only gestures; committed ink is hidden between trials.
  for(const snap of [false,true]) for(const variable of [false,true]) {
    const paths=traces.map(g=>T.trace(field,g.events,{snap,variable,width:g.width,zoom:1,tolerance:6}));
    variants.push({snap,variable,paths,shapes:paths.flatMap((p,i)=>T.primitives(p,traces[i].colour))});
  }
  fs.writeFileSync(path.join(output,c.name+".json"),JSON.stringify(variants));
}
fs.writeFileSync(path.join(output,"memory.json"),JSON.stringify({peak_rss_KiB:process.resourceUsage().maxRSS}));
