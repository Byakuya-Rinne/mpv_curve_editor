"""MPV Curve Editor — HTTP → Named Pipe IPC bridge
Starts an HTTP server on port 18920, serves the HTML editor,
and forwards curve commands to mpv via \\\\.\\pipe\\mpvserver.
Pure stdlib — no external dependencies."""

import http.server
import json
import os
import socket
import sys
import ctypes
from ctypes import wintypes

PIPE_NAME = r'\\.\pipe\mpvserver'
PORT = 18920
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Windows API constants
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value

kernel32 = ctypes.windll.kernel32

def send_to_mpv(command):
    """Send a command string to mpv via named pipe (pure ctypes)."""
    try:
        handle = kernel32.CreateFileW(
            PIPE_NAME,
            GENERIC_WRITE,
            0, None,
            OPEN_EXISTING,
            0, None
        )
        if handle == INVALID_HANDLE_VALUE:
            print(f'[IPC] Cannot connect to pipe — mpv not running?', file=sys.stderr)
            return False

        payload = (command + '\n').encode('utf-8')
        written = wintypes.DWORD(0)
        buf = ctypes.create_string_buffer(payload, len(payload))
        ok = kernel32.WriteFile(
            handle,
            buf,
            len(payload),
            ctypes.byref(written),
            None
        )
        kernel32.CloseHandle(handle)
        return bool(ok)
    except Exception as e:
        print(f'[IPC Error] {e}', file=sys.stderr)
        return False


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=SCRIPT_DIR, **kwargs)

    def log_message(self, fmt, *args):
        print(f'[HTTP] {args[0]}')

    def do_POST(self):
        if self.path == '/api/send':
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length)
            data = json.loads(body)
            ok = send_to_mpv(data.get('command', ''))
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({'ok': ok}).encode())
        elif self.path == '/api/presets':
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length)
            data = json.loads(body)
            preset_path = os.path.join(SCRIPT_DIR, 'mpv-curve-presets.json')
            try:
                with open(preset_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({'ok': True}).encode())
            except Exception as e:
                self.send_response(500)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(json.dumps({'ok': False, 'error': str(e)}).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def do_GET(self):
        if self.path == '/' or self.path == '':
            self.send_response(302)
            self.send_header('Location', '/mpv-curve-editor.html')
            self.end_headers()
        elif self.path == '/api/presets':
            preset_path = os.path.join(SCRIPT_DIR, 'mpv-curve-presets.json')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            if os.path.exists(preset_path):
                with open(preset_path, 'r', encoding='utf-8') as f:
                    self.wfile.write(f.read().encode())
            else:
                self.wfile.write(b'[]')
        else:
            super().do_GET()
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()


if __name__ == '__main__':
    print(f'MPV Curve Editor Server')
    print(f'Listening on http://127.0.0.1:{PORT}')
    print(f'Serving files from: {SCRIPT_DIR}')
    print(f'IPC pipe: {PIPE_NAME}')
    print(f'Press Ctrl+C to stop.')
    try:
        httpd = http.server.HTTPServer(('127.0.0.1', PORT), Handler)
        httpd.serve_forever()
    except KeyboardInterrupt:
        print('\nShutting down...')
        httpd.server_close()