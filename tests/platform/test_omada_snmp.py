import importlib.util
from pathlib import Path
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"ground-station/network-devices"))
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('omada_snmp',Path(__file__).resolve().parents[2]/'ground-station/network-devices/omada_snmp.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class OmadaSNMP(unittest.TestCase):
    def response(self,request_id=12,community=b'fixture',error=0):
        rows=[]
        for oid,tag,payload in [(m.SYSTEM['description'],4,b'Fixture model firmware'),(m.SYSTEM['objectId'],6,m.oid_bytes('1.3.6.1.4.1.11863')),(m.SYSTEM['uptimeTicks'],0x43,b'\x00'),(m.SYSTEM['interfaceCount'],2,b'\x05')]:
            rows.append(m.tlv(0x30,m.tlv(6,m.oid_bytes(oid))+m.tlv(tag,payload)))
        pdu=m.tlv(0xa2,m.integer(request_id)+m.integer(error)+m.integer(0)+m.tlv(0x30,b''.join(rows)))
        return m.tlv(0x30,m.integer(1)+m.tlv(4,community)+pdu)
    def test_request_is_get_only_and_oids_are_fixed(self):
        request=m.encode_request(b'fixture',12,list(m.SYSTEM.values()))
        self.assertIn(bytes([0xa0]),request)
        result=m.decode_response(self.response(),b'fixture',12,list(m.SYSTEM.values()))
        self.assertEqual(result[m.SYSTEM['uptimeTicks']],0)
        self.assertEqual(result[m.SYSTEM['interfaceCount']],5)
    def test_get_request_matches_fixed_wire_fixture(self):
        expected='302602010104067075626c6963a019020101020100020100300e300c06082b060102010101000500'
        self.assertEqual(m.encode_request(b'public',1,[m.SYSTEM['description']]).hex(),expected)
    def test_identity_mismatch_and_protocol_error_refused(self):
        for data in [self.response(request_id=13),self.response(community=b'other'),self.response(error=2),self.response()+b'extra',b'\x30\x80']:
            with self.assertRaises(m.ProbeError):m.decode_response(data,b'fixture',12,list(m.SYSTEM.values()))
    def test_unknown_oid_value_is_not_zero(self):
        oid=m.SYSTEM['description'];row=m.tlv(0x30,m.tlv(6,m.oid_bytes(oid))+m.tlv(0x80,b''))
        pdu=m.tlv(0xa2,m.integer(12)+m.integer(0)+m.integer(0)+m.tlv(0x30,row))
        result=m.decode_response(m.tlv(0x30,m.integer(1)+m.tlv(4,b'fixture')+pdu),b'fixture',12,[oid])
        self.assertIsNone(result[oid])
    def test_interface_indexes_explicit_and_bounded(self):
        self.assertEqual(len(m.request_oids([])),4)
        self.assertEqual(len(m.request_oids([1,7])),10)
        for indexes in [[0],[True],list(range(1,10)),[1,1]]:
            with self.assertRaises(m.ProbeError):m.request_oids(indexes)
    def test_preview_reads_no_credentials_or_network(self):
        import contextlib,io,json
        out=io.StringIO()
        with patch.object(m,'query',side_effect=AssertionError('network')),patch.object(m,'read_community',side_effect=AssertionError('secret')),contextlib.redirect_stdout(out):m.main(['--device','fill-poe-1'])
        self.assertFalse(json.loads(out.getvalue())['execute'])
    def test_private_credential_file_and_special_files(self):
        import tempfile,os
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'credentials';path.write_text('{"community":"fixture"}');path.chmod(0o600)
            self.assertEqual(m.read_community(path),b'fixture')
            path.chmod(0o644)
            with self.assertRaises(m.ProbeError):m.read_community(path)
            link=Path(d)/'link';link.symlink_to(path)
            with self.assertRaises(OSError):m.read_community(link)
            fifo=Path(d)/'fifo';os.mkfifo(fifo,0o600)
            with self.assertRaises(m.ProbeError):m.read_community(fifo)
    def test_transport_single_bounded_get(self):
        from unittest.mock import MagicMock
        peer=MagicMock();peer.recv.return_value=self.response()
        with patch.object(m.socket,'socket') as factory,patch.object(m.secrets,'randbelow',return_value=11):
            factory.return_value.__enter__.return_value=peer
            values=m.query('192.168.1.107',b'fixture',list(m.SYSTEM.values()))
        peer.connect.assert_called_once_with(('192.168.1.107',161));peer.send.assert_called_once()
        peer.settimeout.assert_called_once_with(2);peer.recv.assert_called_once_with(16385)
        self.assertEqual(values[m.SYSTEM['interfaceCount']],5)
    def test_report_unknown_vs_zero_and_no_port_mapping_claim(self):
        value=m.report({'id':'fixture','address':'192.168.1.107'},[1],{m.SYSTEM['uptimeTicks']:0})
        self.assertEqual(value['managementUptimeSeconds'],0)
        self.assertIsNone(value['interfaces'][0]['operStatus'])
        self.assertFalse(value['physicalPortMappingVerified']);self.assertFalse(value['powerWritesEnabled'])
    def test_fixed_poe_set_transport_is_one_packet(self):
        from unittest.mock import MagicMock
        oid='1.3.6.1.2.1.105.1.1.1.3.1.3'
        row=m.tlv(0x30,m.tlv(6,m.oid_bytes(oid))+m.integer(2))
        response=m.tlv(0x30,m.integer(1)+m.tlv(4,b'write')+m.tlv(0xa2,m.integer(12)+m.integer(0)+m.integer(0)+m.tlv(0x30,row)))
        peer=MagicMock();peer.recv.return_value=response
        with patch.object(m.socket,'socket') as factory,patch.object(m.secrets,'randbelow',return_value=11):
            factory.return_value.__enter__.return_value=peer
            m.set_poe_admin('192.168.1.107',b'write',1,3,False)
        peer.send.assert_called_once();packet=peer.send.call_args.args[0]
        self.assertEqual(m.sequence(packet,0x30,3)[2][0],0xa3)
        peer.recv.assert_called_once_with(16385)
if __name__=='__main__':unittest.main()
