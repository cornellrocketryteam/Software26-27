"""Cloud panel with mocked local responses only; no EcoFlow account or hardware."""
import json
from playwright.sync_api import sync_playwright, expect
expect.set_options(timeout=12000)
BASE = 'http://127.0.0.1:4173'
CONFIG = {'schemaVersion':1,'fillStationWebSocketUrl':None,'grafanaUrl':'/grafana/','fieldMode':True,'map':{'tileUrl':'/tiles/{z}/{x}/{y}.png','tilesConfigured':False}}
DEVICE = {'id':'plug','kind':'shelly','model':'Fixture plug','address':'192.168.1.120','connectedLoad':'Fixture lamp','state':'available','output':False,'metrics':{},'stale':False,'lastSuccessUnixMs':1,'canSetOutput':True}
DATA = {'schemaVersion':1,'devices':[DEVICE],'powerWritesConfigured':True,'operatorAuthorizationRequired':True}
VALUE = {'enabled':True,'state':'cloud-snapshot','readOnly':True,'deviceSampleTimeKnown':False,'ageSeconds':0,'batteryPercent':50,'inputWatts':0,'outputWatts':12,'acOutputWatts':0,'dc12vOutputWatts':12,'remainingMinutes':90,'acOutputEnabled':False,'dc12vOutputEnabled':True}
VALUE.update(usbCOutputWatts=18,acControl={'configured':True,'ready':True,'bank':'ac','allAcSocketsTogether':True,'connectedLoad':'FillStation0–3','binding':'a'*64})
writes=[]
mode = {'value':'snapshot'}
with sync_playwright() as p:
    browser = p.chromium.launch(headless=True, channel='chrome')
    try:
        context = browser.new_context(viewport={'width':1440,'height':1000})
        def route(r):
            req = r.request
            assert req.url.startswith(BASE + '/'), 'External request'
            if req.method == 'POST':
                assert req.url == BASE + '/ecoflow-api/v1/ac'
                assert req.headers['authorization'] == 'Bearer fixture-ac-token-at-least-24'
                assert req.post_data_json == {'on':True,'binding':'a'*64}
                writes.append(req.post_data_json)
                r.fulfill(status=503,content_type='application/json',body='{"outcome":"unknown"}'); return
            if req.url.endswith('/station-config.json'): value = CONFIG
            elif req.url.endswith('/network-api/v1/devices'): value = DATA
            elif req.url.endswith('/network-api/v1/wan'):
                value = {'enabled':False,'state':'disabled','method':'tcp-connect','checkedUnixMs':None,'ageSeconds':None,'observedFailureSpanSeconds':None,'targets':[]}
            elif req.url.endswith('/ecoflow-api/v1/ecoflow'):
                if mode['value'] == 'down': r.fulfill(status=503, body='unavailable'); return
                value = dict(VALUE)
                if mode['value'] != 'snapshot':
                    value.update(state=mode['value'], batteryPercent=None, inputWatts=None, outputWatts=None,acOutputWatts=None,dc12vOutputWatts=None,remainingMinutes=None,acOutputEnabled=None,dc12vOutputEnabled=None)
                    if mode['value'] == 'disabled': value['enabled'] = False
            else: r.continue_(); return
            r.fulfill(content_type='application/json', body=json.dumps(value))
        context.route('**/*', route)
        page = context.new_page()
        errors = []; page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(BASE + '/network')
        panel = page.get_by_label('EcoFlow monitoring', exact=True)
        expect(panel.get_by_text('Battery: 50.0%', exact=True)).to_be_visible()
        expect(panel.get_by_text('Total input: 0.0 W', exact=True)).to_be_visible()
        expect(panel.get_by_text('AC output: 0.0 W · Reported disabled',exact=True)).to_be_visible()
        expect(panel.get_by_text('12V DC output: 12.0 W · Reported enabled',exact=True)).to_be_visible()
        expect(panel.get_by_text('Runtime estimate unavailable until API units are verified;',exact=False)).to_be_visible()
        expect(panel.get_by_role('button',name='Turn AC bank on',exact=True)).to_be_disabled()
        expect(panel.get_by_role('button',name='Turn AC bank off',exact=True)).to_be_disabled()
        token=panel.get_by_label('EcoFlow AC token (this page only)')
        token.fill('fixture-ac-token-at-least-24')
        on=panel.get_by_role('button',name='Turn AC bank on',exact=True)
        expect(on).to_be_enabled()
        expect(panel.get_by_text('USB-C output: 18.0 W · Independent switching unavailable.',exact=True)).to_be_visible()
        on.click();page.get_by_role('button',name='Cancel',exact=True).click();assert writes==[]
        on.click();page.get_by_role('button',name='Confirm AC bank change',exact=True).click()
        expect(panel.get_by_role('status')).to_contain_text('outcome unknown')
        expect(token).to_have_value('');expect(on).to_be_disabled();assert len(writes)==1
        page.screenshot(path='/private/tmp/crt-ecoflow-ac-desktop.png', full_page=True)
        page.set_viewport_size({'width':390,'height':844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path='/private/tmp/crt-ecoflow-ac-mobile.png', full_page=True)
        assert not errors, errors
        print('AC labels, confirmation cancellation, fixed route, unknown outcome lock and mobile passed')
    finally:
        browser.close()
