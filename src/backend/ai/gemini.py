import json
import os
import re
import threading
import time

from src.backend.config import caminho_data
from src.backend.services import cofre
from src.backend.services.settings import load_settings

LOCATION_DEFAULT = "global"
_gemini_client = None
_gemini_client_estudio = None
_chave_rotacionada = None
_modelo_preferido = None
_clientes_por_chave = {}
_cota_esgotada = {}
_modelos_castigados = {}
_lock = threading.Lock()


def modo_e_studio():
    """Diz se a rota e a chave do AI Studio (so ai a rotacao de chaves vale)."""
    s = load_settings()
    gemini = s.get("gemini") or {}
    return gemini.get("mode", "studio") != "vertex"


def chave_gemini_das_configuracoes():
    s = load_settings()
    gemini = s.get("gemini") or {}
    return (gemini.get("studio_api_key") or os.getenv("GOOGLE_API_KEY", "")).strip()


def _chaves_do_cofre():
    """[(rotulo, chave)] dos projetos do Google AI Studio guardados no cofre."""
    try:
        saida = []
        for entrada in cofre.listar(revelar=True):
            ident = str(entrada.get("id") or "")
            if not ident.startswith("google_ai_studio"):
                continue
            chave = ((entrada.get("campos") or {}).get("chave") or "").strip()
            if not chave:
                continue
            titulo = str(entrada.get("titulo") or ident)
            rotulo = titulo.replace("Google AI Studio (", "").rstrip(")") or ident
            if all(chave != c for _, c in saida):
                saida.append((rotulo, chave))
        return saida
    except Exception:
        return []


def chave_gemini_atual():
    """A chave em uso agora: a que a rotacao escolheu ou, sem rotacao, a das configuracoes."""
    return _chave_rotacionada or chave_gemini_das_configuracoes()


def segundos_ate_retry(texto):
    """Quantos segundos o Google pede para esperar ('Please retry in 11h33m59s'), ou None."""
    m = re.search(r"retry in\s+(?:([0-9.]+)h)?(?:([0-9.]+)m)?(?:([0-9.]+)s)?", texto or "")
    if not m or not any(m.groups()):
        return None
    return float(m.group(1) or 0) * 3600 + float(m.group(2) or 0) * 60 + float(m.group(3) or 0)


def marcar_cota_esgotada(modelo, chave, segundos):
    """Esta chave nao volta a ter cota para este modelo durante `segundos`."""
    with _lock:
        _cota_esgotada[(modelo, chave or "")] = time.time() + max(5.0, float(segundos or 60))


def chave_sem_cota(modelo, chave):
    with _lock:
        return _cota_esgotada.get((modelo, chave or ""), 0) > time.time()


def menor_espera_de_cota():
    """A menor espera que ainda falta entre as chaves esgotadas (0 se nenhuma espera)."""
    with _lock:
        agora = time.time()
        restos = [t - agora for t in _cota_esgotada.values() if t > agora]
    return min(restos) if restos else 0.0


def castigar_modelo(modelo, segundos=180):
    """Modelo que deu 503/timeout vai para tras da cadeia durante uns minutos."""
    with _lock:
        _modelos_castigados[modelo] = time.time() + segundos


def modelo_castigado(modelo):
    with _lock:
        return _modelos_castigados.get(modelo, 0) > time.time()


def proxima_chave_gemini(tentadas=(), modelo=None):
    """A proxima chave do AI Studio com cota para este modelo.

    As contas do Google AI Studio tem quota diaria POR PROJETO: as chaves dos
    outros projetos do mesmo e-mail, guardadas no cofre, sao cotas proprias.
    `tentadas` e o conjunto das chaves que ja falharam nesta chamada e as que o
    proprio Google marcou sem cota para o modelo ficam de fora ate a hora que
    ele disse no erro. Devolve (rotulo, chave) da proxima, ou None quando toda
    a volta ja falhou.
    """
    global _chave_rotacionada
    if not modo_e_studio():
        return None
    with _lock:
        ja = set(tentadas) | {chave_gemini_atual()}
        agora = time.time()
        for rotulo, chave in _chaves_do_cofre():
            if chave in ja:
                continue
            if modelo and _cota_esgotada.get((modelo, chave), 0) > agora:
                continue
            _chave_rotacionada = chave
            return rotulo, chave
        return None


def _caminho_credenciais_vertex():
    return caminho_data("vertex_credentials.json")

def _escrever_credenciais_vertex(vertex_json):
    if not isinstance(vertex_json, dict):
        return
    try:
        with open(_caminho_credenciais_vertex(), "w", encoding="utf-8") as f:
            json.dump(vertex_json, f, ensure_ascii=False)
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = _caminho_credenciais_vertex()
    except OSError:
        pass

def get_gemini_client():
    """O cliente do Gemini, criado UMA vez mesmo com varias threads a pedir.

    Sem o lock, dois subagentes a arrancar ao mesmo tempo criavam dois clientes
    e o que perdia a corrida ficava sem referencia: o httpx dele era fechado e a
    chamada seguinte morria com 'the client has been closed'. Medido com tres
    subagentes em paralelo - dois caiam.
    """
    global _gemini_client
    with _lock:
        if _chave_rotacionada:
            cliente = _clientes_por_chave.get(_chave_rotacionada)
            if cliente is None:
                from google import genai
                cliente = genai.Client(api_key=_chave_rotacionada)
                _clientes_por_chave[_chave_rotacionada] = cliente
            return cliente
        if _gemini_client is None:
            _criar_gemini_client()
        return _gemini_client


def _criar_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        from google import genai

        s = load_settings()
        gemini = s.get("gemini") or {}
        mode = gemini.get("mode", "studio")

        if mode == "vertex":
            vertex_json = gemini.get("vertex_json")
            _escrever_credenciais_vertex(vertex_json)
            project_id = gemini.get("project_id") or os.getenv("GOOGLE_PROJECT_ID", "")
            location = gemini.get("location") or os.getenv("GOOGLE_LOCATION", LOCATION_DEFAULT)
            _gemini_client = genai.Client(vertexai=True, project=project_id, location=location)
        else:
            api_key = gemini.get("studio_api_key") or os.getenv("GOOGLE_API_KEY", "")
            _gemini_client = genai.Client(api_key=api_key)

    return _gemini_client

def reset_gemini_client():
    global _gemini_client, _gemini_client_estudio, _chave_rotacionada, _modelo_preferido
    with _lock:
        _gemini_client = None
        _gemini_client_estudio = None
        _chave_rotacionada = None
        _modelo_preferido = None
        _modelos_castigados.clear()
        _clientes_por_chave.clear()


def modelo_preferido():
    """O modelo Gemini que respondeu por ultimo nesta sessao (para tentar primeiro)."""
    return _modelo_preferido


def anotar_modelo_preferido(nome):
    global _modelo_preferido
    _modelo_preferido = nome

def get_gemini_client_estudio():
    global _gemini_client_estudio
    with _lock:
        if _gemini_client_estudio is None:
            from google import genai

            s = load_settings()
            gemini = s.get("gemini") or {}
            api_key = gemini.get("studio_api_key") or os.getenv("GOOGLE_API_KEY", "")
            if not api_key:
                raise RuntimeError(
                    "A ferramenta de uso do computador so existe na Gemini Developer API (AI Studio) e nao ha "
                    "chave dela configurada - o modo Vertex AI nao serve esta rota. Cole a chave do Google AI "
                    "Studio no campo do Gemini, nas Configuracoes, e repita."
                )
            _gemini_client_estudio = genai.Client(api_key=api_key)
        return _gemini_client_estudio
