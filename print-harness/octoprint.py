"""Operator-triggered OctoPrint client using standard app API-key authentication."""
from dataclasses import dataclass, field
import ipaddress
import json
from os import environ
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


@dataclass(frozen=True)
class OctoPrint:
    origin: str
    api_key: str = field(repr=False)

    @classmethod
    def from_env(cls):
        origin = environ.get('OCTOPRINT_URL', '').rstrip('/')
        key = environ.get('OCTOPRINT_API_KEY', '')
        parsed = urlsplit(origin)
        host = parsed.hostname
        try:
            loopback = bool(host and ipaddress.ip_address(host).is_loopback)
        except ValueError:
            loopback = host == 'localhost'
        if (not host or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or
                (parsed.scheme != 'https' and not (parsed.scheme == 'http' and loopback))):
            raise ValueError('Set OCTOPRINT_URL to the HTTPS origin or an HTTP loopback origin.')
        if not key or any(c.isspace() for c in key):
            raise ValueError('Set OCTOPRINT_API_KEY to an authorised OctoPrint application or user API key.')
        return cls(origin, key)

    def request(self, path, *, data=None, content_type=None, timeout=8):
        fields = {'Accept': 'application/json', 'X-Api-Key': self.api_key}
        if content_type:
            fields['Content-Type'] = content_type
        query = Request(self.origin + path, data=data, headers=fields, method='POST' if data is not None else 'GET')
        try:
            # Keep credentials off redirects and environment-configured proxies.
            with build_opener(NoRedirect(), ProxyHandler({})).open(query, timeout=timeout) as response:
                result = json.loads(response.read(2_000_000))
                if not isinstance(result, dict):
                    raise ValueError('Unexpected OctoPrint response')
                return result
        except HTTPError as exc:
            raise ValueError(f'OctoPrint refused the request (HTTP {exc.code}). Check its dashboard.') from None
        except (URLError, TimeoutError, ValueError):
            raise ValueError('OctoPrint did not confirm the request. Check the dashboard before retrying.') from None

    def job(self):
        value = self.request('/api/job')
        return {
            'state': value.get('state'),
            'file': (value.get('job') or {}).get('file') or {},
            'completion': (value.get('progress') or {}).get('completion'),
        }

    def upload(self, name, data, *, start):
        if self.job()['state'] != 'Operational':
            raise ValueError('OctoPrint must report an idle, operational printer before submitting.')
        boundary = uuid4().hex
        fields = [('select', 'true' if start else 'false'), ('print', 'true' if start else 'false')]
        form = b''.join(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields)
        header = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                  'Content-Type: application/octet-stream\r\n\r\n').encode()
        result = self.request('/api/files/local', data=form + header + data + f'\r\n--{boundary}--\r\n'.encode(),
                              content_type=f'multipart/form-data; boundary={boundary}', timeout=45)
        uploaded = (result.get('files') or {}).get('local') or result.get('file') or {}
        path = uploaded.get('path') or uploaded.get('name')
        if path != name or uploaded.get('origin', 'local') != 'local' or result.get('done') is not True or result.get('effectivePrint', False) is not start:
            raise ValueError('OctoPrint did not confirm the intended file and action. Check its dashboard.')
        return path

    def follow(self, filename, seconds, *, poll_seconds=2.0):
        deadline = time.monotonic() + seconds
        saw_active = False
        last = None
        while time.monotonic() <= deadline:
            job = self.job()
            job_file = job['file']
            selected = job_file.get('path') or job_file.get('name')
            state = job['state']
            if selected == filename and state in ('Printing', 'Finishing', 'Paused', 'Pausing'):
                saw_active = True
                current = (state, job['completion'])
                if current != last:
                    yield {'file': filename, 'state': state, 'completion': job['completion']}
                last = current
            if selected == filename and state == 'Operational' and saw_active:
                # Operational at the end does not prove whether a print succeeded or was cancelled.
                yield {'file': filename, 'state': 'Stopped or finished', 'completion': job['completion']}
                return
            if state in ('Error', 'Offline', 'Closed', 'Cancelling') or (saw_active and selected != filename):
                raise ValueError('The monitored job stopped or changed. Check the OctoPrint dashboard.')
            time.sleep(poll_seconds)
        yield {'file': filename, 'state': 'Monitoring window ended'}
