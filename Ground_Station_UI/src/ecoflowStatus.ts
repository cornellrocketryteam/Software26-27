import {parseAcCapability} from './ecoflowAc.ts';
import type {AcCapability} from './ecoflowAc.ts';
export type EcoflowStatus = {
  enabled: boolean; state: 'disabled' | 'pending' | 'cloud-snapshot' | 'cloud-reports-offline' | 'stale' | 'unavailable';
  ageSeconds: number | null; batteryPercent: number | null; inputWatts: number | null; outputWatts: number | null;
  acOutputWatts:number|null;dc12vOutputWatts:number|null;remainingMinutes:number|null;
  acOutputEnabled:boolean|null;dc12vOutputEnabled:boolean|null;
  usbCOutputWatts:number|null;acControl:AcCapability|null;
  acInputWatts:number|null;dcInputWatts:number|null;usbCInputWatts:number|null;
};
export function parseEcoflowStatus(raw: unknown): EcoflowStatus {
  if (!raw || typeof raw !== 'object') throw new Error('Invalid EcoFlow status');
  const v = raw as Record<string, unknown>;
  const states = ['disabled', 'pending', 'cloud-snapshot', 'cloud-reports-offline', 'stale', 'unavailable'];
  if (typeof v.enabled !== 'boolean' || !states.includes(v.state as string) || v.readOnly !== true || v.deviceSampleTimeKnown !== false || v.enabled === (v.state === 'disabled')) throw new Error('Invalid EcoFlow state');
  const metric = (key: string, max: number) => {
    const x = v[key];
    if (x !== null && (typeof x !== 'number' || !Number.isFinite(x) || x < 0 || x > max)) throw new Error('Invalid EcoFlow metric');
    return x as number | null;
  };
  const ageSeconds = metric('ageSeconds', Number.MAX_VALUE);
  const batteryPercent = metric('batteryPercent', 100), inputWatts = metric('inputWatts', 10000), outputWatts = metric('outputWatts', 10000);
  const optionalMetric=(key:string,max:number)=>v[key]===undefined?null:metric(key,max);
  const flag=(key:string):boolean|null=>{const x=v[key];if(x===null||x===undefined)return null;if(typeof x!=='boolean')throw new Error('Invalid bank flag');return x;};
  const acOutputWatts=optionalMetric('acOutputWatts',10000),dc12vOutputWatts=optionalMetric('dc12vOutputWatts',10000),remainingMinutes=optionalMetric('remainingMinutes',5000);
  const acOutputEnabled=flag('acOutputEnabled'),dc12vOutputEnabled=flag('dc12vOutputEnabled');
  const usbCOutputWatts=optionalMetric('usbCOutputWatts',10000);
  const acInputWatts=optionalMetric('acInputWatts',10000),dcInputWatts=optionalMetric('dcInputWatts',10000),usbCInputWatts=optionalMetric('usbCInputWatts',10000);
  const acControl=parseAcCapability(v.acControl);
  if (v.state !== 'cloud-snapshot' && [batteryPercent,inputWatts,outputWatts,acOutputWatts,dc12vOutputWatts,remainingMinutes,acOutputEnabled,dc12vOutputEnabled,usbCOutputWatts,acInputWatts,dcInputWatts,usbCInputWatts].some(x => x !== null)) throw new Error('Inactive EcoFlow readings');
  if (v.state === 'cloud-snapshot' && ageSeconds === null) throw new Error('Missing cloud age');
  return {enabled: v.enabled, state: v.state as EcoflowStatus['state'], ageSeconds, batteryPercent, inputWatts, outputWatts,acOutputWatts,dc12vOutputWatts,remainingMinutes,acOutputEnabled,dc12vOutputEnabled,usbCOutputWatts,acControl,acInputWatts,dcInputWatts,usbCInputWatts};
}
