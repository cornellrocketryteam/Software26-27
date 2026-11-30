export type OmadaStatus = {
  sampleState:'pending'|'current'|'unavailable'|'stale';description:string|null;objectId:string|null;
  managementUptimeSeconds:number|null;interfaceCount:number|null;
  interfaces:{ifIndex:number;description:string|null;operStatus:number|null;highSpeedMbps:number|null}[];
};
export function parseOmadaStatus(raw:unknown):OmadaStatus {
  const object=(v:unknown):Record<string,unknown>=>{if(!v||typeof v!=='object'||Array.isArray(v))throw new Error('Invalid SNMP object');return v as Record<string,unknown>;};
  const number=(v:unknown,max:number,integer=false):number|null=>{if(v===null)return null;if(typeof v!=='number'||!Number.isFinite(v)||v<0||v>max||(integer&&!Number.isInteger(v)))throw new Error('Invalid SNMP number');return v;};
  const text=(v:unknown):string|null=>{if(v===null)return null;if(typeof v!=='string'||v.length>256)throw new Error('Invalid SNMP text');return v;};
  const d=object(raw);
  if(d.protocol!=='snmp-v2c-get'||d.identityAuthenticated!==false||d.physicalPortMappingVerified!==false||d.powerWritesEnabled!==false||!['pending','current','unavailable','stale'].includes(d.sampleState as string)||!Array.isArray(d.interfaces)||d.interfaces.length>8)throw new Error('Invalid SNMP capability');
  const seen=new Set<number>();
  const interfaces=d.interfaces.map(raw=>{const v=object(raw);const index=number(v.ifIndex,65535,true);const oper=number(v.operStatus,7,true);
    if(index===null||index===0||seen.has(index)||oper===0)throw new Error('Invalid interface index/status');seen.add(index);
    return {ifIndex:index,description:text(v.description),operStatus:oper,highSpeedMbps:number(v.highSpeedMbps,4294967295,true)};});
  return {sampleState:d.sampleState as OmadaStatus['sampleState'],description:text(d.description),objectId:text(d.objectId),managementUptimeSeconds:number(d.managementUptimeSeconds,42949672.95),interfaceCount:number(d.interfaceCount,65535,true),interfaces};
}
