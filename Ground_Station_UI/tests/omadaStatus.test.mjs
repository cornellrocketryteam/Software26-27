import test from 'node:test';import assert from 'node:assert/strict';
import {parseOmadaStatus} from '../src/omadaStatus.ts';
const value={protocol:'snmp-v2c-get',identityAuthenticated:false,physicalPortMappingVerified:false,powerWritesEnabled:false,sampleState:'current',description:'fixture',objectId:null,managementUptimeSeconds:0,interfaceCount:5,interfaces:[{ifIndex:7,description:'fixture interface',operStatus:1,highSpeedMbps:1000}]};
test('SNMP parser preserves explicit indexes and zero uptime',()=>{const r=parseOmadaStatus(value);assert.equal(r.managementUptimeSeconds,0);assert.equal(r.interfaces[0].ifIndex,7);});
test('SNMP parser rejects fabricated capabilities and malformed values',()=>{for(const raw of [{...value,powerWritesEnabled:true},{...value,identityAuthenticated:true},{...value,interfaceCount:-1},{...value,interfaces:[{...value.interfaces[0],operStatus:9}]}])assert.throws(()=>parseOmadaStatus(raw));});
