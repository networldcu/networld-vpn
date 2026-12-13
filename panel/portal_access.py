"""Application-layer portal policy, independent of administrator access."""
import ipaddress
import rate_limit

KEY = 'portal_access_cidrs'


def normalize(mode, raw):
    if mode == 'public':
        return ''
    if mode != 'restricted' or len(raw) > 4096:
        raise ValueError('Invalid portal policy')
    tokens = raw.replace(',', ' ').split()
    if not 1 <= len(tokens) <= 64:
        raise ValueError('Specify 1–64 CIDRs')
    networks = []
    for token in tokens:
        if '%' in token or '/' not in token:
            raise ValueError('CIDR required')
        net = ipaddress.ip_network(token, strict=True)
        if net.prefixlen == 0 or (net.version == 6 and net.network_address.ipv4_mapped):
            raise ValueError('Use public mode for unrestricted access; use IPv4 CIDRs for IPv4')
        networks.append(str(net))
    return ' '.join(dict.fromkeys(networks))


def read(c):
    row = c.execute('SELECT value FROM settings WHERE key=?', (KEY,)).fetchone()
    return row[0] if row else ''


def save(c, value):
    c.execute('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value', (KEY, value))


def allowed(req, value):
    if not value:
        return True
    peer = rate_limit.client_address(req, verified=True)
    if peer is None:
        return False
    try:
        return any(peer in ipaddress.ip_network(net) for net in value.split())
    except ValueError:
        return False
