"""Small dependency-free client. For streaming use the official OpenAI SDK."""

import json
from urllib.request import Request, urlopen


class ModelAxis:
    def __init__(self, api_key, base_url="http://localhost:8000/v1"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def complete(self, model, messages, **options):
        request = Request(
            self.base_url + "/chat/completions",
            data=json.dumps(
                {"model": model, "messages": messages, **options, "stream": False}
            ).encode(),
            headers={
                "Authorization": "Bearer " + self.api_key,
                "Content-Type": "application/json",
            },
        )
        with urlopen(request, timeout=100) as response:
            return json.load(response)
