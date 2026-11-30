export type StarlinkStatus = {
  enabled: boolean; state: 'disabled' | 'pending' | 'terminal-snapshot' | 'unavailable' | 'stale';
  ageSeconds: number | null; latencyMs: number | null; pingDropFraction: number | null;
  downloadBps: number | null; uploadBps: number | null; obstructionFraction: number | null;
  uptimeSeconds: number | null; currentlyObstructed: boolean | null;
  hardwareVersion: string | null; softwareVersion: string | null;
};
export function parseStarlinkStatus(raw: unknown): StarlinkStatus {
  if (!raw || typeof raw !== 'object') throw new Error('Invalid terminal status');
  const v = raw as Record<string, unknown>;
  if (v.readOnly !== true || v.deviceSampleTimeKnown !== false || typeof v.enabled !== 'boolean' ||
      !['disabled','pending','terminal-snapshot','unavailable','stale'].includes(v.state as string) || v.enabled === (v.state === 'disabled')) throw new Error('Invalid terminal state');
  const metric = (key: string, max: number) => {
    const x = v[key];
    if (x !== null && (typeof x !== 'number' || !Number.isFinite(x) || x < 0 || x > max)) throw new Error('Invalid terminal metric');
    return x as number | null;
  };
  const text = (key: string) => {
    const x = v[key];
    if (x !== null && (typeof x !== 'string' || x.length === 0 || x.length > 160 || Array.from(x).some(c => c.charCodeAt(0) < 32 || c.charCodeAt(0) === 127))) throw new Error('Invalid terminal version');
    return x as string | null;
  };
  const ageSeconds = metric('ageSeconds', Number.MAX_VALUE);
  const latencyMs = metric('latencyMs', 1e6), pingDropFraction = metric('pingDropFraction', 1);
  const downloadBps = metric('downloadBps', 1e12), uploadBps = metric('uploadBps', 1e12);
  const obstructionFraction = metric('obstructionFraction', 1), uptimeSeconds = metric('uptimeSeconds', Number.MAX_SAFE_INTEGER);
  const hardwareVersion = text('hardwareVersion'), softwareVersion = text('softwareVersion');
  const currentlyObstructed = v.currentlyObstructed;
  if (currentlyObstructed !== null && typeof currentlyObstructed !== 'boolean') throw new Error('Invalid obstruction flag');
  const values = [latencyMs,pingDropFraction,downloadBps,uploadBps,obstructionFraction,uptimeSeconds,hardwareVersion,softwareVersion,currentlyObstructed];
  if (v.state !== 'terminal-snapshot' && values.some(x => x !== null)) throw new Error('Inactive terminal metrics');
  if (v.state === 'terminal-snapshot' && ageSeconds === null) throw new Error('Missing terminal age');
  return {enabled:v.enabled,state:v.state as StarlinkStatus['state'],ageSeconds,latencyMs,pingDropFraction,downloadBps,uploadBps,obstructionFraction,uptimeSeconds,hardwareVersion,softwareVersion,currentlyObstructed};
}
