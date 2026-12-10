"""Obtain only the frozen public Blender Linux archive; validate cache and all mirrors."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

NAME = 'blender-5.2.5-linux-x64.tar.xz'
SHA = '6a93f1316ea794dec3027129fbc05f48b368184be25a8f993dd0301a6020a204'
# Enabled public mirrors from https://projects.blender.org/infrastructure/mirror/wiki
ROOTS = ('https://ftp.halifax.rwth-aachen.de/blender',
         'https://mirror.dotsrc.org/blender',
         'https://download.blender.org')
URLS = tuple(f'{root}/release/Blender5.2/{NAME}' for root in ROOTS)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(path, expected):
    if path.is_symlink() or not path.is_file() or digest(path) != expected:
        raise RuntimeError('ARCHIVE_INTEGRITY_RED')


def download(url, path):
    p = subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location',
                        '--proto', '=https', '--proto-redir', '=https', '--max-redirs', '4',
                        '--connect-timeout', '15', '--max-time', '150', '-o', str(path), url],
                       check=False, timeout=160)
    if p.returncode:
        raise RuntimeError(f'curl_exit_{p.returncode}')


def acquire(path, expected, urls, fetch):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() or path.is_symlink():
        verify(path, expected)
        return {'source': 'verified_cache', 'sha256': expected, 'attempts': []}
    attempts = []
    for url in urls:
        with tempfile.TemporaryDirectory(prefix='.blender-download-', dir=path.parent) as tmp:
            candidate = Path(tmp) / 'archive'
            try:
                fetch(url, candidate)
                verify(candidate, expected)
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                attempts.append({'url': url, 'result': str(exc)})
                print('ARCHIVE_ATTEMPT_RED ' + json.dumps(attempts[-1]), flush=True)
                continue
            candidate.replace(path)
            verify(path, expected)
            attempts.append({'url': url, 'result': 'verified'})
            return {'source': url, 'sha256': expected, 'attempts': attempts}
    raise RuntimeError('ARCHIVE_ACQUISITION_BLOCKED')


class Controls(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'cache' / NAME
        self.good = b'public synthetic archive control'
        self.sha = hashlib.sha256(self.good).hexdigest()
        self.calls = []

    def fetch(self, url, target):
        self.calls.append(url)
        if url == '403':
            raise RuntimeError('simulated HTTP403')
        if url == 'empty':
            return
        target.write_bytes(self.good if url == 'good' else b'corrupt')

    def test_fallback(self):
        result = acquire(self.path, self.sha, ['403', 'bad', 'empty', 'good'], self.fetch)
        self.assertEqual(self.calls, ['403', 'bad', 'empty', 'good'])
        self.assertEqual(result['source'], 'good')
        self.assertEqual(self.path.read_bytes(), self.good)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_cache(self):
        acquire(self.path, self.sha, ['good'], self.fetch)
        self.calls.clear()
        self.assertEqual(acquire(self.path, self.sha, ['403'], self.fetch)['source'], 'verified_cache')
        self.assertEqual(self.calls, [])

    def test_corrupt_cache(self):
        self.path.parent.mkdir()
        self.path.write_bytes(b'corrupt')
        with self.assertRaisesRegex(RuntimeError, 'ARCHIVE_INTEGRITY_RED'):
            acquire(self.path, self.sha, ['good'], self.fetch)
        self.assertEqual(self.calls, [])

    def test_all_failed(self):
        with self.assertRaisesRegex(RuntimeError, 'ARCHIVE_ACQUISITION_BLOCKED'):
            acquire(self.path, self.sha, ['403', 'bad', 'empty'], self.fetch)
        self.assertFalse(self.path.exists())
        self.assertEqual(list(self.path.parent.iterdir()), [])

    def test_symlink(self):
        target = Path(self.tmp.name) / 'good'
        target.write_bytes(self.good)
        self.path.parent.mkdir()
        self.path.symlink_to(target)
        with self.assertRaisesRegex(RuntimeError, 'ARCHIVE_INTEGRITY_RED'):
            acquire(self.path, self.sha, ['good'], self.fetch)
        self.assertEqual(self.calls, [])


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'test':
        unittest.main(argv=[sys.argv[0]], verbosity=2)
    elif mode in ('acquire', 'verify') and len(sys.argv) == 3:
        path = Path(sys.argv[2])
        if path.name != NAME:
            raise RuntimeError('unexpected archive name')
        if mode == 'verify':
            verify(path, SHA)
            print('ARCHIVE_VERIFIED ' + SHA)
        else:
            print('ARCHIVE_RECEIPT ' + json.dumps(acquire(path, SHA, URLS, download)))
    else:
        raise RuntimeError('expected test, acquire, or verify')
