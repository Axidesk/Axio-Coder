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


def _config_dados():
    return load_settings().get("dados") or {}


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
    cfg = _config_dados()
    return {
        "ok": True,
        "preferencias": {"ligado": bool(cfg.get("usar_preferencias", True)),
                         "areas": prefs["areas"],
                         "tokens": round(prefs["chars_compactos"] / 3.2)},
        "glossario": {"ligado": bool(cfg.get("usar_glossario", True)),
                      "termos": len(termos),
                      "tokens": round(len(bloco_gloss) / 3.2)},
        "historico": {"mensagens": mensagens_hist, "tokens": tokens_hist},
        "pastas": pastas,
    }


def definir(chave, valor):
    if chave not in ("usar_preferencias", "usar_glossario"):
        raise ValueError("chave desconhecida")
    atualizar_settings({"dados": {chave: bool(valor)}})
    return True


def limpar(chave):
    for c, _rotulo, caminho_fn in PASTAS:
        if c == chave:
            f, b = _limpar_pasta(caminho_fn())
            return {"ok": True, "ficheiros": f, "mb": round(b / (1024 * 1024), 2)}
    raise ValueError("pasta desconhecida")
