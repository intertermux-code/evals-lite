import http.client
import json
import os
import urllib.error
import urllib.request


class ProviderError(Exception):
    """A provider request failed; the CLI reports it cleanly instead of tracing back."""


class Provider:
    def __init__(self, name, base_url, model, api_key=None):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key or os.environ.get("EVALS_API_KEY")

    def chat(self, prompt):
        base = self.base_url
        if base.endswith("/v1"):
            url = base + "/chat/completions"
        else:
            url = base + "/v1/chat/completions"
        body = {"model": self.model, "messages": [{"role": "user", "content": prompt}]}
        data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
        if self.api_key:
            req.add_header("Authorization", "Bearer " + self.api_key)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            raise ProviderError("%s request failed: HTTP %s %s" % (self.name, e.code, e.reason))
        except urllib.error.URLError as e:
            raise ProviderError("%s request failed: %s" % (self.name, e))
        except (http.client.HTTPException, OSError, UnicodeDecodeError) as e:
            raise ProviderError("%s request failed: %s" % (self.name, e))
        try:
            obj = json.loads(raw)
        except ValueError as e:
            raise ProviderError("%s returned invalid JSON: %s" % (self.name, e))
        try:
            choice = obj["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise ProviderError("%s returned unexpected response shape" % self.name)
        if not isinstance(choice, str):
            raise ProviderError("%s returned unexpected response shape" % self.name)
        raw_usage = obj.get("usage")
        usage = raw_usage if isinstance(raw_usage, dict) else {}
        return {
            "output": choice,
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
        }

class MockProvider(Provider):
    def __init__(self, model="mock"):
        super().__init__("mock", "http://localhost", model, api_key="mock")
    def chat(self, prompt):
        return {"output": "mock response: " + prompt[:80], "prompt_tokens": 10, "completion_tokens": 5}
