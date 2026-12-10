import assert from 'node:assert/strict';
import test from 'node:test';
import {artworkExportSnapshot} from '../src/web/layout-model.mjs';
const vehicle={car_id:344,model_code:'NIS_FairladyZ_03'},sections=['Left','Spoiler'];
const fixture=()=>({format:'kfps-livery-layout-v1',vehicle:{...vehicle},vehicle_parts:{RearWing:344006},
  vinyls:[{id:'v',name:'Shape',shapes:[{type:1048677,data:[0,0,1,1,0,0,0],color:[20,40,60,255]}]}],
  placements:[{id:'p',vinylId:'v',section:'Left',x:10,y:0,scaleX:1,scaleY:1,rotation:0,opacity:1,visible:true}]});

for(const length of [32,128]){
  test(`export snapshot detaches artwork, fit and ${length}-character template binding`,()=>{
    const project=fixture(),template='a'.repeat(length),selection={CarBody:344000,...project.vehicle_parts};
    const {value,headers}=artworkExportSnapshot(project,vehicle,sections,project.vehicle_parts,selection,template);
    selection.RearWing=344000;
    project.vehicle_parts.RearWing=344000;project.placements[0].x=83;project.vinyls[0].shapes[0].color[0]=255;
    assert.deepEqual({...headers},{'Content-Type':'application/json',[length===32?'X-KFPS-Package-Handoff':'X-KFPS-Library-Template']:template});
    assert.deepEqual(value.vehicle_parts,{CarBody:344000,RearWing:344006});assert.equal(value.placements[0].x,10);
    assert.equal(value.vinyls[0].shapes[0].color[0],20);
  });
}
test('a stale preview cannot substitute its parts; stock export needs no component evidence',()=>{
  const project=fixture();
  project.placements[0].mesh_anchor='wing_e';
  assert.throws(()=>artworkExportSnapshot(project,vehicle,sections,{},{},null),/p on Left.*mesh_anchor/);
  delete project.placements[0].mesh_anchor;
  assert.throws(()=>artworkExportSnapshot(project,vehicle,sections,{},{},null),/does not match/);
  delete project.vehicle_parts;
  assert(!('vehicle_parts' in artworkExportSnapshot(project,vehicle,sections,{},{},null).value));
  assert.deepEqual(artworkExportSnapshot(project,vehicle,sections,{},{RearWing:344006},null).value.vehicle_parts,{RearWing:344006});
});
