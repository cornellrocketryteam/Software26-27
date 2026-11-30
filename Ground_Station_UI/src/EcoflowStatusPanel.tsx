import {useEffect, useRef, useState} from 'react';
import {parseEcoflowStatus} from './ecoflowStatus';
import type {EcoflowStatus} from './ecoflowStatus';
import {canControlAc,parseAcReply} from './ecoflowAc';

export default function EcoflowStatusPanel() {
  const [status,setStatus]=useState<EcoflowStatus|null>(null),[error,setError]=useState(false);
  const [received,setReceived]=useState(0),[now,setNow]=useState(()=>performance.now());
  const [token,setToken]=useState(''),[busy,setBusy]=useState(false),[notice,setNotice]=useState('');
  const [pending,setPending]=useState<{on:boolean;binding:string;load:string}|null>(null);
  const writing=useRef(false),epoch=useRef(0),mounted=useRef(false);
  const post=useRef<AbortController|null>(null);
  useEffect(()=>{
    let stopped=false;mounted.current=true;let timer:ReturnType<typeof setTimeout>;let controller:AbortController|undefined;
    const ticker=setInterval(()=>setNow(performance.now()),1000);
    const poll=async()=>{
      if(writing.current){timer=setTimeout(poll,1000);return;}
      const requestEpoch=epoch.current;controller=new AbortController();const deadline=setTimeout(()=>controller?.abort(),2000);
      try{
        const response=await fetch('/ecoflow-api/v1/ecoflow',{cache:'no-store',signal:controller.signal});
        if(!response.ok)throw new Error('Unavailable');const value=parseEcoflowStatus(await response.json());
        if(!stopped&&epoch.current===requestEpoch){setStatus(value);setError(false);setReceived(performance.now());
          if(value.state!=='cloud-snapshot'||!value.acControl){setToken('');setPending(null);}}
      }catch{if(!stopped&&epoch.current===requestEpoch){setError(true);setToken('');setPending(null);}}
      finally{clearTimeout(deadline);if(!stopped)timer=setTimeout(poll,5000);}
    };
    void poll();return()=>{stopped=true;mounted.current=false;post.current?.abort();clearTimeout(timer);clearInterval(ticker);controller?.abort();};
  },[]);
  const fresh=!error&&received>0&&now-received<8000,display=fresh&&status?.state==='cloud-snapshot';
  const labels={disabled:'Monitoring not configured',pending:'Waiting for cloud read','cloud-snapshot':'Cloud snapshot received','cloud-reports-offline':'Cloud reports power station offline',stale:'Cloud reads are stale',unavailable:'Cloud read unavailable'};
  const reading=(value:number|null|undefined,unit:string)=>display&&value!=null?value.toFixed(1)+unit:'Unavailable';
  const bank=(value:boolean|null|undefined)=>display&&value!=null?value?'Reported enabled':'Reported disabled':'Unknown';
  const confirm=async()=>{
    const action=pending;setPending(null);
    if(!action||!canControlAc(status,token,!error&&received>0&&performance.now()-received<8000,writing.current)||status?.acControl?.binding!==action.binding||status.acControl.connectedLoad!==action.load||status.acOutputEnabled===action.on){setNotice('AC request cancelled: state or load configuration changed.');return;}
    writing.current=true;epoch.current++;setBusy(true);setReceived(0);setNotice('Sending one AC-bank request; awaiting cloud read-back…');
    const controller=new AbortController();post.current=controller;const deadline=setTimeout(()=>controller.abort(),35000);
    try{
      const response=await fetch('/ecoflow-api/v1/ac',{method:'POST',redirect:'error',credentials:'omit',cache:'no-store',signal:controller.signal,
        headers:{'Content-Type':'application/json',Authorization:`Bearer ${token}`},body:JSON.stringify({on:action.on,binding:action.binding})});
      if(response.status===409){if(mounted.current)setNotice('AC service busy; no command dispatched. Confirm again after a fresh read.');return;}
      if(response.status===400||response.status===403){if(mounted.current){setToken('');setNotice('AC request rejected before dispatch. Controls locked.');}return;}
      if(!response.ok)throw new Error('Unknown');const reply=parseAcReply(await response.json(),action.on);
      if(mounted.current){setNotice(reply.confirmed?`AC bank reported ${reply.reportedEnabled?'Enabled':'Disabled'}. This is cloud read-back, not proof of individual outlet power delivery.`:'AC request not confirmed. Controls locked; inspect fresh state.');if(!reply.confirmed)setToken('');}
    }catch{if(mounted.current){setToken('');setNotice('AC outcome unknown. Controls locked; no automatic retry.');}}
    finally{clearTimeout(deadline);writing.current=false;post.current=null;if(mounted.current){setBusy(false);setReceived(0);}}
  };
  return <div className="mb-4 bg-[#D9D9D9] border-[4px] border-black rounded-2xl p-4" aria-label="EcoFlow monitoring">
    <h2 className="text-2xl font-inter font-semibold">EcoFlow RIVER 2 Pro</h2>
    <p>{fresh&&status?labels[status.state]:error?'EcoFlow monitoring unavailable':'Loading power status…'}</p>
    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 my-2">
      <p>Battery: {reading(status?.batteryPercent,'%')}</p><p>Total input: {reading(status?.inputWatts,' W')}</p><p>Total output: {reading(status?.outputWatts,' W')}</p>
      <p>AC output: {reading(status?.acOutputWatts,' W')} · {bank(status?.acOutputEnabled)}</p>
      <p>12V DC output: {reading(status?.dc12vOutputWatts,' W')} · {bank(status?.dc12vOutputEnabled)}</p>
      <p>AC input: {reading(status?.acInputWatts,' W')}</p><p>DC input: {reading(status?.dcInputWatts,' W')}</p><p>USB-C input: {reading(status?.usbCInputWatts,' W')}</p>
    </div>
    <div className="border-2 border-black rounded-xl bg-white p-3 my-3">
      <h3 className="font-semibold">AC sockets · one shared bank</h3><p>FillStation0 · FillStation1 · FillStation2 · FillStation3</p>
      <p>Per-socket switching and metering are unavailable in this integration.</p>
      <label className="block my-2">EcoFlow AC token (this page only)<input className="border-2 border-black rounded-lg p-2 ml-2 max-w-full" type="password" autoComplete="off" maxLength={512} disabled={!status?.acControl||busy} value={token} onChange={e=>{setToken(e.target.value);setPending(null);}}/></label>
      <div className="flex flex-wrap gap-2">{[true,false].map(on=><button key={String(on)} className="border-2 border-black rounded-xl p-2 disabled:opacity-40"
        disabled={!canControlAc(status,token,fresh,busy)||status?.acOutputEnabled===on}
        onClick={()=>setPending({on,binding:status!.acControl!.binding,load:status!.acControl!.connectedLoad})}>Turn AC bank {on?'on':'off'}</button>)}
        <button className="border-2 border-black rounded-xl p-2" disabled={busy} onClick={()=>{setToken('');setPending(null);}}>Lock AC controls</button></div>
      <p>{status?.acControl?'Connected AC load: '+status.acControl.connectedLoad:'AC controls not configured; enrollment and capability verification required.'}</p>
    </div>
    <p>USB-C output: {reading(status?.usbCOutputWatts,' W')} · Independent switching unavailable.</p>
    <p>Read-only cloud readings. Device sample time is unknown; these are not verified live readings or individual socket measurements.</p>
    <p>Bank state does not confirm power delivery. Runtime estimate unavailable until API units are verified; 12V DC excludes USB outputs.</p>
    <p>Wi-Fi bridge power is never a controlled load. No 12V, USB-C or whole-station switch command is provided.</p>
    {notice&&<p role="status" className="mt-2 font-semibold">{notice}</p>}
    {pending&&<div role="dialog" aria-modal="true" aria-label="Confirm EcoFlow AC bank" className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50"><div className="bg-[#D9D9D9] border-[6px] border-black rounded-3xl p-6 max-w-lg">
      <h3 className="text-2xl font-semibold">Turn the entire AC bank {pending.on?'on':'off'}?</h3><p>{pending.load}</p><p>All four AC outlets change together. Confirm the electronics are ready. Wi-Fi bridges must not be connected to this bank.</p>
      <button className="bg-[#E27D7D] border-2 border-black rounded-xl p-3 mr-3" onClick={()=>void confirm()}>Confirm AC bank change</button>
      <button className="border-2 border-black rounded-xl p-3" onClick={()=>setPending(null)}>Cancel</button>
    </div></div>}
  </div>;
}
