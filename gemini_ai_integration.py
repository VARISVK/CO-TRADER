#!/usr/bin/env python3
"""
Gemini AI Integration (restored)
- Wraps Google Generative AI client usage
- Loads API key from multiple env names and .env if present
- Fails gracefully if package or key is missing
"""

import os
import logging
from typing import Dict
from dotenv import load_dotenv
from env_file import load_env

# Optional import; we handle absence
try:
    from google import genai  # type: ignore
    from google.genai import types  # type: ignore
except Exception:
    genai = None
    types = None

load_env()

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("gemini-ai")

class GeminiAIIntegration:
    def __init__(self):
        self.api_key = (
            os.getenv("GEMINI_API_KEY")
            or os.getenv("GEMINI")
            or os.getenv("GOOGLE_API_KEY")
            or os.getenv("GOOGLE_GENAI_API_KEY")
        )
        # Normalize quotes/empties
        if self.api_key is not None:
            v = self.api_key.strip().strip('"').strip("'")
            self.api_key = v if v else None
        if not self.api_key:
            # Attempt explicit .env in project directory
            try:
                from pathlib import Path
                env_path = Path(__file__).resolve().parent / ".env"
                if env_path.exists():
                    load_dotenv(dotenv_path=env_path, override=False)
                    self.api_key = (
                        os.getenv("GEMINI_API_KEY")
                        or os.getenv("GEMINI")
                        or os.getenv("GOOGLE_API_KEY")
                        or os.getenv("GOOGLE_GENAI_API_KEY")
                    )
            except Exception:
                pass
        # No hardcoded fallback - users must provide their own API key

        # Preferred → fallback models
        self.models = [
            "gemini-2.5-flash",
            "gemini-1.5-flash",
            "gemini-1.5-pro",
        ]
        if self.api_key:
            log.info("🔑 Gemini API key configured")
        else:
            log.warning("⚠️ Gemini API key missing")

    def _generate_with_retries(self, prompt: str) -> str:
        import time
        if not genai or not types:
            return "❌ google-genai not installed. pip install google-genai"
        client = genai.Client(api_key=self.api_key)
        last_err = None
        # Try each model with exponential backoff
        for model in self.models:
            delay = 1.0
            for attempt in range(3):
                try:
                    resp = client.models.generate_content(
                        model=model,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            thinking_config=types.ThinkingConfig(thinking_budget=0)
                        ),
                    )
                    text = getattr(resp, "text", "")
                    if text:
                        return text
                    last_err = RuntimeError("Empty response")
                except Exception as e:
                    last_err = e
                    msg = str(e).lower()
                    # Retry on 429/503/timeout/UNAVAILABLE
                    if any(k in msg for k in ["429", "503", "unavailable", "timeout", "overloaded"]):
                        time.sleep(delay)
                        delay *= 2
                        continue
                break
        return f"❌ Gemini error: {last_err}"

    def ask_custom_question(self, question: str, trade_summary: Dict) -> str:
        if not self.api_key:
            return "❌ Gemini API key not configured. Add GEMINI_API_KEY to .env."
        user_prompt = f"Context: {trade_summary}\nQuestion: {question}"
        return self._generate_with_retries(user_prompt)
