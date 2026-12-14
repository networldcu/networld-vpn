from unittest.mock import patch
from test_panel import client, login, app
from app import releases

def release(v,**kw):
    n='networld-vpn-'+v+'.zip'
    return {'tag_name':'v'+v,'draft':False,'prerelease':('-beta.' in v or '-rc.' in v),'assets':[{'name':n+x} for x in ('','.sha256')]+[{'name':n.removesuffix('.zip')+x} for x in ('.bootstrap.sh','.security-report.zip','.signed.sha256','.signed.sha256.sig')],**kw}

def test_numeric_versions_and_channels():
    data=[release('0.5.0-beta.2'),release('0.5.0-beta.10'),release('0.5.0'),release('0.6.0-beta.1',draft=True)]
    assert releases.select_release(data[:2],'0.5.0-beta.1','beta')['version']=='0.5.0-beta.10'
    assert releases.select_release(data,'0.5.0-beta.1','stable')['version']=='0.5.0'
    assert releases.select_release(data[:2],'0.5.0-beta.1','stable') is None
    assert releases.select_release(data,'0.5.0','beta') is None

def test_ignore_incomplete_invalid_and_older():
    data=[release('0.6.0',assets=[]),release('0.4.0'),release('0.6.0-beta.1',prerelease=False),{'tag_name':'vbad'}]
    assert releases.select_release(data,'0.5.0-beta.1','beta') is None
    assert releases.version_key('v01.2.3') is None
    assert releases.version_key('v1.2.3;evil') is None

def test_update_page_auth_csrf_and_result(client):
    assert client.get('/updates').status_code==401
    t=login(client); assert client.get('/updates').status_code==200
    assert client.post('/updates',data={'csrf':'bad','channel':'beta'}).status_code==403
    assert client.post('/updates',data={'csrf':t,'channel':'invalid'}).status_code==400
    with patch.object(releases,'check',return_value={'version':'0.5.0-beta.2','url':'https://github.com/networldcu/networld-vpn/releases/tag/v0.5.0-beta.2','beta':True,'compatible':True}) as check:
        r=client.post('/updates',data={'csrf':t,'channel':'beta'}); assert 'Verificar e instalar desde consola' in r.text and 'sudo bash' not in r.text; check.assert_called_once_with(app.VERSION,'beta')
    with patch.object(releases,'check',side_effect=OSError):
        assert 'No se pudo consultar GitHub' in client.post('/updates',data={'csrf':t,'channel':'stable'}).text
    assert app.update_channel()=='stable'


def test_signature_asset_presence_not_proof():
    r=release("0.7.0-beta.14")
    assert releases.select_release([r],"0.7.0-beta.13","beta")
    for asset in r["assets"]:
        partial={**r,"assets":[x for x in r["assets"] if x!=asset]}
        assert releases.select_release([partial],"0.7.0-beta.13","beta") is None
