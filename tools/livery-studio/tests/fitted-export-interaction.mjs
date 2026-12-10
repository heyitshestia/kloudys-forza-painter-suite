import assert from 'node:assert/strict';

// Hold the real editor's fetch at the HTTP boundary; edit only through its controls.
export async function verifyArtworkExportInteraction(page,fixture) {
  const pattern=/\/api\/export-(package|experiment)$/,requests=[],downloads=[];
  let admit=null;
  const intercept=async route=>{
    const request=route.request(),next=admit;admit=null;
    requests.push({url:request.url(),body:request.postDataJSON(),headers:request.headers()});
    if(next)next(route);
    else await route.fulfill({status:429,json:{error:'Unexpected duplicate export'}});
  };
  const onDownload=file=>downloads.push(file.suggestedFilename());
  await page.route(pattern,intercept);page.on('download',onDownload);
  const state=()=>page.evaluate(()=>__tourIntegration.state());
  const notes=()=>page.locator('#notice').textContent();
  const readX=(s,id)=>s.project.placements.find(p=>p.id===id).x;
  const file=async project=>{
    await page.locator('#projectFile').setInputFiles({name:'Interaction.kfps-layout.json',
      mimeType:'application/json',buffer:Buffer.from(JSON.stringify(project))});
    await page.waitForFunction(name=>__liveryLab.getProject().vinyls[0]?.name===name,project.vinyls[0].name);
  };
  const select=async id=>{
    await page.click('#inspector-tab-placement');
    await page.locator('#placementList [data-placement='+id+']').click({modifiers:['Alt']});
    assert.deepEqual((await state()).selection,[id]);
  };
  const editX=async(id,value)=>{
    await select(id);await page.fill('#positionX',String(value));await page.click('#selectionName');
    const s=await state();assert.equal(readX(s,id),value);assert(s.undo);return s;
  };
  const begin=async asPackage=>{
    await page.click('#inspector-tab-project');
    const id=asPackage?'exportPackage':'exportExperiment',dialog=asPackage?'packageDialog':'confirmExperiment';
    await page.click('#'+id);assert(await page.locator('#'+dialog).isVisible());
    assert(await page.locator('#saveProject').isDisabled(),'Authoring unlocked during confirmation');
    const waiting=new Promise(resolve=>{admit=resolve;});
    await page.click('#'+dialog+' [value=export]');
    await page.waitForFunction(()=>!document.querySelector('#saveProject').disabled);
    const route=await waiting;
    for(const id of ['exportPackage','exportExperiment']){
      assert(await page.locator('#'+id).isDisabled());await page.locator('#'+id).dispatchEvent('click');
    }
    assert.equal(await page.locator('dialog[open]').count(),0);
    return route;
  };
  const unlocked=()=>page.waitForFunction(()=>!document.querySelector('#exportExperiment').disabled);
  await page.evaluate(()=>{
    const original=window.fetch;window.__exportSignals=[];
    window.fetch=(url,init)=>{
      if(/\/api\/export-(package|experiment)$/.test(String(url)))window.__exportSignals.push(init.signal);
      return original.call(window,url,init);
    };
  });
  try{
    await file(fixture);await page.click('#inspector-tab-project');
    await page.click('#chooseExportTemplate');await page.click('#bindTemplate');
    await page.waitForFunction(()=>__tourIntegration.template()?.length===128);
    const template=await page.evaluate(()=>__tourIntegration.template());
    await select('two');
    const initial=await state();
    for(const [draft,command] of [['175','exportPackage'],['','exportExperiment']]){
      await page.fill('#positionX',draft);
      const before=await state();
      await page.click('#inspector-tab-project');
      const admission=await page.evaluate(key=>window.kfpsWorkspaceCommands.execute(key,window.kfpsWorkspaceCommands.list().token),command);
      assert.deepEqual(admission,{ok:false,error:'Finish or cancel the numeric edit before exporting artwork.'});
      await page.locator('#'+command).dispatchEvent('click');
      assert.equal(await page.locator('#inspector-tab-placement').getAttribute('aria-selected'),'true');
      assert.equal(await page.locator('#positionX').inputValue(),draft);
      assert.equal(await page.evaluate(()=>document.activeElement.id),'positionX');
      assert.equal(await page.locator('dialog[open]').count(),0);assert.deepEqual(await state(),before);
      await page.keyboard.press('Escape');assert.deepEqual(await state(),initial);
    }
    await page.click('#inspector-tab-project');
    await page.click('#exportPackage');await page.click('#packageDialog [value=cancel]');
    await unlocked();assert.deepEqual(requests,[]);assert.deepEqual(await state(),initial);

    const rejected=await begin(true);
    assert.equal(readX(requests[0].body,'two'),100);
    assert.equal(requests[0].headers['x-kfps-library-template'],template);
    const edited=await editX('two',141);
    await page.fill('#positionX','149');const draftState=await state(),notice=await notes();
    await rejected.fulfill({status:422,json:{error:'Spoiler placement incompatible'}});
    await unlocked();
    assert.match(await page.locator('#experimentStatus').textContent(),/Spoiler placement incompatible/);
    assert.equal(await notes(),notice);assert.deepEqual(await state(),draftState);
    assert.equal(await page.locator('#positionX').inputValue(),'149');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'positionX');
    await page.keyboard.press('Escape');assert.deepEqual(await state(),edited);
    await page.click('#undo');assert.equal(readX(await state(),'two'),100);
    await page.click('#redo');assert.deepEqual(await state(),edited);
    assert.deepEqual(downloads,[]);

    const succeeded=await begin(false);
    assert.deepEqual(requests[1].body,edited.project);
    const nextEdit=await editX('one',73),nextNotice=await notes();
    const zip=Buffer.alloc(22);zip.writeUInt32LE(0x06054b50);
    const [download]=await Promise.all([page.waitForEvent('download'),succeeded.fulfill({contentType:'application/zip',body:zip})]);
    assert.equal(await download.failure(),null);await unlocked();
    assert.deepEqual(downloads,['SYNTHETIC_TOUR.livery-experiment.zip']);
    assert.deepEqual(await state(),nextEdit);assert.equal(await notes(),nextNotice);
    assert.equal(await page.locator('#inspector-tab-placement').getAttribute('aria-selected'),'true');
    await page.click('#undo');assert.equal(readX(await state(),'one'),0);
    await page.click('#redo');assert.deepEqual(await state(),nextEdit);

    const stale=await begin(true),replacement=structuredClone(fixture);
    replacement.vinyls[0].name='Replacement source';await file(replacement);
    await unlocked();assert(await page.evaluate(()=>__exportSignals.at(-1).aborted));
    const replaced=await state(),newNotice=await notes(),newStatus=await page.locator('#experimentStatus').textContent();
    assert(!replaced.undo&&!replaced.dirty);assert.equal(readX(replaced,'two'),100);
    await stale.fulfill({status:409,json:{code:'template-invalid',error:'Obsolete request'}});
    assert.deepEqual(await state(),replaced);assert.equal(await notes(),newNotice);
    assert.equal(await page.locator('#experimentStatus').textContent(),newStatus);
    assert.equal(await page.evaluate(()=>__tourIntegration.template()),template);

    const closing=await begin(false);
    await page.evaluate(()=>window.dispatchEvent(new PageTransitionEvent('pagehide')));
    assert(await page.evaluate(()=>__exportSignals.at(-1).aborted));
    await closing.fulfill({contentType:'application/zip',body:zip});
    assert.equal(downloads.length,1);assert.equal(requests.length,4);
    return {validAndInvalidDraftsPreserved:true,modalCancelNoRequest:true,rejectedPackageEditX:141,
      completedZipEditX:73,undoRedoVerified:true,replacementAborted:true,disposalAborted:true,requests:requests.length,downloads};
  }finally{page.off('download',onDownload);await page.unroute(pattern,intercept);}
}
