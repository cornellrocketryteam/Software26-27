import type {EcoflowStatus} from './ecoflowStatus.ts';
export type AcCapability={configured:true;ready:boolean;bank:'ac';allAcSocketsTogether:true;connectedLoad:string;binding:string};
export function parseAcCapability(raw:unknown):AcCapability|null{
 if(raw===undefined||raw===null)return null;
 if(typeof raw!=='object')throw new Error('Invalid AC capability');const v=raw as Record<string,unknown>;
 if(v.configured!==true||typeof v.ready!=='boolean'||v.bank!=='ac'||v.allAcSocketsTogether!==true||typeof v.connectedLoad!=='string'||!v.connectedLoad.trim()||v.connectedLoad.length>160||typeof v.binding!=='string'||! /^[0-9a-f]{64}$/.test(v.binding))throw new Error('Invalid AC configuration');
 return v as AcCapability;
}
export function canControlAc(status:EcoflowStatus|null,token:string,fresh:boolean,busy:boolean):boolean{
 return !!status?.acControl?.ready&&fresh&&!busy&&status.state==='cloud-snapshot'&&status.acOutputEnabled!==null
  &&token.length>=24&&token.length<=512&&Array.from(token).every(c=>c.charCodeAt(0)>=32&&c.charCodeAt(0)<=126);
}
export function parseAcReply(raw:unknown,on:boolean):{confirmed:boolean;reportedEnabled:boolean}{
 if(!raw||typeof raw!=='object')throw new Error('Invalid AC readback');const v=raw as Record<string,unknown>;
 if(v.requestedOn!==on||typeof v.confirmed!=='boolean'||typeof v.reportedEnabled!=='boolean'||typeof v.dispatched!=='boolean')throw new Error('Invalid AC readback');
 return {confirmed:v.confirmed&&v.reportedEnabled===on,reportedEnabled:v.reportedEnabled};
}
