"""Memorias do Axio: preferencias globais e as do projeto aberto (conhecimento,
glossario e preferencias do projeto)."""

import os

from src.backend.ai import instructions as _ins
from src.backend.memory.glossary import caminho_do_glossario, load_glossary
from src.backend.services import conhecimento, preferencias, uso_dados
from src.backend.services.transferencia import ancestral_existente


def _onde_abrir(arquivo):
    if arquivo and os.path.isfile(arquivo):
        return arquivo, True
    return ancestral_existente(arquivo or ""), False


def _preferencias(escopo, ligado):
    info = preferencias.tamanho(escopo)
    return {"ligado": ligado,
            "areas": info["areas"],
            "tokens": round(info["chars_compactos"] / 3.2),
            "caminho": preferencias.caminho(escopo),
            "selecionar": True}


def retrato():
    cfg = uso_dados.opcoes()
    glossario = load_glossary()
    termos = glossario.get("termos", []) if isinstance(glossario, dict) else []
    bloco_gloss = _ins._formatar_glossario("")
    arquivo_gloss, selecionar_gloss = _onde_abrir(caminho_do_glossario())
    conhec = conhecimento.resumo()
    historico = uso_dados.resumo_do_historico()
    return {
        "ok": True,
        "historico": {
            "ligado": bool(cfg.get("usar_historico", True)),
            "mensagens": historico["mensagens"],
            "tokens": historico["tokens"],
            "conversas": historico["conversas"],
            "descricao": "A conversa guardada desta área, que vai para o prompt em cada chamada.",
        },
        "global": {
            "preferencias": {
                **_preferencias("global", bool(cfg.get("usar_preferencias", True))),
                "descricao": "Seus gostos e estilos, que eu sigo em qualquer projeto.",
            },
        },
        "projeto": {
            "conhecimento": {"ligado": bool(cfg.get("usar_conhecimento", True)),
                             "notas": conhec["notas"],
                             "kb": conhec["kb"],
                             "descricao": conhec["descricao"],
                             "caminho": conhec["caminho"],
                             "selecionar": False},
            "glossario": {"ligado": bool(cfg.get("usar_glossario", True)),
                          "termos": len(termos),
                          "tokens": round(len(bloco_gloss) / 3.2),
                          "descricao": "Termos leigos deste projeto convertidos em nomes do codigo.",
                          "caminho": arquivo_gloss,
                          "selecionar": selecionar_gloss},
            "preferencias": {
                **_preferencias("projeto", bool(cfg.get("usar_preferencias_projeto", True))),
                "descricao": "Gostos que so valem neste projeto.",
            },
        },
    }


def texto(qual):
    return uso_dados.texto_editavel(qual)


def gravar(qual, conteudo):
    return uso_dados.gravar_texto_editavel(qual, conteudo)
