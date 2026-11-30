import test from 'node:test';
import assert from 'node:assert/strict';
import {parseStarlinkStatus} from '../src/starlinkStatus.ts';
const base={enabled:true,state:'terminal-snapshot',readOnly:true,deviceSampleTimeKnown:false,ageSeconds:0,latencyMs:0,pingDropFraction:0,downloadBps:1000,uploadBps:null,obstructionFraction:null,currentlyObstructed:false,uptimeSeconds:0,hardwareVersion:'fixture',softwareVersion:null};
test('terminal parser preserves zero and unknown',()=>{const s=parseStarlinkStatus(base);assert.equal(s.latencyMs,0);assert.equal(s.uploadBps,null);});
test('invalid or inactive terminal readings refused',()=>{for(const value of [{...base,pingDropFraction:2},{...base,deviceSampleTimeKnown:true},{...base,latencyMs:true},{...base,state:'stale'},{...base,ageSeconds:null}])assert.throws(()=>parseStarlinkStatus(value));});
test('disabled terminal has no readings',()=>{const value={...base,enabled:false,state:'disabled',ageSeconds:null};for(const key of ['latencyMs','pingDropFraction','downloadBps','uploadBps','obstructionFraction','currentlyObstructed','uptimeSeconds','hardwareVersion','softwareVersion'])value[key]=null;assert.equal(parseStarlinkStatus(value).state,'disabled');});
