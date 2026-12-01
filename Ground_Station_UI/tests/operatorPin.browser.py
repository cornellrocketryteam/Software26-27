"""PIN unlock and relay UI acceptance against intercepted HTTP only."""
import json
from playwright.sync_api import sync_playwright,expect
BASE='http://127.0.0.1:4173';writes=[];unlocks=[];state={'on':True,'reject':False}
config={'schemaVersion':1,'fillStationWebSocketUrl':None,'grafanaUrl':'/grafana/','fieldMode':True,'map':{'tileUrl':'/tiles/{z}/{x}/{y}.png','tilesConfigured':False}}
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,channel='chrome')
 try:
  context=browser.new_context(viewport={'width':1280,'height':900})
  def route(r):
   req=r.request;assert req.url.startswith(BASE+'/'),'External request'
   if req.url.endswith('/station-config.json'):value=config
   elif req.url.endswith('/network-api/v1/operator/unlock'):
    assert req.method=='POST' and req.post_data_json=={}
    unlocks.append(req.headers.get('authorization'))
    if req.headers.get('authorization')!='Bearer 123456':r.fulfill(status=403,content_type='application/json',body='{}');return
    value={'authorized':True}
   elif req.url.endswith('/network-api/v1/devices'):
    d={'id':'shelly-plug-3','kind':'shelly','model':'Fixture','address':'192.168.1.114','connectedLoad':'heater2','state':'available','output':state['on'],'metrics':{'powerW':25 if state['on'] else 0},'stale':False,'lastSuccessUnixMs':1,'canSetOutput':True}
    value={'schemaVersion':1,'devices':[d],'powerWritesConfigured':True,'operatorAuthorizationRequired':True,'operatorPinConfigured':True}
   elif req.url.endswith('/network-api/v1/devices/shelly-plug-3/output'):
    assert req.method=='POST' and req.headers['authorization']=='Bearer 123456'
    writes.append(req.post_data_json)
    if state['reject']:r.fulfill(status=503,content_type='application/json',body='{"outcome":"unknown"}');return
    state['on']=req.post_data_json['on'];value={'requestedOutput':state['on'],'confirmed':True,'observed':{'state':'available','output':state['on'],'metrics':{'powerW':25 if state['on'] else 0}}}
   elif '-api/' in req.url:r.fulfill(status=503,body='unavailable');return
   else:r.continue_();return
   r.fulfill(content_type='application/json',body=json.dumps(value))
  context.route('**/*',route);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(BASE+'/network');off=page.get_by_role('button',name='Turn off',exact=True);expect(off).to_be_disabled()
  page.get_by_label('Operator PIN').fill('654321');page.get_by_role('button',name='Unlock controls',exact=True).click()
  expect(page.get_by_text('Incorrect operator code.',exact=False)).to_be_visible();expect(off).to_be_disabled();assert writes==[]
  page.get_by_label('Operator PIN').fill('123456');page.get_by_role('button',name='Unlock controls',exact=True).click();expect(off).to_be_enabled();assert writes==[]
  off.click();page.get_by_role('button',name='Cancel',exact=True).click();assert writes==[]
  off.click();page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(page.get_by_text('Relay reported Off.',exact=False)).to_be_visible();expect(page.get_by_text('Relay report: Off',exact=True)).to_be_visible();assert writes==[{'on':False}]
  on=page.get_by_role('button',name='Turn on',exact=True);expect(on).to_be_enabled();on.click();page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(page.get_by_text('Relay report: On',exact=True)).to_be_visible();assert writes==[{'on':False},{'on':True}]
  page.reload();expect(page.get_by_label('Operator PIN')).to_have_value('');expect(off).to_be_disabled()
  page.get_by_label('Operator PIN').fill('123456');page.get_by_role('button',name='Unlock controls',exact=True).click();expect(off).to_be_enabled()
  state['reject']=True;off.click();page.get_by_role('button',name='Confirm power request',exact=True).click()
  expect(page.get_by_text('Power outcome unknown.',exact=False)).to_be_visible();expect(page.get_by_label('Operator PIN')).to_have_value('');expect(off).to_be_disabled()
  page.wait_for_timeout(3300);assert len(writes)==3
  assert page.evaluate('localStorage.length')==0 and page.evaluate('sessionStorage.length')==0
  assert not errors,errors
  print('PIN wrong/correct unlock, no dispatch on unlock/cancel, confirmed Off/On, reload lock and unknown no replay passed')
 finally:browser.close()
