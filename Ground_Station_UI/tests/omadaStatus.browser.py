import json
from playwright.sync_api import sync_playwright,expect
expect.set_options(timeout=12000)
BASE='http://127.0.0.1:4173'
CONFIG={'schemaVersion':1,'fillStationWebSocketUrl':None,'grafanaUrl':'/grafana/','fieldMode':True,'map':{'tileUrl':'/tiles/{z}/{x}/{y}.png','tilesConfigured':False}}
SNMP={'protocol':'snmp-v2c-get','identityAuthenticated':False,'physicalPortMappingVerified':False,'powerWritesEnabled':False,'sampleState':'current','description':'Fixture switch','objectId':None,'managementUptimeSeconds':0,'interfaceCount':5,'interfaces':[{'ifIndex':7,'description':'Fixture interface','operStatus':1,'highSpeedMbps':1000}]}
SWITCH={'id':'fill-poe-1','kind':'omada-switch','model':'Fixture ES205GP','address':'192.168.1.107','state':'available','output':None,'metrics':{'managementUptimeSeconds':0},'stale':False,'lastSuccessUnixMs':1,'canSetOutput':False,'snmp':SNMP,'ports':[{'port':1,'connectedDevice':'fillcam0','poeCapable':True,'connectivityCritical':False,'powerControlEnabled':False}]}
PLUG={'id':'plug','kind':'shelly','model':'Fixture plug','address':'192.168.1.120','connectedLoad':'Fixture lamp','state':'available','output':False,'metrics':{},'stale':False,'lastSuccessUnixMs':1,'canSetOutput':True}
mode={'value':'current'}
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,channel='chrome')
 try:
  context=browser.new_context(viewport={'width':1440,'height':1000})
  def route(r):
   req=r.request;assert req.url.startswith(BASE+'/');assert req.method=='GET'
   if req.url.endswith('/station-config.json'):value=CONFIG
   elif req.url.endswith('/network-api/v1/devices'):
    row=json.loads(json.dumps(SWITCH))
    if mode['value']!='current':
     row.update(stale=True,metrics={});row['snmp'].update(sampleState=mode['value'],description=None,managementUptimeSeconds=None,interfaceCount=None)
     row['snmp']['interfaces'][0].update(description=None,operStatus=None,highSpeedMbps=None)
     if mode['value']=='unavailable':row['state']='unavailable'
    value={'schemaVersion':1,'devices':[row,PLUG],'powerWritesConfigured':True,'operatorAuthorizationRequired':True}
   elif '/network-api/' in req.url or '/ecoflow-api/' in req.url or '/starlink-api/' in req.url:r.fulfill(status=503,body='unavailable');return
   else:r.continue_();return
   r.fulfill(content_type='application/json',body=json.dumps(value))
  context.route('**/*',route);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(BASE+'/network');card=page.get_by_role('region',name='fill-poe-1',exact=True)
  expect(card.get_by_text('Management uptime: 0 s',exact=True)).to_be_visible()
  expect(card.get_by_text('1000 Mbps',exact=True)).to_be_visible()
  expect(card.get_by_text('SNMP interfaces · indexes are not verified physical ports',exact=True)).to_be_visible()
  assert card.get_by_role('button').count()==0
  page.get_by_label('Operator token (this page only)').fill('fixture-operator-token-at-least-24')
  on=page.get_by_role('button',name='Turn on',exact=True);expect(on).to_be_enabled()
  for state in ['stale','unavailable']:
   mode['value']=state;expect(card.get_by_text('Management uptime: Unavailable',exact=True)).to_be_visible()
   expect(card.get_by_text('1000 Mbps',exact=True)).not_to_be_visible();expect(on).to_be_enabled()
  mode['value']='current';expect(card.get_by_text('1000 Mbps',exact=True)).to_be_visible()
  page.screenshot(path='/private/tmp/crt-omada-desktop.png',full_page=True)
  page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
  assert not errors,errors
  print('Omada mocked readings, stale/failure/recovery, no power controls and mobile passed')
 finally:browser.close()
