import test from 'node:test';
import assert from 'node:assert/strict';
import {parseEcoflowStatus} from '../src/ecoflowStatus.ts';
const base={enabled:true,state:'cloud-snapshot',readOnly:true,deviceSampleTimeKnown:false,ageSeconds:0,batteryPercent:0,inputWatts:0,outputWatts:12};
test('EcoFlow preserves zero and unknown metrics',()=>{assert.equal(parseEcoflowStatus(base).batteryPercent,0);assert.equal(parseEcoflowStatus({...base,inputWatts:null}).inputWatts,null);});
test('EcoFlow rejects misleading freshness and invalid values',()=>{for(const value of [{...base,deviceSampleTimeKnown:true},{...base,batteryPercent:101},{...base,inputWatts:true},{...base,ageSeconds:-1},{...base,state:'online'},{...base,state:'stale'}])assert.throws(()=>parseEcoflowStatus(value));});
test('EcoFlow unavailable states have no metrics',()=>{for(const state of ['pending','stale','unavailable','cloud-reports-offline','disabled'])assert.equal(parseEcoflowStatus({...base,enabled:state!=='disabled',state,ageSeconds:null,batteryPercent:null,inputWatts:null,outputWatts:null}).state,state);});
test('EcoFlow optional bank fields preserve off/zero and reject invalid flags',()=>{
 const r=parseEcoflowStatus({...base,acOutputWatts:0,dc12vOutputWatts:12,remainingMinutes:90,acOutputEnabled:false,dc12vOutputEnabled:true});
 assert.equal(r.acOutputEnabled,false);assert.equal(r.acOutputWatts,0);assert.equal(r.remainingMinutes,90);
 assert.equal(parseEcoflowStatus(base).acOutputEnabled,null);
 for(const v of [{...base,acOutputEnabled:1},{...base,remainingMinutes:65535},{...base,state:'disabled',enabled:false,batteryPercent:null,inputWatts:null,outputWatts:null,acOutputEnabled:true}])assert.throws(()=>parseEcoflowStatus(v));
});
