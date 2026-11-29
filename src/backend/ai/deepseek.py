import os
import threading

from src.backend.services.settings import load_settings

_deepseek_client = None
_lock = threading.Lock()


def get_deepseek_client():
    """O cliente do DeepSeek, criado UMA vez mesmo com varias threads a pedir.

    Sem o lock, dois subagentes a arrancar ao mesmo tempo criavam dois clientes
    e o que perdia a corrida ficava sem referencia: o httpx dele era fechado e a
    chamada seguinte morria com 'the client has been closed'.
    """
    global _deepseek_client
    with _lock:
        if _deepseek_client is None:
            from openai import OpenAI

            s = load_settings()
            api_key = (s.get("deepseek") or {}).get("api_key", "") or os.getenv("DEEPSEEK_API_KEY", "")
            _deepseek_client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com", timeout=300.0, max_retries=0)
        return _deepseek_client

def reset_deepseek_client():
    global _deepseek_client
    with _lock:
        _deepseek_client = None
