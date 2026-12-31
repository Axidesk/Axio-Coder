"""Mapa do contexto: quanto cada memoria e bloco de instrucoes custa por chamada."""

import re
import threading
import time

from src.backend.state import estado

_CABECALHO = re.compile(r"^=== (.+?) ===\s*$")

_NOMES = (
    ("instrucoes", "Instru\u00e7\u00f5es do sistema"),
    ("ferramentas", "Ferramentas"),
    ("glossario", "Gloss\u00e1rio"),
    ("preferencias_globais", "Prefer\u00eancias globais"),
    ("preferencias_projeto", "Prefer\u00eancias do projeto"),
    ("conhecimento", "Conhecimento"),
    ("skills", "Skills"),
    ("mcps", "MCPs"),
    ("estrutura", "Estrutura do projeto"),
    ("ambiente", "Ambiente de trabalho"),
    ("sessao", "Contexto da sess\u00e3o"),
)

_FAMILIAS = (
    ("preferencias_globais", ("PREFERENCIAS DO USUARIO",)),
    ("preferencias_projeto", ("PREFERENCIAS DO PROJETO",)),
    ("glossario", ("GLOSS\u00c1RIO",)),
    ("skills", ("SKILLS",)),
    ("mcps", ("MCPS",)),
    ("conhecimento", ("CONTEXTO DE MEM\u00d3RIAS", "\u00cdNDICE DE MEM\u00d3RIAS")),
    ("estrutura", ("ESTRUTURA DO PROJETO",)),
    ("ambiente", ("TERMINAL ATIVO", "MODO AUTOMATICO DE GIT", "AMBIENTE PYTHON", "MAQUINA")),
    ("sessao", (
        "CONTEXTO DESTA RODADA", "MODO AXIO", "MODO OUTRO PROJETO", "MODO PROJETO",
        "SESSAO DO PROGRAMA", "PENDENCIAS", "ARRUMAR A PASTA", "ANEXOS",
        "PLANO EM ANDAMENTO", "MODO PERSISTENTE", "DEPENDENCIAS ATRAS", "ATRITO",
        "PROCESSOS", "C\u00d3DIGO RELEVANTE", "ARQUIVOS EDITADOS", "CONTINUIDADE",
        "ESTADO DE CONTINUIDADE", "ESTADO DE BOOTSTRAP",
    )),
)

_VALIDADE = 30.0
_TRAVA = threading.Lock()
_CACHE = {"chave": None, "valores": None, "quando": 0.0, "em_curso": None}


def _categoria(titulo):
    u = titulo.upper()
    for chave, prefixos in _FAMILIAS:
        if any(u.startswith(p) for p in prefixos):
            return chave
    return "instrucoes"


def _partir_em_segmentos(texto):
    segmentos = []
    titulo = "(inicio)"
    linhas = []
    for linha in texto.split("\n"):
        achado = _CABECALHO.match(linha)
        if achado:
            if linhas:
                segmentos.append((titulo, "\n".join(linhas)))
            titulo = achado.group(1)
            linhas = [linha]
        else:
            linhas.append(linha)
    if linhas:
        segmentos.append((titulo, "\n".join(linhas)))
    return segmentos


def _contar(instrucao, texto_ferramentas):
    from src.backend.ai.context import contar_tokens
    valores = {}
    for titulo, texto in _partir_em_segmentos(instrucao):
        chave = _categoria(titulo)
        valores[chave] = valores.get(chave, 0) + contar_tokens(texto)
    sobra = contar_tokens(instrucao) - sum(valores.values())
    if sobra:
        valores["instrucoes"] = valores.get("instrucoes", 0) + sobra
    valores["ferramentas"] = contar_tokens(texto_ferramentas)
    return valores


def _texto_base_do_prompt(use_deepseek, ai_model):
    from src.backend.ai import loop as _loop
    from src.backend.ai.context import texto_de_ferramentas
    from src.backend.ai.instructions import build_system_instructions
    from src.backend.ai.turno import config_do_turno
    from src.backend.memory.skills import bloco_para_prompt
    from src.backend.memory.store import carregar_indice_knowledge
    from src.backend.tools.projeto_info import gerar_contexto_projeto
    from src.backend.tools.web import busca_configurada

    try:
        _, bloco_continuidade = _loop.montar_bloco_continuidade()
    except Exception:
        bloco_continuidade = ""
    instrucao = build_system_instructions(
        "auto", "", carregar_indice_knowledge(""), bloco_continuidade,
        gerar_contexto_projeto(), "", "",
        tem_web_search=busca_configurada(), use_deepseek=use_deepseek,
        mensagem_usuario="", ai_model=ai_model, contexto_skills=bloco_para_prompt(),
    )
    ferramentas, _ = config_do_turno(instrucao, "auto", use_deepseek, ai_model)
    return instrucao, texto_de_ferramentas(ferramentas)


def _recalcular(chave, use_deepseek, ai_model):
    valores = None
    try:
        instrucao, texto_ferramentas = _texto_base_do_prompt(use_deepseek, ai_model)
        valores = _contar(instrucao, texto_ferramentas)
    except Exception:
        valores = None
    with _TRAVA:
        if _CACHE["chave"] == chave:
            _CACHE["valores"] = valores
            _CACHE["quando"] = time.time()
        _CACHE["em_curso"] = None


def _chave_de(use_deepseek, ai_model, cfg):
    return (
        bool(use_deepseek), str(ai_model),
        bool(cfg.get("usar_preferencias", True)),
        bool(cfg.get("usar_preferencias_projeto", True)),
        bool(cfg.get("usar_glossario", True)),
        bool(cfg.get("usar_conhecimento", True)),
    )


def mapa_do_contexto(chave_modelo=None):
    from src.backend.services import uso_dados

    cfg = uso_dados.opcoes()
    ultimo = estado.get("ultimo_modelo") or {}
    use_deepseek = bool(ultimo.get("use_deepseek", True))
    ai_model = str(ultimo.get("ai_model") or ("deepseek-flash" if use_deepseek else "gemini-3.1-pro-preview-customtools"))
    if chave_modelo is None:
        chave_modelo = "deepseek" if use_deepseek else "gemini"
    chave = _chave_de(use_deepseek, ai_model, cfg)

    arrancar = False
    with _TRAVA:
        valores = _CACHE["valores"] if _CACHE["chave"] == chave else None
        vencido = (time.time() - (_CACHE["quando"] or 0)) > _VALIDADE
        if (valores is None or vencido) and _CACHE["em_curso"] != chave:
            _CACHE["chave"] = chave
            _CACHE["em_curso"] = chave
            arrancar = True
    if arrancar:
        threading.Thread(target=_recalcular, args=(chave, use_deepseek, ai_model), daemon=True).start()

    vista = uso_dados.vista_do_modelo(chave_modelo, cfg=cfg)
    historico = vista.get("historico") or {}
    tokens_hist = int(historico.get("tokens") or 0)
    teto = int(vista.get("teto") or 0)
    reservado = int(vista.get("reservado") or 0)

    categorias = []
    if valores:
        for chave_cat, nome in _NOMES:
            tokens = int(valores.get(chave_cat) or 0)
            if tokens > 0:
                categorias.append({"chave": chave_cat, "nome": nome, "tokens": tokens})
    if tokens_hist:
        categorias.append({"chave": "historico", "nome": "Hist\u00f3rico da conversa", "tokens": tokens_hist})
    categorias.sort(key=lambda c: -c["tokens"])
    total = sum(c["tokens"] for c in categorias)
    for c in categorias:
        c["pct"] = round(c["tokens"] * 100.0 / total, 1) if total else 0.0

    return {
        "pronto": bool(valores),
        "calculando": bool(arrancar),
        "modelo": {"id": chave_modelo, "nome": uso_dados.MODELOS[chave_modelo]["nome"]},
        "total": total,
        "teto_do_historico": teto,
        "historico": {
            "usado": tokens_hist,
            "reservado": reservado,
            "reservado_pct": round(reservado * 100.0 / teto, 1) if teto else 0.0,
            "mensagens": int(historico.get("mensagens_total") or 0),
        },
        "categorias": categorias,
    }
