"""Regression tests for beta.12; no network or real credentials."""
import json
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from test_panel import client, login, token, app, m
from test_beta072 import create

ROOT=Path(__file__).resolve().parents[1]

def test_full_tunnel_ipv6_default_optout_and_split(client):
    t=login(client)
    _,p=create(client,t,name='Full',routes='0.0.0.0/0')
    pid=p['id']; assert p['ipv6_protect']==1
    assert 'AllowedIPs = 0.0.0.0/0, ::/0\n' in client.get(f'/peers/{pid}/download').text
    data=dict(csrf=t,id=pid,name=p['name'],description='',ip=p['ip'],routes='0.0.0.0/0',dns='1.1.1.1',keepalive='25',ipv6_protect='0')
    assert client.post('/peers/save',data=data).status_code==200
    assert 'AllowedIPs = 0.0.0.0/0\n' in client.get(f'/peers/{pid}/download').text
    client.post('/peers/save',data={**data,'ipv6_protect':'invalid'})
    with m.db() as c: assert c.execute('SELECT ipv6_protect FROM peers WHERE id=?',(pid,)).fetchone()[0]==0
    _,s=create(client,t,name='Split',routes='10.20.0.0/24')
    assert '::/0' not in client.get(f'/peers/{s["id"]}/download').text

def test_rotation_revokes_portal_and_delivery_and_preserves_identity(client,monkeypatch):
    t=login(client); _,p=create(client,t); pid=p['id']
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');monkeypatch.setenv('NWV_PIHOLE_HTTPS_DOMAIN','dns.example.org')
    with m.db() as c:
        old=app.portal.recover(c,pid)
        sid,_=app.portal.login(c,old,origin='192.0.2.10')
        c.execute("INSERT OR REPLACE INTO settings VALUES('pihole_admin_keys',?)",(json.dumps([p['public']]),))
        c.execute('INSERT INTO delivery_links VALUES(?,?,?,?)',('fixture',pid,9999999999,'fixture'))
        c.execute('UPDATE peers SET category=?,expires=? WHERE id=?',('fixture',9999999999,pid))
    try:
        client.post(f'/peers/{pid}/action',data={'csrf':t,'action':'rotate','confirm':'yes'})
        with m.db() as c:
            q=c.execute('SELECT * FROM peers WHERE id=?',(pid,)).fetchone(); new=app.portal.recover(c,pid)
            assert q['public']!=p['public'] and q['ip']==p['ip'] and q['category']=='fixture' and q['expires']==9999999999
            assert new and new!=old and app.portal.current(c,sid) is None
            assert m.pihole_admin_keys(c)=={q['public']}
            assert c.execute('SELECT count(*) FROM delivery_links WHERE pid=?',(pid,)).fetchone()[0]==0
            assert c.execute('SELECT count(*) FROM peer_history WHERE peer_id=?',(pid,)).fetchone()[0]==2
        with m.db() as c: assert app.portal.login(c,old,origin='192.0.2.11')==('invalid',None)
        with m.db() as c: assert app.portal.login(c,new,origin='192.0.2.11')[1]==pid
        client.post(f'/peers/{pid}/portal',data={'csrf':t,'action':'revoke','confirm':'yes'})
        client.post(f'/peers/{pid}/action',data={'csrf':t,'action':'rotate','confirm':'yes'})
        with m.db() as c: assert not app.portal.enabled(c,pid)
    finally:
        with m.db() as c: c.execute("DELETE FROM settings WHERE key='pihole_admin_keys'")

def test_export_portal_key_explicit_opt_in(client):
    t=login(client); _,p=create(client,t);pid=p['id']
    with m.db() as c:
        c.execute("DELETE FROM settings WHERE key='conf_portal'");key=app.portal.recover(c,pid)
    try:
        assert key not in client.get(f'/peers/{pid}/download').text
        with patch.object(app.qrcode,'make',wraps=app.qrcode.make) as make:
            assert client.get(f'/peers/{pid}/qr').status_code==200
            assert key not in make.call_args.args[0]
        with m.db() as c: c.execute("INSERT INTO settings VALUES('conf_portal','1')")
        assert '# Portal key: '+key in client.get(f'/peers/{pid}/download').text
    finally:
        with m.db() as c: c.execute("DELETE FROM settings WHERE key='conf_portal'")

def test_portal_proxy_order_and_archive_reference():
    for f in ('Caddyfile','Caddyfile.local','Caddyfile.manual','Caddyfile.custom'):
        s=(ROOT/f).read_text()
        assert '@portal_only path /portal /portal/*' in s
        assert s.index('route {')<s.index('handle @portal {')<s.index('handle @portal_only {')<s.index('handle @allowed {')
        assert 'respond "Forbidden" 403' in s[s.index('handle @portal_only {'):s.index('handle @allowed {')]
    for f in ('scripts/backup.sh','scripts/restore.sh','scripts/rollback.sh','upgrade.sh'):
        s=(ROOT/f).read_text(); assert 'alpine:3.22' not in s and 'nwv_archive_prepare' in s and '"$NWV_ARCHIVE_IMAGE"' in s
    helper=(ROOT/'scripts/archive-helper.sh').read_text()
    for s in ('--pull never','--network none','--read-only','--cap-drop ALL','{{.Image}}','--security-opt no-new-privileges'): assert s in helper


def test_archive_helper_rejects_ambiguous_or_unavailable_image(tmp_path):
    import os, subprocess
    script=r'''
source "$HELPER"
docker() {
    case "$1:$2" in
        compose:ps) printf '%s\n' "$CID" ;;
        inspect:--format) printf '%s\n' "$IMG" ;;
        image:inspect) [[ "$FAIL" != image ]] ;;
        run:--rm) [[ "$FAIL" != tools ]] || return 1; printf '%s\n' "$*" ;;
        *) return 1 ;;
    esac
}
nwv_archive_prepare && printf 'prepared:%s\n' "$NWV_ARCHIVE_IMAGE"
'''
    good='sha256:'+'a'*64
    for cid,img,fail,ok in [('b'*12,good,'',True),('',good,'',False),('b'*12+'\n'+'c'*12,good,'',False),('b'*12,'latest','',False),('b'*12,good,'image',False),('b'*12,good,'tools',False)]:
        r=subprocess.run(['bash','-c',script],env={**os.environ,'HELPER':str(ROOT/'scripts/archive-helper.sh'),'CID':cid,'IMG':img,'FAIL':fail},capture_output=True,text=True,timeout=10)
        assert (r.returncode==0)==ok,r.stdout+r.stderr
        if ok: assert '--pull never --network none --read-only' in r.stdout and 'prepared:'+good in r.stdout
