"""Offline identification. Run as root in the test container, or with unshare -Ur."""
from pathlib import Path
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

    def run(*args):
        return subprocess.run(['chroot', folder, '/bin/curl', *args], capture_output=True,
                              text=True, timeout=5, env={'PATH': '/usr/sbin:/usr/bin:/bin', 'BURL_WHY': '1'})

    built = run('--built-with')
    tls = built.stdout.splitlines()[0].split(', with ')[1]
    assert tls.startswith('AWS-LC '), built
    version = run('--version')
    assert version.returncode == 0 and not version.stderr, version
    first, protocols, features = version.stdout.splitlines()
    assert re.fullmatch(r'/bin/curl \(burl build [0-9a-f]{12}, curl 8\.16\.0 compatibility\) ' + re.escape(tls), first), first
    assert protocols == 'Protocols: http https', protocols
    assert features == 'Features: GET HEAD HTTP/1.0 HTTP/1.1 HTTP/2 TLS/1.2 TLS/1.3', features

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
print('offline version and option boundaries passed')
