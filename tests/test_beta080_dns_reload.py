"""Regression: FTL persists hosts before the live resolver applies them."""
import importlib.util
from pathlib import Path
import subprocess
from unittest.mock import Mock
import pytest

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = 'dns.example.org'
ADDRESS = '10.66.66.1'
OLD = ['10.20.0.2 other.example.org']
NEW = OLD + [f'{ADDRESS} {DOMAIN}']


def fixture(monkeypatch, already=False, wrong=False, fail_reload=False):
    spec = importlib.util.spec_from_file_location('dns_reload', ROOT/'scripts/pihole-local-dns.py')
    dns = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dns)
    state = {'hosts': list(NEW if already else OLD), 'live': list(OLD)}
    events = []
    def read():
        return {'dns': {'hosts': list(state['hosts'])}}
    def write(hosts):
        events.append(('write', list(hosts)))
        state['hosts'] = list(hosts)
    def execute(*args):
        events.append(args)
        if args == ('pihole', 'reloaddns'):
            if fail_reload and events.count(args) == 1:
                raise subprocess.CalledProcessError(1, args)
            state['live'] = list(state['hosts'])
            return ''
        assert args[0] == 'dig'
        return ADDRESS+'\n' if NEW[-1] in state['live'] and not wrong else '195.26.248.189\n'
    monkeypatch.setattr(dns, 'read_config', read)
    monkeypatch.setattr(dns, 'set_hosts', write)
    monkeypatch.setattr(dns, 'exec_pihole', execute)
    monkeypatch.setattr(dns.time, 'sleep', Mock())
    return dns, state, events


def test_new_record_reloaded_before_query(monkeypatch):
    dns, state, events = fixture(monkeypatch)
    dns.configure(DOMAIN, ADDRESS)
    assert events[:2] == [('write', NEW), ('pihole', 'reloaddns')]
    assert events[2][0] == 'dig'
    assert state['hosts'] == state['live'] == NEW


def test_existing_record_with_stale_cache(monkeypatch):
    dns, state, events = fixture(monkeypatch, already=True)
    dns.configure(DOMAIN, ADDRESS)
    assert events[0] == ('pihole', 'reloaddns')
    assert not any(e[0] == 'write' for e in events)
    assert state['hosts'] == state['live'] == NEW


def test_failed_resolution_restores_and_reloads(monkeypatch):
    dns, state, events = fixture(monkeypatch, wrong=True)
    with pytest.raises(ValueError, match='Local DNS resolution not confirmed'):
        dns.configure(DOMAIN, ADDRESS)
    assert events[-2:] == [('write', OLD), ('pihole', 'reloaddns')]
    assert state['hosts'] == state['live'] == OLD


def test_failed_reload_restores_and_reloads(monkeypatch):
    dns, state, events = fixture(monkeypatch, fail_reload=True)
    with pytest.raises(subprocess.CalledProcessError):
        dns.configure(DOMAIN, ADDRESS)
    assert events == [('write', NEW), ('pihole', 'reloaddns'), ('write', OLD), ('pihole', 'reloaddns')]
    assert state['hosts'] == state['live'] == OLD
