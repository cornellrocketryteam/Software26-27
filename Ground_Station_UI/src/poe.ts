import type {NetworkDevice,NetworkSnapshot} from './networkDevices.ts';
export type PoePort={port:number;group:number;index:number;adminEnabled:boolean|null;detectionStatus:number|null;canSetPower:boolean;binding:string;connectedDevice:string|null};
export function parsePoePorts(raw:unknown):PoePort[]{
 if(!Array.isArray(raw)||raw.length>4)throw new Error('Invalid PoE ports');
 const seen=new Set<number>();
 return raw.map(v=>{if(!v||typeof v!=='object')throw new Error('Invalid PoE port');const p=v as Record<string,unknown>;
  for(const [key,max] of [['port',4],['group',65535],['index',65535]] as const)if(typeof p[key]!=='number'||!Number.isInteger(p[key])||p[key]<1||p[key]>max)throw new Error('Invalid PoE index');
  if(seen.has(p.port as number))throw new Error('Duplicate PoE port');seen.add(p.port as number);
  if(p.adminEnabled!==null&&typeof p.adminEnabled!=='boolean')throw new Error('Invalid PoE admin state');
  if(p.detectionStatus!==null&&(typeof p.detectionStatus!=='number'||!Number.isInteger(p.detectionStatus)||p.detectionStatus<1||p.detectionStatus>6))throw new Error('Invalid PoE detection');
  if(typeof p.canSetPower!=='boolean'||typeof p.binding!=='string'||! /^[0-9a-f]{64}$/.test(p.binding)||(p.connectedDevice!==null&&typeof p.connectedDevice!=='string'))throw new Error('Invalid PoE capability');
  return p as PoePort;
 });
}
export function canControlPoe(snapshot:NetworkSnapshot|null,device:NetworkDevice,port:PoePort,token:string,fresh:boolean,busy:boolean):boolean{
 const wiring=device.ports?.find(p=>p.port===port.port);
 const camera=device.id==='fill-poe-1'&&device.address==='192.168.1.107'&&port.port<=3&&port.connectedDevice==='fillcam'+(port.port-1)&&wiring?.connectivityCritical===false;
 const board=isBoardPoeTarget(device,port);
 return !!snapshot?.powerWritesConfigured&&snapshot.operatorAuthorizationRequired&&fresh&&!busy&&!device.stale&&device.state==='available'
  &&device.kind==='omada-switch'&&(camera||board)
  &&!!wiring&&wiring.connectedDevice===port.connectedDevice&&wiring.poeCapable&&port.canSetPower&&port.adminEnabled!==null&&port.detectionStatus!==null
  &&token.length>=24&&token.length<=512&&Array.from(token).every(c=>c.charCodeAt(0)>=32&&c.charCodeAt(0)<=126);
}
export function isBoardPoeTarget(device:NetworkDevice,port:PoePort):boolean{
 const wiring=device.ports?.find(p=>p.port===port.port);
 return device.id==='fill-poe-2'&&device.address==='192.168.1.108'&&port.port===1&&port.connectedDevice==='fill-station'
  &&wiring?.connectedDevice==='fill-station'&&wiring.connectivityCritical===true&&wiring.poeSplitterCompatible===true&&wiring.powerCyclePlanned===true;
}
export function parsePoeReply(raw:unknown,on:boolean,port:number):{confirmed:boolean;output:boolean}{
 if(!raw||typeof raw!=='object')throw new Error('Invalid PoE reply');const p=raw as Record<string,unknown>;
 if(p.port!==port||p.requestedOn!==on||typeof p.confirmed!=='boolean'||typeof p.adminEnabled!=='boolean'||typeof p.dispatched!=='boolean')throw new Error('Invalid PoE readback');
 return {confirmed:p.confirmed&&p.adminEnabled===on,output:p.adminEnabled};
}
export type RadioMetrics={rssiDbm:number|null;snrDb:number|null;rxRateMbps:number|null;txRateMbps:number|null;associated:boolean|null};
export function parseRadio(raw:unknown):RadioMetrics{
 if(!raw||typeof raw!=='object')throw new Error('Invalid radio metrics');const v=raw as Record<string,unknown>;
 for(const [key,low,high] of [['rssiDbm',-120,0],['snrDb',0,100],['rxRateMbps',0,10000],['txRateMbps',0,10000]] as const){const x=v[key];if(x!==null&&(typeof x!=='number'||!Number.isFinite(x)||x<low||x>high))throw new Error('Invalid radio value');}
 if(v.associated!==null&&typeof v.associated!=='boolean')throw new Error('Invalid association');return v as RadioMetrics;
}
