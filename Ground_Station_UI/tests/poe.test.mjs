import test from 'node:test';import assert from 'node:assert/strict';import {canControlPoe,parsePoePorts,parsePoeReply,parseRadio} from '../src/poe.ts';
const port={port:1,group:1,index:3,connectedDevice:'fillcam0',adminEnabled:true,detectionStatus:3,canSetPower:true,binding:'a'.repeat(64)};
const device={id:'fill-poe-1',kind:'omada-switch',address:'192.168.1.107',state:'available',stale:false,ports:[{port:1,connectedDevice:'fillcam0',poeCapable:true,connectivityCritical:false}],poePorts:[port]};
const snapshot={powerWritesConfigured:true,operatorAuthorizationRequired:true};const token='fixture-operator-token-at-least-24';
test('camera PoE requires fresh explicit mapping/token and excludes infrastructure',()=>{
 assert.equal(canControlPoe(snapshot,device,port,token,true,false),true);
 for(const [d,p,f,b] of [[device,port,false,false],[device,port,true,true],[{...device,id:'ground-poe'},port,true,false],[{...device,address:'192.168.1.108'},port,true,false],[device,{...port,port:4},true,false],[device,{...port,canSetPower:false},true,false],[device,{...port,connectedDevice:'bridge'},true,false]])assert.equal(canControlPoe(snapshot,d,p,token,f,b),false);
});
test('PoE parser rejects invalid bindings, duplicate ports and malformed readback',()=>{
 assert.equal(parsePoePorts([port])[0].index,3);
 for(const v of [[{...port,binding:'bad'}],[port,port],[{...port,adminEnabled:1}]])assert.throws(()=>parsePoePorts(v));
 assert.deepEqual(parsePoeReply({port:1,requestedOn:false,confirmed:true,adminEnabled:false,dispatched:true},false,1),{confirmed:true,output:false});
 assert.throws(()=>parsePoeReply({port:4,requestedOn:false,confirmed:true,adminEnabled:false,dispatched:true},false,1));
});
test('radio profiles keep signed RSSI and unknowns, not generic ping',()=>{const raw={rssiDbm:-55,snrDb:null,rxRateMbps:100,txRateMbps:null,associated:false};assert.equal(parseRadio(raw).rssiDbm,-55);assert.throws(()=>parseRadio({...raw,rssiDbm:5}));});

test('board splitter power remains available when board is off, never for bridges',()=>{
 const p={...port,connectedDevice:'fill-station',adminEnabled:false,detectionStatus:1};
 const wiring={port:1,connectedDevice:'fill-station',poeCapable:true,connectivityCritical:true,poeSplitterCompatible:true,powerCyclePlanned:true};
 const d={...device,id:'fill-poe-2',address:'192.168.1.108',ports:[wiring]};
 assert.equal(canControlPoe(snapshot,d,p,token,true,false),true);
 for(const field of ['poeSplitterCompatible','powerCyclePlanned'])assert.equal(canControlPoe(snapshot,{...d,ports:[{...wiring,[field]:false}]},p,token,true,false),false);
 for(const connectedDevice of ['ground-bridge','fill-bridge','router'])assert.equal(canControlPoe(snapshot,{...d,ports:[{...wiring,connectedDevice}]},{...p,connectedDevice},token,true,false),false);
});
