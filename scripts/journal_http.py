# Bounded retries for transient HTTP/transport failures; never log credentials.
import json, time, random, urllib.request, urllib.error, socket
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

class RequestFailure(RuntimeError):
    def __init__(self, status, attempts):
        self.status, self.attempts = status, attempts
        super().__init__(f"Request failed: {status}; attempts={attempts}")

def fetch_json(req, timeout=120):
    return request_with_retry(lambda: urllib.request.urlopen(req, timeout=timeout), json.load)

def request_with_retry(open_response, reader):
    for attempt in range(1, 6):
        retry_after = None
        try:
            with open_response() as response:
                return reader(response)
        except urllib.error.HTTPError as exc:
            status = exc.code
            retry_after = exc.headers.get('Retry-After') if exc.headers else None
            exc.close()
            transient = status in (408, 429, 500, 502, 503, 504)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            status = type(exc).__name__
            transient = not isinstance(getattr(exc, 'reason', None), __import__('ssl').SSLCertVerificationError)
        print(f"HTTP/transport failure: {status}; attempt {attempt}/5", flush=True)
        if not transient or attempt == 5:
            raise RequestFailure(status, attempt) from None
        delay = 30 * 2 ** (attempt - 1) + random.uniform(0, 3)
        if retry_after:
            try:
                seconds = float(retry_after)
            except ValueError:
                try: seconds = (parsedate_to_datetime(retry_after)-datetime.now(timezone.utc)).total_seconds()
                except (ValueError, TypeError, OverflowError): seconds = 0
            if seconds > 300: raise RequestFailure(status, attempt) from None
            delay = max(delay, seconds)
        time.sleep(delay)
