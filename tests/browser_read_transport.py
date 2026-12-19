"""Opt-in local Chrome checks; never opens EveryDollar or needs credentials.

Run from the repository root. See docs/DEVELOPMENT.md for arguments.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
import _transactions as module
import _transaction_updates as updates


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == '/headers':
            self.server.header_requests += 1
            valid = (self.headers.get('X-CSRF-TOKEN') == self.server.expected_csrf
                     and self.headers.get('Accept') == 'application/json'
                     and not any(name.isdigit() for name in self.headers))
            self.send_response(200 if valid else 400)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{}')
            return
        if self.path == '/network':
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()
            return
        status, body, kind = 200, b'{"amount":-964,"metadata":{"ratio":0.5}}', 'application/json'
        if self.path == '/html':
            body = b'  <!doctype html><html>login</html>'
        elif self.path == '/content':
            kind = 'text/plain'
        elif self.path == '/broken':
            body = b'{broken'
        elif self.path == '/unsafe':
            body = b'{"amount":9007199254740992}'
        elif self.path == '/redirect':
            status = 302
        elif self.path.startswith('/rate'):
            status = 429
        self.send_response(status)
        self.send_header('Content-Type', kind)
        if status == 302:
            self.send_header('Location', 'https://example.invalid/never-follow')
        if status == 429:
            self.send_header('Retry-After', '12' if self.path == '/rate' else 'Fri, 18 Dec 2099 00:00:00 GMT')
        self.end_headers()
        if self.path == '/slow-body':
            self.wfile.flush()
            time.sleep(0.4)
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_PUT(self):
        self.server.put_requests += 1
        try:
            body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
            payload = json.loads(body)
        except (ValueError, TypeError):
            payload = None
        headers_ok = (self.headers.get('X-CSRF-TOKEN') == self.server.expected_csrf
                      and self.headers.get('Accept') == 'application/json'
                      and self.headers.get('Content-Type') == 'application/json'
                      and not any(name.isdigit() for name in self.headers))
        self.server.put_checks.append((self.path, headers_ok, payload == self.server.expected_payload))
        status, body, kind = 200, b'{}', 'application/json'
        if self.path.endswith('-204'):
            status, body = 204, b''
        elif self.path.endswith('-400'):
            status = 400
        elif self.path.endswith('-408'):
            status = 408
        elif self.path.endswith('-500'):
            status = 500
        elif self.path.endswith('-202'):
            status = 202
        elif self.path.endswith('-redirect'):
            status = 302
        elif self.path.endswith('-html'):
            body = b'<!doctype html><html>login</html>'
        elif self.path.endswith('-broken'):
            body = b'{broken'
        elif self.path.endswith('-content'):
            kind = 'text/plain'
        elif self.path.endswith('-network'):
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()
            return
        self.send_response(status)
        self.send_header('Content-Type', kind)
        if status == 302:
            self.send_header('Location', 'https://example.invalid/never-follow')
        self.end_headers()
        if self.path.endswith('-slow-body'):
            self.wfile.flush()
            time.sleep(0.4)
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser-binary', help='Optional Chrome/Chromium executable')
    parser.add_argument('--driver', help='Optional compatible chromedriver executable')
    args = parser.parse_args()

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.header_requests = 0
    server.expected_csrf = None
    server.put_requests = 0
    server.put_checks = []
    server.expected_payload = {
        'amount': -964, 'date': '2026-12-19', 'merchant': 'Fixture merchant',
        'note': '', 'checkNumber': '007', 'allocations': [], 'accountId': None,
    }
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f'http://127.0.0.1:{server.server_port}'
    try:
        with tempfile.TemporaryDirectory(prefix='read-browser-') as profile:
            options = webdriver.ChromeOptions()
            if args.browser_binary:
                options.binary_location = args.browser_binary
            options.add_argument('--headless')
            options.add_argument('--user-data-dir=' + profile)
            service = Service(args.driver) if args.driver else Service()
            driver = webdriver.Chrome(service=service, options=options)
            timeout = 30
            try:
                driver.get(origin)
                driver.set_script_timeout(35)
                script = module._READ_JSON_SCRIPT.replace('https://www.everydollar.com', origin)
                put_script = updates._PUT_JSON_SCRIPT.replace('https://www.everydollar.com', origin)
                cases = [('/ok', None), ('/html', PermissionError), ('/content', RuntimeError),
                         ('/broken', RuntimeError), ('/unsafe', RuntimeError), ('/redirect', PermissionError),
                         ('/rate', RuntimeError), ('/rate-date', RuntimeError), ('/network', RuntimeError)]
                with patch.object(module, '_READ_JSON_SCRIPT', script):
                    for token in ('fixture-token-1', 'fixture-token-2'):
                        server.expected_csrf = token
                        driver.execute_script('window._CSRF = arguments[0]', token)
                        assert module._read_json(driver, timeout, '/headers', 'local fixture') == {}
                    for token in (None, '', ' \t', 123, {}):
                        driver.execute_script('window._CSRF = arguments[0]', token)
                        count = server.header_requests
                        try:
                            module._read_json(driver, timeout, '/headers', 'local fixture')
                        except PermissionError:
                            pass
                        else:
                            raise AssertionError('invalid CSRF token was accepted')
                        assert server.header_requests == count, 'invalid token reached the server'
                    driver.execute_script("""
                        window._CSRF = 'fixture-token-2';
                        const nativeFetch = window.fetch.bind(window);
                        // Model the observed wrapper that serializes init headers as numeric names.
                        window.fetch = (input, init = {}) => {
                            if (init.headers) {
                                const pairs = init.headers instanceof Headers
                                    ? Array.from(init.headers.entries()) : Object.entries(init.headers);
                                init = {...init, headers: {...pairs}};
                            }
                            return nativeFetch(input, init);
                        };
                    """)
                    assert module._read_json(driver, timeout, '/headers', 'wrapped fixture') == {}
                    for path, error in cases:
                        try:
                            data = module._read_json(driver, timeout, path, 'local fixture')
                        except Exception as exc:
                            assert error is not None and isinstance(exc, error), (path, type(exc))
                            if path == '/rate':
                                assert 'Retry-After 12 seconds' in str(exc), str(exc)
                            if path == '/rate-date':
                                assert 'Retry-After' in str(exc), str(exc)
                        else:
                            assert error is None and data == {'amount': -964, 'metadata': {'ratio': 0.5}}, path
                    timeout = 0.1
                    try:
                        module._read_json(driver, timeout, '/slow-body', 'local fixture')
                    except TimeoutError:
                        pass
                    else:
                        raise AssertionError('body parsing timeout was not enforced')
                with patch.object(updates, '_PUT_JSON_SCRIPT', put_script):
                    def put(path, outcome=None, status=None, timeout=30):
                        server.expected_csrf = f'fixture-put-token-{server.put_requests + 1}'
                        driver.execute_script('window._CSRF = arguments[0]', server.expected_csrf)
                        count = server.put_requests
                        try:
                            result = updates._put_json(
                                driver, timeout, path, server.expected_payload)
                        except updates.TransactionWriteError as exc:
                            assert outcome == exc.outcome == ('rejected' if status == 400 else 'unknown')
                            assert exc.stage == 'put'
                            assert exc.status == status
                        else:
                            assert outcome is None and result == {'status': status}, (path, result)
                        assert server.put_requests == count + 1, f'{path}: retried PUT'
                        assert server.put_checks[-1][1:], f'{path}: malformed PUT request'

                    put('/app/api/transactions/test-id', status=200)
                    put('/app/api/transactions/test-id', status=200)
                    driver.execute_script("""
                        const nativeFetch = window.fetch.bind(window);
                        window.fetch = (input, init = {}) => {
                            if (init.headers) {
                                const pairs = init.headers instanceof Headers
                                    ? Array.from(init.headers.entries()) : Object.entries(init.headers);
                                init = {...init, headers: {...pairs}};
                            }
                            return nativeFetch(input, init);
                        };
                    """)
                    put('/app/api/transactions/test-id', status=200)
                    put('/app/api/transactions/test-id-204', status=204)
                    for suffix, status in (('-400', 400), ('-408', 408), ('-500', 500),
                                           ('-202', 202), ('-redirect', None), ('-html', None),
                                           ('-broken', None), ('-content', None),
                                           ('-slow-body', None), ('-network', None)):
                        put('/app/api/transactions/test-id' + suffix,
                            'rejected' if status == 400 else 'unknown', status,
                            timeout=0.1 if suffix == '-slow-body' else 30)
                    driver.execute_script('window._CSRF = null')
                    count = server.put_requests
                    try:
                        updates._put_json(driver, 30, '/app/api/transactions/test-id',
                                          server.expected_payload)
                    except PermissionError:
                        pass
                    else:
                        raise AssertionError('invalid PUT CSRF token was accepted')
                    assert server.put_requests == count, 'invalid PUT CSRF token reached the server'
                driver.execute_script("window._CSRF = 'fixture-put-origin-guard'")
                count = server.put_requests
                try:
                    updates._put_json(driver, 30, '/app/api/transactions/test-id',
                                      server.expected_payload)
                except PermissionError:
                    pass
                else:
                    raise AssertionError('PUT production origin guard accepted localhost')
                assert server.put_requests == count, 'PUT production origin guard reached the server'
                try:
                    module._read_json(driver, timeout, '/ok', 'local fixture')
                except PermissionError:
                    pass
                else:
                    raise AssertionError('production origin guard accepted localhost')
                print('PASS: 19 local Chrome GET and 16 PUT transport checks')
            finally:
                driver.quit()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == "__main__":
    main()
