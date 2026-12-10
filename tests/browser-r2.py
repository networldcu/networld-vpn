"""Headless browser rendering of the real portal template with synthetic data."""
from pathlib import Path
import os
import time
from unittest.mock import patch
from fastapi.testclient import TestClient
from test_panel import client, login, token, app
from test_portal064 import add_peer, issue
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]

def test_mobile_portal_browser(client):
    t=login(client); peer=add_peer(client,t,'Browser fixture'); key=issue(client,t,peer)
    def fake(op,**kw):
        if op=='history': return {'totals':[[peer['public'],111,222]],'selected':[],'days':[],'last_sample':int(time.time())}
        if op=='peer_view': return {'quota':{'used_down':42*1024**3,'used_up':8*1024**3,'down':0,'up':0,'total':100*1024**3,'bonuses':{'total':10*1024**3},'next':int(time.time())+86400,'zone':'UTC','blocked':False},'activity':[int(time.time())-i*60 for i in range(45)],'events':[[peer['id'],int(time.time())-i*60,'renew',1,2] for i in range(45)],'sample':int(time.time())}
        return {'public':'test-public','peers':{}}
    with patch.object(app,'call',side_effect=fake):
        c=TestClient(app.app,base_url='https://vpn.example.org'); response=c.post('/portal/login',data={'csrf':token(c.get('/portal')),'key':key})
        views={section:c.get('/portal?section='+section+'&page=2').text for section in ('usage','activity','renewals','events')}
    assert response.status_code==200
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(headless=True,executable_path=os.getenv("NWV_TEST_CHROMIUM") or None)
        try:
            page=browser.new_page(viewport={'width':390,'height':844})
            page.set_content(response.text,wait_until='domcontentloaded');page.add_style_tag(content=(ROOT/'panel/static/style.css').read_text())
            assert page.locator('.portal-tabs a').count()==5
            assert page.locator('#portal-quota').is_visible()
            assert page.locator('.portal-record').count()==0
            assert page.locator('a[href="/portal?section=renewals"]').is_visible()
            for section,html in views.items():
                page.set_content(html,wait_until='domcontentloaded'); page.add_style_tag(content=(ROOT/'panel/static/style.css').read_text())
                assert page.locator('.portal-tabs a[aria-current=page]').get_attribute('href')=='/portal?section='+section
                if section=='usage': assert page.locator('progress').count()==1
                if section!='usage':
                    assert page.locator('.portal-record').count()==20
                    assert page.locator('#portal-quota').count()==0
                    assert page.locator('a[rel=next]').get_attribute('href').endswith('page=3')
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2')
            page.set_viewport_size({'width':1440,'height':900});page.set_content(response.text,wait_until='domcontentloaded');page.add_style_tag(content=(ROOT/'panel/static/style.css').read_text())
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2')
            assert page.locator('#portal-usage').bounding_box()['x'] > page.locator('#portal-quota').bounding_box()['x']
        finally: browser.close()

def test_password_form_browser(client,monkeypatch):
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');login(client)
    with patch.object(app,'pihole_control_ready',return_value=True),patch.object(app,'call',return_value={'udp':True,'tcp':True}):
        html=client.get('/services/pihole').text
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(headless=True,executable_path=os.getenv('NWV_TEST_CHROMIUM') or None)
        try:
            page=browser.new_page(viewport={'width':1280,'height':800});page.set_content(html,wait_until='domcontentloaded');page.add_style_tag(content=(ROOT/'panel/static/style.css').read_text());page.add_script_tag(content=(ROOT/'panel/static/pihole-password.js').read_text())
            form=page.locator('#pihole-password-form');a=form.locator('input[name=new]');b=form.locator('input[name=repeat]')
            a.fill('Test@#123456');b.fill('mismatch1234');assert not b.evaluate('(el)=>el.validity.valid')
            b.fill('Test@#123456');assert a.evaluate('(el)=>el.validity.valid') and b.evaluate('(el)=>el.validity.valid')
            page.locator('#pihole-password-show').click();assert a.get_attribute('type')=='text'
            page.locator('#pihole-password-generate').click();assert a.input_value()==b.input_value() and len(a.input_value())==24
        finally:browser.close()


def test_certificate_polling_preserves_password_and_updates_status(client,monkeypatch):
    from test_certificate_manual import JOB, VALUE, DOMAIN
    monkeypatch.setenv('TLS_PROXY','local');login(client)
    now=int(time.time());state={'phase':'waiting','job':JOB,'updated':now,'name':'_acme-challenge.'+DOMAIN,'value':VALUE,'expires':now+900}
    with patch.object(app,'certificate_control_ready',return_value=True),patch.object(app,'certificate_status',return_value=state),patch.object(app.monitor,'certificate',return_value={'ok':False}):
        html=client.get('/server').text
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(headless=True,executable_path=os.getenv('NWV_TEST_CHROMIUM') or None)
        try:
            page=browser.new_page(viewport={'width':390,'height':844})
            page.set_content(html,wait_until='domcontentloaded')
            page.add_style_tag(content=(ROOT/'panel/static/style.css').read_text())
            page.evaluate("""state=>{window.testState=state;window.fetch=async()=>({ok:true,json:async()=>({...window.testState,now:Math.floor(Date.now()/1000)})});}""",{'phase':'waiting','job':JOB,'expires':now+900,'ready':True})
            page.add_script_tag(content=(ROOT/'panel/static/certificate-live.js').read_text())
            page.wait_for_function("document.getElementById('certificate-countdown').textContent.includes(':')")
            password=page.locator('form[action="/server/certificate"] input[name="current"]');password.fill('example-test-password')
            page.evaluate("window.testState.phase='success'")
            page.wait_for_function("document.getElementById('certificate-live-notice').textContent.length > 0",timeout=10000)
            assert password.input_value()=='example-test-password' and page.locator('#certificate-live').get_attribute('data-phase')=='waiting'
            assert page.locator('a[href="/server"]').filter(has_text='Actualizar estado').is_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 2')
        finally:browser.close()
