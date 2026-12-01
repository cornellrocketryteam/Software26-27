import {validOperatorCode} from './operatorCode';
import {useEffect, useRef, useState} from 'react';
import {useNavigate} from 'react-router-dom';
import crtLogo from './assets/CRT_LOGO.png';
import WanStatusPanel from './WanStatusPanel';
import EcoflowStatusPanel from './EcoflowStatusPanel';
import StarlinkStatusPanel from './StarlinkStatusPanel';
import OmadaReadings from './OmadaReadings';
import PoeReadings from './PoeReadings';
import {canControlPoe,parsePoeReply} from './poe';
import {canControlPower, parseNetworkSnapshot, parsePowerReply} from './networkDevices';
import type {NetworkSnapshot} from './networkDevices';

const stateLabels = {
  not_configured: 'Not configured', inspection_pending: 'Management inspection pending',
  available: 'Available', unavailable: 'Unavailable', unknown: 'Unknown outcome',
};
const metrics: Record<string, [string, string]> = {
  powerW: ['Power', 'W'], voltageV: ['Voltage', 'V'], currentA: ['Current', 'A'], energyWh: ['Energy', 'Wh'],
};

export default function NetworkDevicesPage() {
  const navigate = useNavigate();
  const [snapshot, setSnapshot] = useState<NetworkSnapshot | null>(null);
  const [token, setToken] = useState('');
  const [code, setCode] = useState('');
  const [unlocking, setUnlocking] = useState(false);
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState<{id: string; address: string; load: string; on: boolean;port?:number;binding?:string} | null>(null);
  const epoch = useRef(0); const writing = useRef(false); const mounted = useRef(false);
  const postController = useRef<AbortController | null>(null);
  const [error, setError] = useState('');
  const [receivedAt, setReceivedAt] = useState(0);
  const [now, setNow] = useState(() => performance.now());
  useEffect(() => {
    let stopped = false; mounted.current = true;
    let timer: ReturnType<typeof setTimeout>;
    let controller: AbortController | undefined;
    const tick = setInterval(() => setNow(performance.now()), 1000);
    const poll = async () => {
      if (writing.current) {timer = setTimeout(poll, 3000); return;}
      const requestEpoch = epoch.current;
      controller = new AbortController();
      const deadline = setTimeout(() => controller?.abort(), 7000);
      try {
        const response = await fetch('/network-api/v1/devices', {cache: 'no-store', signal: controller.signal});
        if (!response.ok) throw new Error('Network device service is unavailable.');
        const value = parseNetworkSnapshot(await response.json());
        if (!stopped && requestEpoch === epoch.current) {setSnapshot(value); setReceivedAt(performance.now()); setError(''); if (!value.powerWritesConfigured) {setToken(''); setPending(null);}}
      } catch {
        if (!stopped && requestEpoch === epoch.current) {setError('Network device service is unavailable or returned invalid data.'); setToken(''); setPending(null);}
      } finally {
        clearTimeout(deadline);
        if (!stopped) timer = setTimeout(poll, 3000);
      }
    };
    void poll();
    return () => {stopped = true; mounted.current = false; postController.current?.abort(); clearTimeout(timer); clearInterval(tick); controller?.abort();};
  }, []);
  const fresh = !error && receivedAt > 0 && now - receivedAt < 8000;
  const unlock = async () => {
    const entered = code.trim();
    if (!validOperatorCode(entered) || unlocking || busy) return;
    setUnlocking(true); setNotice('Checking operator authorization…');
    const controller = new AbortController();
    const deadline = setTimeout(() => controller.abort(), 5000);
    try {
      const response = await fetch('/network-api/v1/operator/unlock', {
        method: 'POST', credentials: 'omit', redirect: 'error', cache: 'no-store',
        signal: controller.signal,
        headers: {'Content-Type': 'application/json', Authorization: `Bearer ${entered}`},
        body: '{}',
      });
      if (response.status === 429) throw new Error('Too many incorrect attempts. Wait one minute before unlocking again.');
      if (response.status === 403) throw new Error('Incorrect operator code. No power command was sent.');
      if (!response.ok || (await response.json()).authorized !== true) throw new Error('Unlock unavailable. No power command was sent.');
      if (mounted.current) {setToken(entered); setCode(''); setNotice('Controls unlocked for this page. Each power change still needs confirmation.');}
    } catch (error) {
      if (mounted.current) {setToken(''); setNotice(error instanceof Error && error.name !== 'AbortError' ? error.message : 'Unlock timed out. No power command was sent.');}
    } finally {clearTimeout(deadline); if (mounted.current) setUnlocking(false);}
  };
  const confirmPower = async () => {
    const action = pending;
    const device = snapshot?.devices.find(value => value.id === action?.id);
    const current = !error && receivedAt > 0 && performance.now() - receivedAt < 8000;
    const port=device?.poePorts?.find(p=>p.port===action?.port);
    const eligible=!!device&&(action?.port!==undefined?!!port&&canControlPoe(snapshot,device,port,token,current,writing.current):canControlPower(snapshot,device,token,current,writing.current));
    setPending(null);
    if (!action || !device || !eligible
      || device.address !== action.address || (action.port!==undefined?port?.connectedDevice!==action.load||port?.binding!==action.binding||port?.adminEnabled===action.on:device.connectedLoad !== action.load || device.output === action.on)) {
      setNotice('Power request cancelled: status or device configuration changed.'); return;
    }
    writing.current = true; epoch.current++; setBusy(true); setReceivedAt(0);
    const controller = new AbortController(); postController.current = controller;
    const deadline = setTimeout(() => controller.abort(), 8000);
    setNotice(action.port!==undefined?'Sending explicit PoE request; awaiting administrative readback…':'Sending explicit power request; awaiting relay readback…');
    try {
      const suffix=action.port!==undefined?`ports/${action.port}/power`:'output';
      const response = await fetch(`/network-api/v1/devices/${encodeURIComponent(action.id)}/${suffix}`, {
        method: 'POST', redirect: 'error', credentials: 'omit', cache: 'no-store', signal: controller.signal,
        headers: {'Content-Type': 'application/json', Authorization: `Bearer ${token}`},
        body: JSON.stringify(action.port!==undefined?{on:action.on,binding:action.binding}:{on: action.on}),
      });
      if (response.status === 403) {
        if (mounted.current) {setToken(''); setNotice('Operator authorization rejected. Controls locked.');} return;
      }
      if (response.status === 429) {
        if (mounted.current) {setToken(''); setNotice('Operator unlock rate-limited. No power command was sent. Wait one minute.');} return;
      }
      if (response.status === 409) {
        if (mounted.current) setNotice('Device busy; no power request dispatched. Wait for fresh status before confirming again.');
        return;
      }
      if (!response.ok) throw new Error('Power outcome unknown');
      const raw=await response.json();
      const reply = action.port!==undefined?parsePoeReply(raw,action.on,action.port):parsePowerReply(raw, action.on);
      if (mounted.current) {
        setNotice(reply.confirmed ? action.port!==undefined?`PoE configuration reported ${reply.output?'Enabled':'Disabled'}. Waiting for fresh status; load health is not confirmed.`:`Relay reported ${reply.output ? 'On' : 'Off'}. Waiting for fresh status; this does not prove the attached load is operating.`
          : `Request not confirmed: relay reported ${reply.output ? 'On' : 'Off'}. Inspect before another request.`);
        if (!reply.confirmed) setToken('');
      }
    } catch {
      if (mounted.current) {setToken(''); setNotice('Power outcome unknown. Controls locked; inspect fresh relay status before another request. No automatic retry.');}
    } finally {
      clearTimeout(deadline); writing.current = false; postController.current = null;
      if (mounted.current) {setBusy(false); setReceivedAt(0);}
    }
  };
  return <div className="min-h-screen bg-white">
    <header className="bg-[#F9F9EB] px-8 py-4 flex flex-wrap items-center justify-between gap-4">
      <div className="flex items-center gap-4">
        <button onClick={() => navigate('/stations')} aria-label="Go to stations"><img src={crtLogo} alt="CRT Logo" className="h-16" /></button>
        <h1 className="text-4xl font-inter">Network devices</h1>
      </div>
      <button onClick={() => navigate('/stations')} className="bg-white border-[4px] border-black rounded-3xl px-6 py-2 text-lg font-inter">Back to stations</button>
    </header>
    <main className="p-4 sm:p-8">
      <p className="mb-4">Device status and recorded wiring. Power requests require configured loads, fresh status and operator authorization.</p>
      <WanStatusPanel />
      <StarlinkStatusPanel />
      <EcoflowStatusPanel />
      {error && <p role="alert" className="mb-4 font-semibold">{error} {snapshot ? 'Previous readings are not current.' : ''}</p>}
      {!snapshot && !error && <p role="status">Loading device inventory…</p>}
      <div className="mb-4 bg-[#D9D9D9] border-[4px] border-black rounded-2xl p-4">
        {token ? <p role="status">Controls unlocked for this page.</p> : <>
          <label className="block">{snapshot?.operatorPinConfigured ? 'Operator PIN' : 'Operator token (legacy)'}
            <input type="password" autoComplete="off" inputMode={snapshot?.operatorPinConfigured ? 'numeric' : 'text'}
              maxLength={snapshot?.operatorPinConfigured ? 6 : 512} value={code}
              disabled={!snapshot?.powerWritesConfigured || busy || unlocking}
              onChange={event => {setCode(event.target.value); setPending(null);}}
              onKeyDown={event => {if (event.key === 'Enter') void unlock();}}
              className="bg-white border-2 border-black rounded-lg px-3 py-2 ml-2" />
          </label>
          <button disabled={!snapshot?.powerWritesConfigured || !validOperatorCode(code.trim()) || busy || unlocking}
            onClick={() => void unlock()} className="mt-2 border-2 border-black rounded-xl px-4 py-2 bg-white">
            {unlocking ? 'Checking…' : 'Unlock controls'}
          </button>
        </>}
        <button disabled={busy || unlocking} onClick={() => {setToken(''); setCode(''); setPending(null);}}
          className="mt-2 ml-2 border-2 border-black rounded-xl px-4 py-2 bg-white">Lock controls</button>
        <p>{snapshot?.powerWritesConfigured ? 'Unlock is verified before commands are enabled. Authorization is kept only on this page.' : 'Power writes are not configured on the server.'}</p>
      </div>
      {notice && <p role="status" className="mb-4 font-semibold">{notice}</p>}
      {pending && <div role="dialog" aria-modal="true" aria-label={pending.port!==undefined?(pending.load==='fill-station'?'Confirm board PoE':'Confirm camera PoE'):'Confirm plug power'} className="fixed inset-0 bg-black/50 flex items-center justify-center p-4 z-50">
        <div className="bg-[#D9D9D9] border-[6px] border-black rounded-3xl p-6 max-w-lg">
          <h2 className="text-2xl font-semibold">Turn {pending.on ? 'On' : 'Off'} {pending.id}?</h2>
          <p>{pending.load} · {pending.address}{pending.port!==undefined?` · port ${pending.port}`:''}</p>
          <p className="my-3">{pending.port!==undefined?(pending.load==='fill-station'?'This immediately changes SK-AM64B power. Turning it off stops telemetry and commanding and can interrupt recordings. Stop the physical test and export important recordings first; buffered rows may be lost. The switch and bridges remain powered. Use a separate confirmed On request to restore power; there is no automatic cycle or retry.':'This changes camera PoE immediately. The stream may stop; turning PoE on does not prove camera recovery.'):'This sends an immediate relay request. Confirm the connected load is ready.'}</p>
          <button onClick={() => void confirmPower()} className="bg-[#E27D7D] border-[4px] border-black rounded-xl px-4 py-2 mr-3">Confirm power request</button>
          <button onClick={() => setPending(null)} className="bg-white border-[4px] border-black rounded-xl px-4 py-2">Cancel</button>
        </div>
      </div>}
      {snapshot && <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {snapshot.devices.map(device => {
          const current = fresh && !device.stale;
          return <section key={device.id} aria-label={device.id} className="bg-[#D9D9D9] border-[6px] border-black rounded-3xl p-5 min-w-0">
            <h2 className="text-2xl font-inter font-semibold break-words">{device.id}</h2>
            <p>{device.model} · {device.address ?? 'Address not configured'}</p>
            <p className="font-semibold my-2">{fresh ? device.state === 'available' && device.stale ? 'Stale readings' : stateLabels[device.state] : 'Status unavailable'}</p>
            <div className="bg-white border-[4px] border-black rounded-2xl p-4">
              {device.kind === 'shelly' ? <>
                <p>Connected load: {device.connectedLoad ?? 'Not assigned'}</p>
                <p>Relay report: {current && device.output !== null ? device.output ? 'On' : 'Off' : 'Unknown'}</p>
                <div className="flex flex-wrap gap-3 my-3">{[true, false].map(on => <button key={String(on)}
                  disabled={!canControlPower(snapshot, device, token, fresh, busy) || device.output === on}
                  onClick={() => setPending({id: device.id, address: device.address!, load: device.connectedLoad!, on})}
                  className="bg-white border-[4px] border-black rounded-xl px-4 py-2 disabled:opacity-40">
                  Turn {on ? 'on' : 'off'}
                </button>)}</div>
                {Object.entries(metrics).map(([key, [label, unit]]) => <p key={key}>{label}: {current && device.metrics[key] !== undefined ? `${device.metrics[key]} ${unit}` : 'Unavailable'}</p>)}
              </> : device.snmp ? <OmadaReadings status={device.snmp} current={current} /> : <p>Live metrics are pending management-interface inspection.</p>}
              {device.radio&&<div className="mt-3"><h3 className="font-semibold">Bridge radio · verified MIB profile</h3>
                <p>RSSI: {current&&device.radio.rssiDbm!==null?device.radio.rssiDbm+' dBm':'Unknown'} · SNR: {current&&device.radio.snrDb!==null?device.radio.snrDb+' dB':'Unknown'}</p>
                <p>Reported RX/TX rate: {current?device.radio.rxRateMbps??'Unknown':'Unknown'} / {current?device.radio.txRateMbps??'Unknown':'Unknown'} Mbps</p>
                <p>Association: {current&&device.radio.associated!==null?device.radio.associated?'Reported associated':'Reported disconnected':'Unknown'}</p>
                <p>Peer direction and MIB scaling require device verification; rates are not measured throughput.</p></div>}
              {device.poePorts&&<PoeReadings device={device} snapshot={snapshot} token={token} fresh={fresh} busy={busy}
                onSelect={(port,on)=>setPending({id:device.id,address:device.address!,load:port.connectedDevice!,on,port:port.port,binding:port.binding})}/>}
              {device.ports && <div className="overflow-x-auto mt-3"><table className="w-full text-left">
                <caption className="text-left font-semibold mb-2">Recorded port wiring · not live port state</caption>
                <thead><tr><th className="pr-3">Port</th><th className="pr-3">Connection</th><th>Capability</th></tr></thead>
                <tbody>{device.ports.map(port => <tr key={port.port}>
                  <td className="pr-3">{port.port}</td><td className="pr-3">{port.connectedDevice ?? 'Unassigned'}{port.connectivityCritical ? ' · Infrastructure' : ''}</td>
                  <td>{port.poeCapable ? 'PoE-capable' : 'Non-PoE'}</td>
                </tr>)}</tbody>
              </table></div>}
            </div>
          </section>;
        })}
      </div>}
    </main>
  </div>;
}
