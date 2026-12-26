"""O que o Axio injeta no prompt e o que ele guarda em cache - para a aba Uso de dados."""

import json
import os
import shutil

from src.backend.config import APP_ROOT
from src.backend.services import materiais, preferencias
from src.backend.services.settings import atualizar_settings, load_settings
from src.backend.state import estado

PASTAS = (
    ("anexos", "Imagens anexadas no chat", lambda: os.path.join(APP_ROOT, ".axio", "anexos")),
    ("prints", "Prints das ferramentas", lambda: os.path.join(APP_ROOT, ".axio", "prints")),
    ("imagens", "Imagens geradas", lambda: os.path.join(materiais.raiz_do_material(), "imagens")),
    ("pesquisas", "Pesquisas salvas", lambda: os.path.join(materiais.raiz_do_material(), "pesquisas")),
    ("videos", "Vídeos gerados", lambda: os.path.join(materiais.raiz_do_material(), "videos")),
    ("capturas", "Capturas", lambda: os.path.join(materiais.raiz_do_material(), "capturas")),
    ("gravacoes", "Gravações", lambda: os.path.join(materiais.raiz_do_material(), "gravacoes")),
)


def _medir_pasta(caminho):
    ficheiros = 0
    total = 0
    if not os.path.isdir(caminho):
        return ficheiros, total
    for base, _pastas, arquivos in os.walk(caminho):
        for nome in arquivos:
            try:
                total += os.path.getsize(os.path.join(base, nome))
                ficheiros += 1
            except OSError:
                continue
    return ficheiros, total


def _limpar_pasta(caminho):
    ficheiros = 0
    total = 0
    if not os.path.isdir(caminho):
        return ficheiros, total
    for nome in os.listdir(caminho):
        alvo = os.path.join(caminho, nome)
        try:
            if os.path.isdir(alvo):
                f, b = _medir_pasta(alvo)
                shutil.rmtree(alvo)
            else:
                b = os.path.getsize(alvo)
                os.remove(alvo)
                f = 1
            ficheiros += f
            total += b
        except OSError:
            continue
    return ficheiros, total


PADRAO = {
    "usar_preferencias": True,
    "usar_glossario": True,
    "teto_gemini": 30000,
}
TETO_GEMINI_MIN = 8000
TETO_GEMINI_MAX = 200000


def _area_das_opcoes(chave_area=None):
    if chave_area:
        return str(chave_area)
    from src.backend.state import chave_do_workspace
    return chave_do_workspace() or "principal"


def opcoes(chave_area=None):
    """O que a aba Uso de dados escolheu para ESTA area (workspace).

    Vive em settings -> dados_por_area[<area>]; sem escolha na area cai no bloco
    global "dados" (o que existia antes de ser por projeto) e nos padroes.
    """
    cfg = load_settings()
    base = dict(PADRAO)
    global_cfg = cfg.get("dados") or {}
    for chave in PADRAO:
        if chave in global_cfg:
            base[chave] = global_cfg[chave]
    da_area = (cfg.get("dados_por_area") or {}).get(_area_das_opcoes(chave_area)) or {}
    for chave in PADRAO:
        if chave in da_area:
            base[chave] = da_area[chave]
    base["usar_preferencias"] = bool(base["usar_preferencias"])
    base["usar_glossario"] = bool(base["usar_glossario"])
    try:
        base["teto_gemini"] = max(TETO_GEMINI_MIN, min(int(base["teto_gemini"]), TETO_GEMINI_MAX))
    except (TypeError, ValueError):
        base["teto_gemini"] = PADRAO["teto_gemini"]
    return base


def retrato():
    from src.backend.ai import instructions as _ins
    from src.backend.ai.context import contar_tokens, texto_de_content
    from src.backend.memory.glossary import load_glossary

    from src.backend.services.historico_chat import caminho_do_historico
    from src.backend.state import chave_do_workspace

    prefs = preferencias.tamanho()
    termos = load_glossary().get("termos", [])
    bloco_gloss = _ins._formatar_glossario("")
    hist = estado.get("historico_chat", []) or []
    if hist:
        mensagens_hist = len(hist)
        tokens_hist = sum(contar_tokens(texto_de_content(c)) for c in hist)
    else:
        try:
            with open(caminho_do_historico(chave_do_workspace()), "r", encoding="utf-8") as f:
                msgs = (json.load(f) or {}).get("mensagens") or []
        except Exception:
            msgs = []
        mensagens_hist = len(msgs)
        tokens_hist = sum(contar_tokens(str((m or {}).get("text") or "")) for m in msgs)
    pastas = []
    for chave, rotulo, caminho_fn in PASTAS:
        f, b = _medir_pasta(caminho_fn())
        pastas.append({"chave": chave, "rotulo": rotulo, "ficheiros": f,
                       "mb": round(b / (1024 * 1024), 2)})
    cfg = opcoes()
    area_chave = _area_das_opcoes()
    from src.backend.state import workspace_atual
    area = workspace_atual()
    return {
        "ok": True,
        "area": {"chave": area_chave, "nome": area.nome or area_chave},
        "preferencias": {"ligado": bool(cfg.get("usar_preferencias", True)),
                         "areas": prefs["areas"],
                         "tokens": round(prefs["chars_compactos"] / 3.2)},
        "glossario": {"ligado": bool(cfg.get("usar_glossario", True)),
                      "termos": len(termos),
                      "tokens": round(len(bloco_gloss) / 3.2)},
        "teto_gemini": {"tokens": cfg["teto_gemini"], "min": TETO_GEMINI_MIN,
                        "max": TETO_GEMINI_MAX, "padrao": PADRAO["teto_gemini"]},
        "historico": {"mensagens": mensagens_hist, "tokens": tokens_hist},
        "pastas": pastas,
    }


def definir(chave, valor, chave_area=None):
    if chave not in PADRAO:
        raise ValueError("chave desconhecida")
    if chave == "teto_gemini":
        try:
            numero = int(float(valor))
        except (TypeError, ValueError):
            raise ValueError("valor invalido")
        valor = max(TETO_GEMINI_MIN, min(numero, TETO_GEMINI_MAX))
    else:
        valor = bool(valor)
    atualizar_settings({"dados_por_area": {_area_das_opcoes(chave_area): {chave: valor}}})
    return True


def limpar(chave):
    for c, _rotulo, caminho_fn in PASTAS:
        if c == chave:
            f, b = _limpar_pasta(caminho_fn())
            return {"ok": True, "ficheiros": f, "mb": round(b / (1024 * 1024), 2)}
    raise ValueError("pasta desconhecida")
