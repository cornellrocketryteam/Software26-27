"""Camera controls with intercepted HTTP only. Never contacts a device."""
import json
import sys
BOARD="--board" in sys.argv
DEVICE_ID="fill-poe-2" if BOARD else "fill-poe-1"
from playwright.sync_api import sync_playwright,expect
expect.set_options(timeout=12000)
BASE='http://127.0.0.1:4173'
CONFIG={'schemaVersion':1,'fillStationWebSocketUrl':None,'grafanaUrl':'/grafana/','fieldMode':True,'map':{'tileUrl':'/tiles/{z}/{x}/{y}.png','tilesConfigured':False}}
STATE={'on':True,'mode':'normal','binding':'a'*64};writes=[]
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,channel='chrome')
 try:
  context=browser.new_context(viewport={'width':1440,'height':1000})
  def route(r):
   req=r.request;assert req.url.startswith(BASE+'/'),'External request'
   if req.url.endswith('/station-config.json'):value=CONFIG
   elif req.url.endswith('/network-api/v1/operator/unlock'):
    assert req.method=='POST';value={'authorized':True}
   elif req.url.endswith('/network-api/v1/devices'):
    port={'port':1,'group':1,'index':3,'connectedDevice':'fillcam0','adminEnabled':STATE['on'],'detectionStatus':3 if STATE['on'] else 1,'canSetPower':True,'binding':STATE['binding']}
    switch={'id':'fill-poe-1','kind':'omada-switch','model':'Fixture ES205GP','address':'192.168.1.107','state':'available','output':None,'metrics':{},'stale':False,'lastSuccessUnixMs':1,'canSetOutput':False,'poePorts':[port],'ports':[{'port':1,'connectedDevice':'fillcam0','poeCapable':True,'connectivityCritical':False,'powerControlEnabled':False},{'port':4,'connectedDevice':'fill-bridge','poeCapable':True,'connectivityCritical':True,'powerControlEnabled':False}]}
    if BOARD:
     switch.update(id=DEVICE_ID,address='192.168.1.108')
     switch['poePorts'][0]['connectedDevice']='fill-station'
     switch['ports'][0].update(connectedDevice='fill-station',connectivityCritical=True,poeSplitterCompatible=True,powerCyclePlanned=True)
    bridge={'id':'fill-bridge','kind':'omada-bridge','model':'Fixture EAP215','address':'192.168.1.109','state':'available','output':None,'metrics':{},'stale':False,'lastSuccessUnixMs':1,'canSetOutput':False,'radio':{'rssiDbm':-55,'snrDb':22,'rxRateMbps':100,'txRateMbps':80,'associated':True}}
    value={'schemaVersion':1,'devices':[switch,bridge],'powerWritesConfigured':True,'operatorAuthorizationRequired':True}
   elif req.url.endswith(f'/network-api/v1/devices/{DEVICE_ID}/ports/1/power'):
    assert req.method=='POST';body=req.post_data_json;assert body['binding']==STATE['binding'];assert req.headers['authorization'].startswith('Bearer fixture-operator')
    writes.append(body)
    if STATE['mode']=='unknown':r.fulfill(status=503,content_type='application/json',body='{"outcome":"unknown"}');return
    STATE['on']=body['on'];value={'port':1,'requestedOn':body['on'],'confirmed':True,'adminEnabled':body['on'],'detectionStatus':3 if body['on'] else 1,'dispatched':True}
   elif '-api/' in req.url:r.fulfill(status=503,body='unavailable');return
   else:r.continue_();return
   r.fulfill(content_type='application/json',body=json.dumps(value))
  context.route('**/*',route);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(BASE+'/network');off=page.get_by_role('button',name='Turn PoE off · port 1',exact=True)
  expect(off).to_be_disabled();page.get_by_label('Operator token (legacy)').fill('fixture-operator-token-at-least-24');page.get_by_role('button',name='Unlock controls',exact=True).click();expect(off).to_be_enabled()
  assert page.get_by_role('button',name='Turn PoE off · port 4',exact=True).count()==0
  off.click();
  if BOARD:expect(page.get_by_text('This immediately changes SK-AM64B power.',exact=False)).to_be_visible()
  expect(page.get_by_role('dialog',name='Confirm board PoE' if BOARD else 'Confirm camera PoE')).to_be_visible();page.get_by_role('button',name='Cancel',exact=True).click();assert not writes
  off.click();page.get_by_role('button',name='Confirm power request',exact=True).click();expect(page.get_by_text('PoE configuration reported Disabled.',exact=False)).to_be_visible()
  expect(page.get_by_text('PoE configuration: Disabled',exact=True)).to_be_visible();assert len(writes)==1
  STATE['mode']='unknown';on=page.get_by_role('button',name='Turn PoE on · port 1',exact=True);expect(on).to_be_enabled();on.click();page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(page.get_by_text('Power outcome unknown.',exact=False)).to_be_visible();expect(page.get_by_label('Operator token (legacy)')).to_have_value('')
  expect(on).to_be_disabled();page.wait_for_timeout(3500);assert len(writes)==2
  page.get_by_label('Operator token (legacy)').fill('fixture-operator-token-at-least-24');page.get_by_role('button',name='Unlock controls',exact=True).click();expect(on).to_be_enabled();on.click();STATE['binding']='b'*64
  page.wait_for_timeout(3500);page.get_by_role('button',name='Confirm power request',exact=True).click();expect(page.get_by_text('Power request cancelled:',exact=False)).to_be_visible();assert len(writes)==2
  expect(page.get_by_text('RSSI: -55 dBm',exact=False)).to_be_visible()
  page.screenshot(path='/private/tmp/crt-poe-board.png' if BOARD else '/private/tmp/crt-poe-desktop.png',full_page=True);page.set_viewport_size({'width':390,'height':844})
  assert page.evaluate('document.documentElement.scrollWidth <= innerWidth');assert not errors,errors
  print('PoE mocked confirmation/cancel, readback, protected ports, unknown no replay, changed mapping and radio/mobile passed')
 finally:browser.close()
