"""Client of the model service that survives the loss of a load balancer.

Several load balancers, each in front of every replica, keep no shared state (each runs its own health checks), so any one of
them can answer any request. The client sends to the load balancer that last answered and moves to the next one when it
cannot connect or the connection breaks. Resending is safe because scoring has no side effects.
An HTTP error answer (such as 400 for a bad sequence) is not retried.
"""
import json
import threading
import urllib.error
import urllib.request

REQUEST_TIMEOUT = 120.0


class FailoverClient:
    def __init__(self, lb_urls, timeout=REQUEST_TIMEOUT):
        self.lb_urls = list(lb_urls)
        self.timeout = timeout
        self.current = 0
        self.lock = threading.Lock()

    def score(self, sequence):
        """(status code, answer dict or None, URL of the load balancer that answered). Status 0: no load balancer could be reached."""
        body = json.dumps({"sequence": sequence}).encode()
        with self.lock:
            first = self.current
        for offset in range(len(self.lb_urls)):
            index = (first + offset) % len(self.lb_urls)
            url = self.lb_urls[index]
            try:
                status, answer = self._post_score(url, body)
            except urllib.error.HTTPError as error:
                return error.code, None, url
            except (urllib.error.URLError, ConnectionError, OSError):
                continue
            with self.lock:
                self.current = index
            return status, answer, url
        return 0, None, None

    def _post_score(self, url, body):
        request = urllib.request.Request(url + "/score", data=body, method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            return response.status, json.loads(response.read())
