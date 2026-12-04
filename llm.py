"""Tiny dependency-free client for free-tier LLM APIs (Google Gemini, Groq). Standard library only."""
import json
import os
import urllib.error
import urllib.request

DEFAULT_MODELS = {"gemini": "gemini-2.5-flash", "groq": "llama-3.3-70b-versatile"}
ENV_KEYS = {"gemini": "GEMINI_API_KEY", "groq": "GROQ_API_KEY"}


class LLM:
    def __init__(self, provider=None, key=None, model=None, timeout=25):
        self.provider = (provider or "").lower() or None
        self.key = key or (os.getenv(ENV_KEYS.get(self.provider, "")) if self.provider else None)
        self.model = model or DEFAULT_MODELS.get(self.provider)
        self.timeout = timeout
        self.last_error = None

    @property
    def ready(self):
        return bool(self.provider in DEFAULT_MODELS and self.key)

    @property
    def label(self):
        return f"{self.provider}:{self.model}" if self.ready else "offline"

    def _post(self, url, headers, body):
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read().decode())

    def complete(self, system, messages, json_mode=False, max_tokens=700, temperature=0.2):
        """messages: [{'role': 'user'|'assistant', 'content': str}]. Returns text, or None on any failure."""
        if not self.ready:
            return None
        self.last_error = None
        try:
            if self.provider == "gemini":
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.key}"
                cfg = {"temperature": temperature, "maxOutputTokens": max_tokens}
                if "2.5" in (self.model or "") and "pro" not in self.model:
                    cfg["thinkingConfig"] = {"thinkingBudget": 0}     # otherwise hidden thinking eats the token budget
                if json_mode:
                    cfg["responseMimeType"] = "application/json"
                body = {"systemInstruction": {"parts": [{"text": system}]},
                        "contents": [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in messages],
                        "generationConfig": cfg}
                data = self._post(url, {}, body)
                return data["candidates"][0]["content"]["parts"][0]["text"]
            body = {"model": self.model, "temperature": temperature, "max_tokens": max_tokens,
                    "messages": [{"role": "system", "content": system}] + messages}
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            data = self._post("https://api.groq.com/openai/v1/chat/completions", {"Authorization": f"Bearer {self.key}"}, body)
            return data["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            self.last_error = f"HTTP {e.code}"
        except Exception as e:                          # network, timeout, malformed response
            self.last_error = f"{type(e).__name__}: {e}"
        return None
