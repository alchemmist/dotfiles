import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'


def chunk(tag, data):
    return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))


def chunks(path):
    data = path.read_bytes()[8:]
    result = {}
    while data:
        length, tag = struct.unpack('>I4s', data[:8])
        payload = data[8:8 + length]
        if data[:12 + length] != chunk(tag, payload):
            raise ValueError('Bad PNG chunk')
        result[tag] = result.get(tag, b'') + payload
        data = data[12 + length:]
    return result


def pixels(image):
    w, h, depth, kind, _, _, _ = struct.unpack('>IIBBBBB', image[b'IHDR'])
    assert kind == 6
    stride = depth // 8 * 4
    length = stride * w + 1
    raw = zlib.decompress(image[b'IDAT'])
    assert len(raw) == h * length
    for pos in range(0, len(raw), length):
        row = bytearray(raw[pos + 1:pos + length])
        if raw[pos] == 1:  # PNG Sub
            for i in range(stride, len(row)):
                row[i] = (row[i] + row[i - stride]) & 255
        else:
            assert raw[pos] == 0
        yield bytes(row)


class ScreenshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.home = Path(tmp.name).resolve() / 'home with spaces'
        cls.home.mkdir()
        cls.env = {'HOME': str(cls.home), 'PATH': os.environ['PATH']}
        cls.binary = cls.home / 'renderer'
        if sys.platform == 'darwin':
            # Never start a capture and never access NSPasteboard in tests.
            result = subprocess.check_output(['/bin/bash', SCRIPTS / 'macoslike-screenshot.sh', '--prepare'],
                                             text=True, env=cls.env)
            cls.binary = Path(result.strip().removeprefix('Ready: '))
        else:
            subprocess.run(['cc', '-O3', SCRIPTS / 'screenshot-render.c', '-lpng', '-lm', '-o', cls.binary], check=True)

    def test_lossless_content_profile_and_retina_density(self):
        profile = Path('/System/Library/ColorSync/Profiles/Display P3.icc')
        color = chunk(b'iCCP', b'P3\0\0' + zlib.compress(profile.read_bytes())) if profile.exists() else chunk(b'sRGB', b'\0')
        for depth, kind in [(8, 2), (8, 6), (16, 2), (16, 6)]:
            with self.subTest(depth=depth, kind=kind):
                w, h = 200, 150
                n = depth // 8
                src, dst = self.home / 'input.png', self.home / 'out.png'
                alpha = b'\xff' * n
                rgb = [bytes((x * 19 + k) % 256 for k in range(n * 3)) for x in range(w)]
                row = b''.join(p + (alpha if kind == 6 else b'') for p in rgb)
                src.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, depth, kind, 0, 0, 0))
                                + color + chunk(b'pHYs', struct.pack('>IIB', 5669, 5669, 1))
                                + chunk(b'IDAT', zlib.compress((b'\0' + row) * h)) + chunk(b'IEND', b''))
                subprocess.run([self.binary, src, dst], check=True)
                image = chunks(dst)
                self.assertEqual(struct.unpack('>IIB', image[b'IHDR'][:9]), (w + 175, h + 175, depth))
                for tag in (b'pHYs', b'sRGB', b'iCCP'):
                    if tag in chunks(src):
                        self.assertIn(tag, image)
                        if tag == b'iCCP':
                            self.assertEqual(zlib.decompress(image[tag].split(b'\0\0', 1)[1]), profile.read_bytes())
                        else:
                            self.assertEqual(image[tag], chunks(src)[tag])
                rows = list(pixels(image))
                center = rows[87 + h // 2]
                self.assertEqual(center[87*4*n:(87+w)*4*n], b''.join(p + alpha for p in rgb))
                self.assertLess(rows[87][87*4*n + 3*n], 64)
                self.assertGreater(center[60*4*n + 3*n], 0)
                self.assertEqual(rows[0][:3*n], b'\0' * (3*n))

    def test_wait_for_complete_png_without_waiting_for_app_exit(self):
        path = self.home / 'progress.png'
        end = chunk(b'IEND', b'')
        path.write_bytes(b'\x89PNG\r\n\x1a\n' + end[:-1])
        with subprocess.Popen([self.binary, '--wait', path, str(os.getpid())]) as waiter:
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    waiter.wait(timeout=0.15)
                with path.open('ab') as stream:
                    stream.write(end[-1:])
                self.assertEqual(waiter.wait(timeout=2), 0)
            finally:
                if waiter.poll() is None:
                    waiter.terminate()

    def test_wait_stops_on_cancel(self):
        with subprocess.Popen(['/usr/bin/true']) as launcher:
            launcher.wait()
        result = subprocess.run([self.binary, '--wait', self.home / 'missing', str(launcher.pid)],
                                timeout=2, check=False)
        self.assertNotEqual(result.returncode, 0)

    def test_reject_broken_capture(self):
        src = self.home / 'invalid.png'
        src.write_bytes(b'not a png')
        self.assertNotEqual(subprocess.run([self.binary, src, self.home / 'bad.png'], capture_output=True,
                                           check=False).returncode, 0)

    def test_plain_and_collision_with_mock_clipboard(self):
        output = self.home / 'screenshots'
        output.mkdir()
        (output / 'same.png').write_bytes(b'earlier')
        raw = self.home / 'raw.png'
        raw.write_bytes(b'original PNG bytes')
        # Substitute both the helper and AppleScript before running any shell code.
        text = (SCRIPTS / 'screenshot-render.sh').read_text().replace('/usr/bin/osascript', '/usr/bin/false')
        script = text + '''
set -eu
PLAIN=1
OUT_DIR="$HOME/screenshots"
TMP_DIR="$HOME"
RENDERER=mock
mock() { [[ $1 == --copy ]] && cp "$2" "$HOME/mock-copy"; }
finish_shot "$HOME/raw.png" "$OUT_DIR/same.png"
'''
        subprocess.run(['/bin/bash', '-c', script], env=self.env, check=True)
        self.assertEqual((output / 'same.png').read_bytes(), b'earlier')
        self.assertEqual((self.home / 'mock-copy').read_bytes(), b'original PNG bytes')
        self.assertEqual(len(list(output.glob('*.png'))), 2)
