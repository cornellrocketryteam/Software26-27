import {useEffect, useState} from 'react';
import {parseStarlinkStatus} from './starlinkStatus';
import type {StarlinkStatus} from './starlinkStatus';

export default function StarlinkStatusPanel() {
  const [status, setStatus] = useState<StarlinkStatus | null>(null);
  const [error, setError] = useState(false);
  const [received, setReceived] = useState(0);
  const [now, setNow] = useState(() => performance.now());
  useEffect(() => {
    let stopped = false; let timer: ReturnType<typeof setTimeout>; let controller: AbortController | undefined;
    const ticker = setInterval(() => setNow(performance.now()), 1000);
    const poll = async () => {
      controller = new AbortController();
      const deadline = setTimeout(() => controller?.abort(), 2000);
      try {
        const response = await fetch('/starlink-api/v1/starlink', {cache:'no-store',signal:controller.signal});
        if (!response.ok) throw new Error('Terminal unavailable');
        const value = parseStarlinkStatus(await response.json());
        if (!stopped) {setStatus(value);setError(false);setReceived(performance.now());}
      } catch {if (!stopped) setError(true);}
      finally {clearTimeout(deadline);if (!stopped) timer = setTimeout(poll,5000);}
    };
    void poll();
    return () => {stopped = true;clearTimeout(timer);clearInterval(ticker);controller?.abort();};
  }, []);
  const fresh = !error && received > 0 && now - received < 8000;
  const display = fresh && status?.state === 'terminal-snapshot';
  const labels = {disabled:'Terminal monitoring not configured',pending:'Waiting for terminal read',
    'terminal-snapshot':'Terminal snapshot received',unavailable:'Terminal read unavailable',stale:'Terminal reads are stale'};
  const reading = (value: number | null | undefined, unit: string, scale = 1) => display && value != null ? (value * scale).toFixed(1) + unit : 'Unavailable';
  return <div className="mb-4 bg-[#D9D9D9] border-[4px] border-black rounded-2xl p-4" aria-label="Starlink monitoring">
    <h2 className="text-2xl font-inter font-semibold">Starlink terminal</h2>
    <p>{fresh && status ? labels[status.state] : error ? 'Starlink monitoring unavailable' : 'Loading terminal status…'}</p>
    <div className="grid grid-cols-1 md:grid-cols-3 gap-3 my-2">
      <p>Terminal ping latency: {reading(status?.latencyMs,' ms')}</p>
      <p>Terminal ping drop: {reading(status?.pingDropFraction,'%',100)}</p>
      <p>Obstruction fraction: {reading(status?.obstructionFraction,'%',100)}</p>
      <p>Download throughput: {reading(status?.downloadBps,' Mbps',1e-6)}</p>
      <p>Upload throughput: {reading(status?.uploadBps,' Mbps',1e-6)}</p>
      <p>Terminal uptime: {reading(status?.uptimeSeconds,' s')}</p>
    </div>
    <p>Hardware: {display ? status.hardwareVersion ?? 'Unknown' : 'Unknown'} · Firmware: {display ? status.softwareVersion ?? 'Unknown' : 'Unknown'}</p>
    <p>Read-only local terminal readings; sample time is unknown. Throughput is not a speed test, and terminal uptime is not WAN uptime.</p>
    <p>Generic WAN probes above remain separate. Local commanding does not require Starlink.</p>
  </div>;
}
