"""Strict SSH helper: stderr captured, pipefail, non-zero exit raises, host key pinned. Never prints credentials."""
import hashlib
import re
from concurrent.futures import ThreadPoolExecutor
import pathlib
import shlex

import paramiko

ENV = pathlib.Path('C:/Users/PC/Projects/amazon-dropship-scoring/.env.local')
PIN = pathlib.Path(__file__).with_name('hostkey.pin')   # gitignored; first use pins the key
HOME = '/home/u589424892'
SITES = {'envision': 'domains/xtreme-sols.com/public_html', 'shop': 'domains/shop.exsel.ai/public_html'}
SITE_URL = {'envision': 'https://envision-connect.com', 'shop': 'https://exsel.shop'}


class Fail(RuntimeError):
    pass


def env():
    out = {}
    for line in ENV.read_text(encoding='utf-8').splitlines():
        if '=' in line and not line.lstrip().startswith('#'):
            k, v = line.split('=', 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


class _Pin(paramiko.MissingHostKeyPolicy):
    def missing_host_key(self, client, hostname, key):
        fp = hashlib.sha256(key.asbytes()).hexdigest()
        if PIN.exists():
            if PIN.read_text().strip() != fp:
                raise Fail('SSH host key changed: refusing to connect')
        else:
            PIN.write_text(fp)   # first use pins; later runs must match


def client():
    e = env()
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(_Pin())
    c.connect(e['WP_SSH_HOST_TRADE'], port=int(e['WP_SSH_PORT_TRADE']), username=e['WP_SSH_USER_TRADE'],
              password=e['WP_SSH_PASSWORD_TRADE'], timeout=30, allow_agent=False, look_for_keys=False)
    return c


def run(c, cmd, timeout=900, check=True):
    """Returns (code, stdout, stderr); raises Fail on non-zero when check. Pipelines fail if any stage fails."""
    _, o, e = c.exec_command('bash -o pipefail -c ' + shlex.quote(cmd), timeout=timeout)
    with ThreadPoolExecutor(max_workers=2) as ex:                  # drain both streams at once: a large stderr cannot stall stdout
        fo, fe = ex.submit(o.read), ex.submit(e.read)
        out = fo.result().decode('utf-8', 'replace').strip()
        err = fe.result().decode('utf-8', 'replace').strip()
    code = o.channel.recv_exit_status()
    if check and code != 0:
        raise Fail(redact(f'exit {code}: {cmd[:90]!r} :: {(err or out)[:300]}'))
    return code, out, err


def redact(text):
    """Failure messages are recorded in logs and receipts: strip logins, passwords, tokens and email addresses."""
    text = re.sub(r"(-u\s+\S+|--user\s+\S+|password[=:]\s*\S+|passwd\s+\S+|token[=:]\s*\S+|api[_-]?key[=:]\s*\S+)", '<redacted>', text, flags=re.I)
    return re.sub(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', '<email>', text)


def put(c, data, remote, mode=0o600):
    s = c.open_sftp()
    f = s.open(remote, 'wb')
    f.write(data)
    f.close()
    s.chmod(remote, mode)
    s.close()


def wp(root, cmd):
    return f'cd {HOME}/{root} && wp --skip-plugins --skip-themes {cmd}'


def db_conf(c, root):
    return {k: run(c, wp(root, f'config get {k}'))[1] for k in ('DB_NAME', 'DB_USER', 'DB_PASSWORD', 'DB_HOST')}


class DbOpt:
    """A 600 option file for the mysql client, removed on exit."""
    def __init__(self, c, root, name):
        self.c, self.name, self.path = c, name, f'{HOME}/.{name}.cnf'
        self.cr = db_conf(c, root)

    def __enter__(self):
        put(self.c, f"[client]\nuser={self.cr['DB_USER']}\npassword={self.cr['DB_PASSWORD']}\nhost={self.cr['DB_HOST']}\n".encode(), self.path, 0o600)
        return self

    def __exit__(self, *a):
        run(self.c, f'rm -f {self.path}', check=False)

    @property
    def db(self):
        return self.cr['DB_NAME']

    def mysql(self, args, timeout=900):
        return run(self.c, f'mysql --defaults-extra-file={self.path} {args}', timeout)

    def q(self, sql, timeout=900):
        return run(self.c, f'mysql --defaults-extra-file={self.path} -N -B {self.db} -e ' + shlex.quote(sql), timeout)[1]

    def file(self, sql_text, remote_name, timeout=3000):
        remote = f'{HOME}/{remote_name}'
        put(self.c, sql_text.encode('utf-8'), remote, 0o600)
        try:
            return run(self.c, f'mysql --defaults-extra-file={self.path} -N -B {self.db} < {remote}', timeout)
        finally:
            run(self.c, f'rm -f {remote}', check=False)
