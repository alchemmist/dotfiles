"""Render using local Chrome/WebCodecs; mux without transcoding."""
import argparse
import functools
import os
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

WEB = Path(__file__).resolve().parent / 'web'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    output = parser.parse_args().output.resolve()
    if output.exists():
        parser.error('Output exists; choose a new filename.')
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / 'eye.h264'
        class Handler(SimpleHTTPRequestHandler):
            def do_POST(self):
                if self.headers.get('Origin') != origin:
                    return self.send_error(403)
                data = self.rfile.read(int(self.headers.get('Content-Length', 0)))
                if self.path == '/chunk':
                    with raw.open('ab') as stream:
                        stream.write(data)
                elif self.path in ('/done', '/error'):
                    self.server.result = (self.path, data.decode())
                else:
                    return self.send_error(404)
                self.send_response(200)
                self.end_headers()
        with HTTPServer(('127.0.0.1', 0), functools.partial(Handler, directory=str(WEB))) as server:
            origin = f'http://127.0.0.1:{server.server_port}'
            server.timeout = 2
            chrome = subprocess.Popen([os.environ.get('CHROME', CHROME), '--headless=new',
                '--disable-background-timer-throttling', f'--user-data-dir={tmp}/chrome', origin])
            try:
                deadline = time.monotonic() + 1800
                while not hasattr(server, 'result'):
                    if chrome.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError('Chrome exited or render timed out')
                    server.handle_request()
                route, result = server.result
                if route == '/error':
                    raise RuntimeError(result)
            finally:
                chrome.terminate()
                chrome.wait()
        subprocess.run([ffmpeg, '-n', '-r', str(int(result)), '-i', str(raw), '-c', 'copy',
                        '-movflags', '+faststart', str(output)], check=True)


if __name__ == '__main__':
    main()
