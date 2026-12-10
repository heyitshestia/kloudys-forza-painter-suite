"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {createRequire}=require("node:module"),{pathToFileURL}=require("node:url");
const core=require("./trace-core.js");
const [shell,pkg,dest]=process.argv.slice(2);
if(!/^chrome-headless-shell(?:\.exe)?$/i.test(path.basename(shell)))throw Error("Headless shell only; no system browser fallback");
const {chromium}=createRequire(path.resolve(pkg))("playwright"), out=path.resolve(dest);
if(!path.relative(path.resolve(__dirname,"../.."),out).startsWith(".."))throw Error("Fresh external output required");
fs.mkdirSync(out);
async function main(){
  const browser=await chromium.launch({executablePath:path.resolve(shell),headless:true,chromiumSandbox:true,
    args:["--disable-background-networking","--disable-component-update","--disable-sync","--disable-breakpad"]});
  const evidence=[];
  try{
    for(const [name,width,height,dpr] of [["desktop",1280,800,1],["mobile",390,844,2]]){
      const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:dpr,offline:true,
        serviceWorkers:"block",acceptDownloads:true});
      const page=await context.newPage(),errors=[];
      page.setDefaultTimeout(5000);
      page.on("pageerror",e=>errors.push(String(e)));
      const external=[];
      await context.route(/^https?:/,route=>{external.push(route.request().url());return route.abort();});
      await page.goto(pathToFileURL(path.join(__dirname,"tracer.html")).href);
      const png=await page.evaluate(()=>{
        const c=document.createElement("canvas");c.width=120;c.height=96;
        const p=c.getContext("2d");p.fillStyle="#dd3844";p.fillRect(0,0,60,96);
        p.fillStyle="#3378c8";p.fillRect(60,0,60,96);p.fillStyle="#445454";p.fillRect(0,42,120,12);
        return c.toDataURL("image/png").split(",")[1];
      });
      await page.locator("#file").setInputFiles({name:"occlusion.png",mimeType:"image/png",buffer:Buffer.from(png,"base64")});
      await page.waitForFunction(()=>document.querySelector("#message").textContent==="occlusion.png");
      const canvas=page.locator("#canvas"),box=await canvas.boundingBox();
      const k=.92*Math.min(box.width/120,box.height/96);
      const at=(x,y)=>[box.x+(box.width-k*120)/2+k*x,box.y+(box.height-k*96)/2+k*y];
      const status=async re=>assert.match(await page.locator("#message").textContent(),re);
      const move=async(x,y)=>page.mouse.move(...at(x,y));
      const backing=await canvas.evaluate(c=>[c.width,c.height]);
      assert.deepEqual(backing,[Math.round(box.width*dpr),Math.round(box.height*dpr)]);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await move(60-4/k,48);await status(/Free placement/);
      await move(60-4/k,18);await status(/Boundary/);
      await page.locator("#tol").fill("2");await move(60-4/k,19);await status(/Free placement/);
      await page.locator("#tol").fill("7");await page.locator("#tool").selectOption("nodes");
      await page.mouse.click(...at(60-4/k,18));await status(/Boundary/);
      await page.locator("#width").fill("8");await page.keyboard.down("Alt");
      await page.mouse.click(...at(60-4/k,33));await status(/Alt/);await page.keyboard.up("Alt");
      await page.keyboard.press("Enter");
      async function download(id,file){
        const d=page.waitForEvent("download");
        await page.locator(id).click();await (await d).saveAs(path.join(out,name+"-"+file));
        return JSON.parse(fs.readFileSync(path.join(out,name+"-"+file)));
      }
      const first=await download("#session","first.json"),[firstPoint,override]=first.strokes[0].points;
      assert.equal(firstPoint.x,60);assert.ok(override.free&&override.x<60&&override.width===8);
      await page.locator("#undo").click();await page.waitForFunction(()=>document.querySelector("#export").disabled);
      await page.locator("#redo").click();await page.waitForFunction(()=>!document.querySelector("#export").disabled);
      await page.locator("#marks").uncheck();await page.locator("#source").uncheck();await move(60,18);
      await status(/Free placement/);await page.locator("#source").check();
      const stat=await page.locator("#stats").textContent();
      await move(60,18);await page.mouse.wheel(0,-210);
      await page.waitForFunction(s=>document.querySelector("#stats").textContent!==s,stat);
      await status(/Boundary/);
      const [x,y]=at(60,18);await page.mouse.down({button:"middle"});await page.mouse.move(x+18,y+13);
      await page.mouse.up({button:"middle"});await page.mouse.move(x+18.2,y+13);await status(/Boundary/);
      await page.locator("#fit").click();await page.locator("#marks").check();
      await page.locator("#tool").selectOption("pen");await page.locator("#snap").uncheck();
      const cdp=await context.newCDPSession(page);
      for(const [type,wx,wy,force] of [["mousePressed",25,66,.2],["mouseMoved",40,70,.7],
          ["mouseMoved",58,72,1],["mouseReleased",58,72,0]]){
        const [px,py]=at(wx,wy);
        await cdp.send("Input.dispatchMouseEvent",{type,x:px,y:py,pointerType:"pen",button:"left",
          buttons:type==="mouseReleased"?0:1,force});
      }
      const session=await download("#session","centrelines.json"),geom=await download("#export","native.json");
      assert.equal(session.strokes.length,2);
      assert.ok(new Set(session.strokes[1].points.map(p=>p.width)).size>1);
      assert.deepEqual(geom,core.payload(120,96,session.strokes.flatMap(s=>core.primitives(s.points,s.colour))));
      await page.screenshot({path:path.join(out,name+".png")});
      await cdp.send("Performance.enable");
      const perf=await cdp.send("Performance.getMetrics");
      assert.deepEqual(errors,[]);assert.deepEqual(external,[]);
      evidence.push({name,viewport:[width,height],dpr,backing,layers:geom.shapes.length-1,
        heap_bytes:perf.metrics.find(m=>m.name==="JSHeapUsedSize").value,errors,external});
      await context.close();
    }
    fs.writeFileSync(path.join(out,"browser.json"),JSON.stringify({shell:browser.version(),evidence}));
    console.log("Headless shell: 2 viewport/DPR flows, pen pressure, local upload, occlusion, pan/zoom, undo/redo and downloaded geometry passed");
  }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
