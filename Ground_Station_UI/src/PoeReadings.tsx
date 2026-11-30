import {canControlPoe,isBoardPoeTarget} from './poe';
import type {PoePort} from './poe';
import type {NetworkDevice,NetworkSnapshot} from './networkDevices';
export default function PoeReadings({device,snapshot,token,fresh,busy,onSelect}:{device:NetworkDevice;snapshot:NetworkSnapshot;token:string;fresh:boolean;busy:boolean;onSelect:(port:PoePort,on:boolean)=>void}){
 const current=fresh&&!device.stale;const detection=['Unknown','Disabled','Searching','Delivering power','Fault','Test','Other fault'];
 return <div className="mt-3"><h3 className="font-semibold">PoE port readings</h3>
  {device.poePorts?.map(port=><div key={port.port} className="border-2 border-black rounded-xl p-3 my-2">
   <p>Port {port.port} · {port.connectedDevice??'Unassigned'} · PSE {port.group}/{port.index}</p>
   <p>PoE configuration: {current&&port.adminEnabled!==null?port.adminEnabled?'Enabled':'Disabled':'Unknown'}</p>
   <p>Power detection: {current&&port.detectionStatus!==null?detection[port.detectionStatus]:'Unknown'}</p>
   {(device.id==='fill-poe-1'&&port.port<=3||isBoardPoeTarget(device,port))&&<div className="flex flex-wrap gap-2 my-2">{[true,false].map(on=><button key={String(on)}
    className="bg-white border-2 border-black rounded-xl px-3 py-2 disabled:opacity-40"
    disabled={!canControlPoe(snapshot,device,port,token,fresh,busy)||port.adminEnabled===on}
    onClick={()=>onSelect(port,on)}>Turn PoE {on?'on':'off'} · port {port.port}</button>)}</div>}
  </div>)}
  <p>Administrative state is not load health. Protected bridge/uplink ports have no power actions.</p>
 </div>;
}
