"""Offline identification. Run as root in the test container, or with unshare -Ur."""
from pathlib import Path
import ctypes
import os
import select
import re
import shutil
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    (root / 'bin').mkdir()
    (root / 'usr/bin').mkdir(parents=True)
    shutil.copy(sys.argv[1], root / 'bin/curl')

    system_path = '/usr/sbin:/usr/bin:/bin'
    chroot = shutil.which('chroot', path=system_path)

    def run(*args, path=system_path):
        return subprocess.run([chroot, folder, '/bin/curl', *args], capture_output=True,
                              text=True, timeout=5, env={'PATH': path, 'BURL_WHY': '1'})

    built = run('--built-with')
    tls = built.stdout.splitlines()[0].split(', with ')[1]
    assert tls.startswith('AWS-LC '), built
    version = run('--version')
    assert version.returncode == 0 and not version.stderr, version
    first, protocols, features = version.stdout.splitlines()
    assert re.fullmatch(r'/bin/curl \(burl build [0-9a-f]{12}, curl 8\.16\.0 compatibility\) ' + re.escape(tls), first), first
    assert protocols == 'Protocols: http https', protocols
    assert features == 'Features: GET HEAD HTTP/1.0 HTTP/1.1 HTTP/2 TLS/1.2 TLS/1.3', features

    # No original in the jail, so any open of this file is burl's. An invalid
    # port lets the control read the file without connecting to anything.
    data = root / 'data'
    data.write_text('a=b')
    libc = ctypes.CDLL(None)
    watch = libc.inotify_init1(os.O_NONBLOCK)
    assert watch >= 0
    try:
        assert libc.inotify_add_watch(watch, os.fsencode(data), 0x20) >= 0  # IN_OPEN
        url = 'http://127.0.0.1:bad/'
        query = ['--url-query', 'q=x']
        for option in ['-d', '--data', '--data-ascii', '--data-binary', '-H', '-w', '-d@data', '-H@data', '-w@data']:
            file_args = [option] if '@' in option else [option, '@data']
            for flags in [file_args + query, query + file_args]:
                result = run('-sSG', *flags, url)
                assert result.returncode == 127 and not select.select([watch], [], [], 0)[0], (flags, result)
        raw = ['--data-raw', '@data']
        for flags in [raw + query, query + raw, raw + query + ['-d', 'a=b'],
                      ['-d', '@data'] + raw + query, query + raw + ['--data-binary', '@data']]:
            result = run('-sSG', *flags, url)
            assert not select.select([watch], [], [], 0)[0], (flags, result)
        for value in ['@foo=bar', '@foo=bar&n=2']:
            pair = ['--data-raw', value]
            for flags in [['-d', '@data'] + pair + query, query + pair + ['--data-binary', '@data']]:
                result = run('-sSG', *flags, url)
                assert result.returncode == 127 and not select.select([watch], [], [], 0)[0], (flags, result)
        result = run('-sSG', '-d', '@data', '-A', '--url-query', url)
        assert result.returncode == 3 and os.read(watch, 4096), result
    finally:
        os.close(watch)

    for wrapper in (False, True):
        if wrapper:
            # A script with no curl identity must not be started for an identification request.
            original = root / 'usr/bin/curl'
            original.write_text('#!/bin/sh\nexit 86\n')
            original.chmod(0o755)
        for args in (['--version'], ['-V'], ['-q', '--version'], ['-sSV'], ['--version', '-s'],
                     ['--disable', '--silent', '--show-error', '-V'], ['--no-progress-meter', '-V']):
            result = run(*args)
            assert (result.returncode, result.stdout, result.stderr) == (0, version.stdout, ''), result
        for args in (['-o', '-V'], ['--', '--version'], ['-X', '--version'], ['-sVx']):
            result = run(*args)
            assert result.returncode and not result.stdout, result

    original = root / 'usr/bin/curl'
    # The fixed folders win even when PATH starts with another curl. A wrapper
    # leading back to burl must leave later, absolute PATH entries reachable.
    for entry in ('first', 'second'):
        (root / entry).mkdir()
        (root / entry / 'curl').write_text('#!/bin/sh\nexit 87\n')
    search = 'second::/first:/first:/bin:/second'
    assert run('--built-with', path=search).stdout.splitlines()[1].startswith('/usr/bin/curl ')
    original.write_text('#!/bin/sh\nexec /bin/curl "$@"\n')
    assert run('--built-with', path=search).stdout.splitlines()[1].startswith('/first/curl ')
    (root / 'first/curl').write_text('#!/bin/sh\nexec /bin/curl "$@"\n')
    assert run('--built-with', path=search).stdout.splitlines()[1].startswith('/second/curl ')
    assert 'leads back to burl' in run('--built-with', path='second::/first').stdout

    # Outside the jail, capture the exact argument boundaries and the unread request body.
    original.write_text("#!/bin/sh\nprintf '%s\\0' \"$@\"\ncat\nexit 86\n")
    headers = [x for i in range(128) for x in (b"-H", b"X-Field-%d: value" % i)]
    args = [b"-sS", b"-X", b"POST", *headers, b"-A", b"", b"-H", b"X-Raw: \xff", b"--data-binary", b"@-", b""]
    body = b"\x00\xffabc\n"
    result = subprocess.run([sys.argv[1], *args], input=body, capture_output=True, timeout=5,
                            env={"PATH": "/usr/bin:/bin", "BURL_ORIGINAL": str(original)})
    assert (result.returncode, result.stdout, result.stderr) == (86, b"\0".join(args) + b"\0" + body, b""), result

print('offline version and option boundaries passed')
