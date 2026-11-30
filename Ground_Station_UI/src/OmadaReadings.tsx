import type {OmadaStatus} from './omadaStatus';
export default function OmadaReadings({status,current}:{status:OmadaStatus;current:boolean}) {
  const fresh=current&&status.sampleState==='current';
  const labels={pending:'Waiting for SNMP read',current:'SNMP response received',unavailable:'SNMP read unavailable',stale:'SNMP readings are stale'};
  const states=['Unknown','Up','Down','Testing','Unknown','Dormant','Not present','Lower layer down'];
  return <div>
    <p>{current?labels[status.sampleState]:'SNMP readings unavailable or stale'}</p>
    <p>Device description: {fresh?status.description??'Unknown':'Unknown'}</p>
    <p>Management uptime: {fresh&&status.managementUptimeSeconds!==null?status.managementUptimeSeconds+' s':'Unavailable'}</p>
    <p>Reported interface count: {fresh?status.interfaceCount??'Unknown':'Unknown'}</p>
    {status.interfaces.length>0&&<div className="overflow-x-auto mt-3"><table className="w-full text-left">
      <caption className="text-left font-semibold mb-2">SNMP interfaces · indexes are not verified physical ports</caption>
      <thead><tr><th>Index</th><th>Description</th><th>Operational state</th><th>Reported speed</th></tr></thead>
      <tbody>{status.interfaces.map(row=><tr key={row.ifIndex}><td>{row.ifIndex}</td><td>{fresh?row.description??'Unknown':'Unknown'}</td><td>{fresh&&row.operStatus!==null?states[row.operStatus]:'Unknown'}</td><td>{fresh&&row.highSpeedMbps!==null?row.highSpeedMbps+' Mbps':'Unavailable'}</td></tr>)}</tbody>
    </table></div>}
    <p className="mt-2">Read-only SNMPv2c. These are interface readings, not PoE, radio signal or measured throughput. No power controls.</p>
  </div>;
}
