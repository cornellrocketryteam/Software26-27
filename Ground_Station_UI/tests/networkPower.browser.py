"""Manual LAN relay controls: no operator credentials or actual device traffic."""
import json
from playwright.sync_api import sync_playwright,expect
BASE='http://127.0.0.1:4173';writes=[];held=[];hold={'value':False}
state={'on':True,'mode':'normal','load':'heater2','snapshots':0}
config={'schemaVersion':1,'fillStationWebSocketUrl':None,'grafanaUrl':'/grafana/','fieldMode':True,'map':{'tileUrl':'/tiles/{z}/{x}/{y}.png','tilesConfigured':False}}
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,channel='chrome')
 try:
  context=browser.new_context(viewport={'width':1280,'height':900})
  def route(r):
   req=r.request;assert req.url.startswith(BASE+'/'),'External request'
   if req.url.endswith('/station-config.json'):value=config
   elif req.url.endswith('/network-api/v1/devices'):
    state['snapshots']+=1
    if state['mode']=='down':r.fulfill(status=503,body='unavailable');return
    d={'id':'shelly-plug-3','kind':'shelly','model':'Fixture','address':'192.168.1.114','connectedLoad':state['load'],'state':'available','output':state['on'],'metrics':{'powerW':25 if state['on'] else 0},'stale':False,'lastSuccessUnixMs':1,'canSetOutput':True}
    value={'schemaVersion':1,'devices':[d],'powerWritesConfigured':True,'operatorAuthorizationRequired':False}
    if hold['value']:held.append((r,json.dumps(value)));return
   elif req.url.endswith('/network-api/v1/devices/shelly-plug-3/output'):
    assert req.method=='POST' and 'authorization' not in req.headers
    writes.append(req.post_data_json)
    if state['mode']=='unknown':r.fulfill(status=503,content_type='application/json',body='{"outcome":"unknown"}');return
    state['on']=req.post_data_json['on'];value={'requestedOutput':state['on'],'confirmed':True,'observed':{'state':'available','output':state['on'],'metrics':{'powerW':25 if state['on'] else 0}}}
   elif '-api/' in req.url:r.fulfill(status=503,body='unavailable');return
   else:r.continue_();return
   r.fulfill(content_type='application/json',body=json.dumps(value))
  context.route('**/*',route);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(BASE+'/network');off=page.get_by_role('button',name='Turn off',exact=True);expect(off).to_be_enabled()
  assert page.get_by_role('button',name='Unlock controls',exact=True).count()==0
  assert page.get_by_role('button',name='Lock controls',exact=True).count()==0
  assert page.get_by_label('Operator PIN',exact=True).count()==0
  assert page.get_by_label('Operator token (legacy)',exact=True).count()==0
  off.click();page.get_by_role('button',name='Cancel',exact=True).click();assert writes==[]
  off.click();page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(page.get_by_text('Relay reported Off.',exact=False)).to_be_visible()
  on=page.get_by_role('button',name='Turn on',exact=True);expect(on).to_be_enabled(timeout=1200)
  expect(page.get_by_text('Relay report: Off',exact=True)).to_be_visible();assert writes==[{'on':False}]
  on.click();page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(off).to_be_enabled(timeout=1200);expect(page.get_by_text('Relay report: On',exact=True)).to_be_visible();assert len(writes)==2
  state['mode']='unknown';off.click();page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(page.get_by_text('Power outcome unknown.',exact=False)).to_be_visible();page.wait_for_timeout(3300);assert len(writes)==3
  state['mode']='down';expect(page.get_by_role('alert')).to_be_visible(timeout=12000);expect(off).to_be_disabled()
  state['mode']='normal';page.get_by_role('button',name='Refresh status',exact=True).click();expect(off).to_be_enabled(timeout=1200)
  hold['value']=True;page.wait_for_timeout(3300);assert held
  off.click();page.get_by_role('button',name='Confirm power request',exact=True).click();hold['value']=False
  # The immediate post-command refresh aborts/replaces the obsolete poll.
  for r,body in held:
   try:r.fulfill(content_type='application/json',body=body)
   except Exception:pass
  held.clear();page.get_by_role('button',name='Refresh status',exact=True).click()
  expect(on).to_be_enabled();expect(page.get_by_text('Relay report: Off',exact=True)).to_be_visible();assert len(writes)==4
  on.click();state['load']='Different fixture'
  expect(page.get_by_text('Connected load: Different fixture',exact=True)).to_be_visible(timeout=12000)
  page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(page.get_by_text('Power request cancelled:',exact=False)).to_be_visible();assert len(writes)==4
  page.reload();expect(on).to_be_enabled()
  assert page.evaluate('localStorage.length')==0 and page.evaluate('sessionStorage.length')==0
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  assert not errors,errors
  print('No-auth manual On/Off/cancel, immediate repeat, unknown no replay, stale recovery, polling race, mapping changes and mobile passed')
 finally:browser.close()
