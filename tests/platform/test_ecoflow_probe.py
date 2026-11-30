import hashlib
import hmac
import importlib.util
from pathlib import Path
import unittest
import tempfile
import os

spec = importlib.util.spec_from_file_location('ecoflow_probe', Path(__file__).resolve().parents[2] / 'ground-station/network-devices/ecoflow_probe.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class EcoflowProbeTests(unittest.TestCase):
    def test_credentials_require_private_regular_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'credentials'
            path.write_text('{"accessKey":"access","secretKey":"secret"}')
            path.chmod(0o600)
            self.assertEqual(m.read_credentials(path)['accessKey'], 'access')
            path.chmod(0o644)
            with self.assertRaises(m.ProbeError):
                m.read_credentials(path)
            link = Path(directory) / 'link'
            link.symlink_to(path)
            with self.assertRaises(OSError):
                m.read_credentials(link)
            fifo = Path(directory) / 'fifo'
            os.mkfifo(fifo, 0o600)
            with self.assertRaises(m.ProbeError):
                m.read_credentials(fifo)

    def test_signature_and_get(self):
        req = m.signed_request('us', {'accessKey': 'access', 'secretKey': 'secret'}, 'quota/all', {'sn': 'ABC'}, 123, 456)
        expected = hmac.new(b'secret', b'sn=ABC&accessKey=access&nonce=123&timestamp=456', hashlib.sha256).hexdigest()
        self.assertEqual(req.get_method(), 'GET')
        self.assertEqual(req.get_header('Sign'), expected)
        self.assertIsNone(req.data)

    def test_offline_never_queries_quota(self):
        calls = []
        def fetch(*args):
            calls.append(args[2])
            return [{'sn': 'ABC', 'online': 0}]
        result = m.probe('us', {}, 'ABC', fetch)
        self.assertEqual(calls, ['list'])
        self.assertEqual(result['state'], 'cloud-reports-offline')

    def test_snapshot_is_not_sample_freshness(self):
        def fetch(region, credentials, endpoint, params):
            return [{'sn': 'ABC', 'online': 1}] if endpoint == 'list' else {'pd.soc': 0, 'inv.inputWatts': 1, 'mppt.inWatts': 0, 'pd.typecChaWatts': 0, 'pd.wattsOutSum': 12}
        result = m.probe('us', {}, 'ABC', fetch)
        self.assertEqual(result['batteryPercent'], 0)
        self.assertFalse(result['deviceSampleTimeKnown'])
        self.assertEqual(result['outputWatts'], 12)

    def test_missing_and_invalid_values_unknown(self):
        self.assertTrue(all(value is None for value in m.metrics({'bms_bmsStatus.soc': True, 'pd.wattsInSum': float('nan'), 'pd.wattsOutSum': -1}).values()))

    def test_bank_metrics_and_remaining_time_are_optional_and_strict(self):
        value=m.metrics({'inv.outputWatts':0,'pd.carWatts':12,'pd.remainTime':90,'mppt.cfgAcEnabled':0,'pd.carState':1})
        self.assertEqual(value['acOutputWatts'],0);self.assertEqual(value['dc12vOutputWatts'],12)
        self.assertIsNone(value['remainingMinutes']);self.assertIs(value['acOutputEnabled'],False)
        self.assertIs(value['dc12vOutputEnabled'],True)
        value=m.metrics({'pd.remainTime':65535,'mppt.cfgAcEnabled':255,'pd.carState':'1'})
        for key in ('remainingMinutes','acOutputEnabled','dc12vOutputEnabled'):self.assertIsNone(value[key])

    def test_documented_river_fields_and_complete_input_sum(self):
        value=m.metrics({'pd.soc':29,'inv.inputWatts':10,'mppt.inWatts':20,'pd.typecChaWatts':0,'pd.typec1Watts':18,'bms_emsStatus.dsgRemainTime':5999})
        self.assertEqual(value['batteryPercent'],29)
        self.assertEqual(value['inputWatts'],30)
        self.assertEqual(value['acInputWatts'],10)
        self.assertEqual(value['dcInputWatts'],20)
        self.assertEqual(value['usbCInputWatts'],0)
        self.assertEqual(value['usbCOutputWatts'],18)
        self.assertIsNone(value['remainingMinutes'])
        partial=m.metrics({'inv.inputWatts':10,'pd.wattsInSum':999,'pd.remainTime':90})
        self.assertIsNone(partial['inputWatts'])
        self.assertIsNone(partial['remainingMinutes'])

    def test_unenrolled_refused(self):
        with self.assertRaises(m.ProbeError):
            m.probe('us', {}, 'ABC', lambda *args: [])

    def test_redirect_refused(self):
        with self.assertRaises(m.ProbeError):
            m.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.com')


if __name__ == '__main__':
    unittest.main()
