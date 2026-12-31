"""Mapa do contexto: quanto cada memoria e bloco de instrucoes custa por chamada."""

import json
import os
import re
import threading
import time

from src.backend.state import estado

_CABECALHO = re.compile(r"^=== (.+?) ===\s*$")

_NOMES = (
    ("instrucoes", "Instruções do sistema"),
    ("ferramentas", "Ferramentas"),
    ("glossario", "Glossário"),
    ("preferencias_globais", "Preferências globais"),
    ("preferencias_projeto", "Preferências do projeto"),
    ("conhecimento", "Conhecimento"),
    ("skills", "Skills"),
    ("mcps", "MCPs"),
    ("sistema", "Sistema"),
)

_FAMILIAS = (
    ("preferencias_globais", ("PREFERENCIAS DO USUARIO",)),
    ("preferencias_projeto", ("PREFERENCIAS DO PROJETO",)),
    ("glossario", ("GLOSSÁRIO",)),
    ("skills", ("SKILLS",)),
    ("mcps", ("MCPS",)),
    ("conhecimento", ("CONTEXTO DE MEMÓRIAS", "ÍNDICE DE MEMÓRIAS")),
    ("sistema", ("ESTRUTURA DO PROJETO",)),
    ("sistema", ("TERMINAL ATIVO", "MODO AUTOMATICO DE GIT", "AMBIENTE PYTHON", "MAQUINA")),
    ("sistema", (
        "CONTEXTO DESTA RODADA", "MODO AXIO", "MODO OUTRO PROJETO", "MODO PROJETO",
        "SESSAO DO PROGRAMA", "PENDENCIAS", "ARRUMAR A PASTA", "ANEXOS",
        "PLANO EM ANDAMENTO", "MODO PERSISTENTE", "DEPENDENCIAS ATRAS", "ATRITO",
        "PROCESSOS", "CÓDIGO RELEVANTE", "ARQUIVOS EDITADOS", "CONTINUIDADE",
        "ESTADO DE CONTINUIDADE", "ESTADO DE BOOTSTRAP",
    )),
)

_VALIDADE = 180.0
_TRAVA = threading.Lock()
_CACHE = {"chave": None, "valores": None, "quando": 0.0, "em_curso": None, "area": "", "raiz": ""}
_TOKENS = {}
_DISCO = {"entradas": None}


def _tokens(texto):
    if not texto:
        return 0
    achado = _TOKENS.get(texto)
    if achado is not None:
        return achado
    from src.backend.ai.context import contar_tokens
    valor = contar_tokens(texto)
    if len(_TOKENS) > 6000:
        _TOKENS.clear()
    _TOKENS[texto] = valor
    return valor


def _caminho_do_disco():
    from src.backend.config import APP_ROOT
    return os.path.join(APP_ROOT, ".axio", "mapa_contexto_cache.json")


def _entradas_do_disco():
    if _DISCO["entradas"] is not None:
        return _DISCO["entradas"]
    try:
        with open(_caminho_do_disco(), "r", encoding="utf-8") as fh:
            dados = json.load(fh)
        entradas = (dados or {}).get("entradas")
        _DISCO["entradas"] = entradas if isinstance(entradas, dict) else {}
    except (OSError, ValueError):
        _DISCO["entradas"] = {}
    return _DISCO["entradas"]


def _gravar_no_disco(area, raiz, chave_txt, medido):
    entradas = dict(_entradas_do_disco())
    entradas[f"{area}|{raiz}"] = {"chave": chave_txt, "quando": time.time(), "medido": medido}
    if len(entradas) > 6:
        por_data = sorted(entradas.items(), key=lambda par: -float((par[1] or {}).get("quando") or 0))
        entradas = dict(por_data[:6])
    _DISCO["entradas"] = entradas
    caminho = _caminho_do_disco()
    try:
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        temporario = caminho + ".tmp"
        with open(temporario, "w", encoding="utf-8") as fh:
            json.dump({"entradas": entradas}, fh, ensure_ascii=False)
        os.replace(temporario, caminho)
    except OSError:
        return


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


_REGRA_NUMERADA = re.compile(r"^(\d{1,2})\.\s+\S")


def _separar_listas(titulo, texto):
    blocos = [{"titulo": titulo, "linhas": [], "inicio": None, "fim": None}]
    ultimo = None
    for linha in texto.split("\n"):
        achado = _REGRA_NUMERADA.match(linha)
        numero = int(achado.group(1)) if achado else None
        reinicia = numero is not None and (
            numero <= ultimo if ultimo is not None else numero != 1)
        if reinicia:
            atual = blocos[-1]
            nome = None
            for i in range(len(atual["linhas"]) - 1, -1, -1):
                if not atual["linhas"][i].strip():
                    continue
                nome = _titulo_de_lista(atual["linhas"][i])
                if nome:
                    del atual["linhas"][i]
                break
            blocos.append({"titulo": nome or "", "linhas": [], "inicio": numero, "fim": None})
        bloco = blocos[-1]
        bloco["linhas"].append(linha)
        if numero is not None:
            ultimo = numero
            if bloco["inicio"] is None:
                bloco["inicio"] = numero
            bloco["fim"] = numero
    saida = []
    for bloco in blocos:
        nome = bloco["titulo"]
        if not nome:
            nome = f"Regras {bloco['inicio']}–{bloco['fim']}"
        saida.append((nome, "\n".join(bloco["linhas"])))
    return saida


_PEQUENAS = {"de", "do", "da", "dos", "das", "e", "a", "o", "as", "os", "para", "com", "em",
             "no", "na", "nos", "nas", "ou", "que", "por", "ao", "aos", "um", "uma"}
_EXATAS = {"mcps": "MCPs"}
_LINHA_DE_GLOSSARIO = re.compile(r"^\[([^\]]+)\]")
_LINHA_DE_SKILL = re.compile(r"^\s*- ([^:]+):")


def _titulo_legivel(titulo):
    base = titulo.split(" (")[0].strip().replace("_", " ")
    if base.lower().startswith("(in"):
        return "Abertura: identidade e idioma"
    partes = []
    for indice, palavra in enumerate(base.split()):
        baixa = palavra.lower()
        if baixa in _EXATAS:
            partes.append(_EXATAS[baixa])
        elif indice and baixa in _PEQUENAS:
            partes.append(baixa)
        elif palavra.isupper() and (len(palavra) <= 3 or "-" in palavra or any(c.isdigit() for c in palavra)):
            partes.append(palavra)
        else:
            partes.append(palavra.capitalize())
    return " ".join(partes) or "Abertura"


def _titulo_de_lista(linha):
    t = linha.strip()
    if len(t) > 12 and t.endswith(":") and t == t.upper() and not t[0].isdigit():
        return t[:-1]
    return None


def _repartir(pares, total, sobra_nome="Cabeçalho e orientações"):
    itens = []
    soma = 0
    for nome, texto in pares:
        tokens = _tokens(texto) if isinstance(texto, str) else int(texto or 0)
        if tokens > 0 and nome:
            itens.append({"nome": nome, "tokens": tokens})
            soma += tokens
    sobra = total - soma
    if sobra > max(24, int(total * 0.02)) or (sobra > 0 and not itens):
        itens.append({"nome": sobra_nome, "tokens": sobra})
    elif sobra and itens:
        ordenados = sorted(itens, key=lambda i: -i["tokens"])
        if sobra > 0:
            ordenados[0]["tokens"] += sobra
        else:
            restante = -sobra
            for item in ordenados:
                tira = min(restante, max(0, item["tokens"] - 1))
                item["tokens"] -= tira
                restante -= tira
                if restante <= 0:
                    break
    return [i for i in itens if i["tokens"] > 0]


def _pares_da_estrutura(texto):
    grupos = []
    atual = None
    for linha in texto.split("\n"):
        if linha.startswith("=== "):
            continue
        if linha and linha[0] not in " \t├└│─" and ":" in linha[:64]:
            if atual:
                grupos.append(atual)
            atual = [linha.split(":", 1)[0].strip()[:60], linha]
        elif atual is not None:
            atual[1] += "\n" + linha
        elif linha.strip():
            atual = ["Estrutura", linha]
    if atual:
        grupos.append(atual)
    return [(nome, corpo) for nome, corpo in grupos]


def _pares_do_bloco(chave, segmentos):
    pares = []
    for titulo, texto, _tokens in segmentos:
        if chave in ("preferencias_globais", "preferencias_projeto"):
            for linha in texto.split("\n"):
                if linha.startswith("- "):
                    pares.append((linha[2:].split(" · ")[0].strip(), linha))
        elif chave == "glossario":
            for linha in texto.split("\n"):
                achado = _LINHA_DE_GLOSSARIO.match(linha)
                if achado:
                    pares.append((achado.group(1).strip().capitalize(), linha))
        elif chave == "skills":
            for linha in texto.split("\n"):
                achado = _LINHA_DE_SKILL.match(linha)
                if achado:
                    pares.append((achado.group(1).strip()[:60], linha))
        elif chave == "mcps":
            for linha in texto.split("\n"):
                if not linha.startswith("- "):
                    continue
                nome = linha[2:].split(" [")[0].split(" —")[0].split(" (")[0].strip()
                pares.append((nome[:60], linha))
        elif chave == "sistema":
            if titulo.upper().startswith("ESTRUTURA DO PROJETO"):
                pares.extend(_pares_da_estrutura(texto))
            else:
                pares.append((_titulo_legivel(titulo), texto))
        else:
            pares.append((_titulo_legivel(titulo), texto))
    return pares


def _detalhes_das_ferramentas(ferramentas, texto_ferramentas):
    from src.backend.ai.context import texto_de_ferramentas
    pares = []
    for f in ferramentas or []:
        nome = getattr(f, "name", "") or ""
        if not nome and isinstance(f, dict):
            nome = str(f.get("name") or "")
        pares.append((str(nome or "ferramenta")[:60], texto_de_ferramentas([f])))
    return _repartir(pares, _tokens(texto_ferramentas), "Outras definições")


def _contar(instrucao, texto_ferramentas, ferramentas=None):
    valores = {}
    brutos = {}
    for titulo, texto in _partir_em_segmentos(instrucao):
        chave = _categoria(titulo)
        pedacos = _separar_listas(titulo, texto) if chave == "instrucoes" else [(titulo, texto)]
        for nome, corpo in pedacos:
            tokens = _tokens(corpo)
            valores[chave] = valores.get(chave, 0) + tokens
            brutos.setdefault(chave, []).append((nome, corpo, tokens))
    sobra = _tokens(instrucao) - sum(valores.values())
    if sobra:
        valores["instrucoes"] = valores.get("instrucoes", 0) + sobra
    detalhes = {}
    for chave, segmentos in brutos.items():
        pares = _pares_do_bloco(chave, segmentos)
        detalhes[chave] = _repartir(pares, valores.get(chave, 0))
    valores["ferramentas"] = _tokens(texto_ferramentas)
    detalhes["ferramentas"] = _detalhes_das_ferramentas(ferramentas, texto_ferramentas)
    return valores, detalhes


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
    return instrucao, texto_de_ferramentas(ferramentas), ferramentas


def _recalcular(chave, use_deepseek, ai_model, area, raiz, chave_txt):
    medido = None
    try:
        from src.backend.state import ligar_area_da_thread
        ligar_area_da_thread(area)
        instrucao, texto_ferramentas, ferramentas = _texto_base_do_prompt(use_deepseek, ai_model)
        valores, detalhes = _contar(instrucao, texto_ferramentas, ferramentas)
        medido = {"valores": valores, "detalhes": detalhes}
    except Exception:
        medido = None
    if medido is not None:
        _gravar_no_disco(area, raiz, chave_txt, medido)
    with _TRAVA:
        if medido is not None:
            _CACHE.update({"chave": chave, "valores": medido, "quando": time.time(),
                           "area": area, "raiz": raiz})
        if _CACHE.get("em_curso") == chave:
            _CACHE["em_curso"] = None


def _marca_de_caminho(caminho):
    try:
        st = os.stat(caminho)
    except OSError:
        return "-"
    return f"{st.st_mtime_ns}:{st.st_size}"


def _marcas_de_skills(pasta, pasta_estado):
    marcas = [_marca_de_caminho(pasta_estado)]
    try:
        nomes = sorted(os.listdir(pasta))
    except OSError:
        return marcas
    for nome in nomes:
        if nome.startswith("."):
            continue
        marcas.append(nome + "=" + _marca_de_caminho(os.path.join(pasta, nome, "SKILL.md")))
    return marcas


def _assinatura_das_fontes():
    from src.backend.config import APP_ROOT
    from src.backend.memory import glossary
    from src.backend.memory import skills as _skills
    from src.backend.services import conhecimento as _conhecimento
    from src.backend.services import mcp as _mcp
    from src.backend.services import preferencias as _pref
    from src.backend.state import no_diretorio_do_axio, projetos_ja_abertos

    marcas = [
        _marca_de_caminho(_pref.caminho("global")),
        _marca_de_caminho(_pref.caminho("projeto")),
        _marca_de_caminho(glossary.caminho_do_glossario()),
        _marca_de_caminho(_mcp.caminho_do_mcp()),
        _marca_de_caminho(os.path.join(APP_ROOT, "src", "backend", "ai", "instructions.py")),
    ]
    marcas.extend(_marcas_de_skills(_skills.pasta_skills(criar=False), _skills.caminho_do_estado()))
    if no_diretorio_do_axio():
        aqui = os.path.normcase(os.path.abspath(APP_ROOT))
        for raiz in projetos_ja_abertos():
            if os.path.normcase(os.path.abspath(raiz)) == aqui:
                continue
            base = os.path.join(raiz, ".axio")
            marcas.extend(_marcas_de_skills(os.path.join(base, "skills"),
                                            os.path.join(base, "skills_estado.json")))
    notas = _conhecimento.listar()
    ultimo = max((n.get("quando") or 0 for n in notas), default=0)
    marcas.append(f"notas:{len(notas)}:{ultimo}")
    return "|".join(marcas)


def _chave_de(use_deepseek, ai_model, cfg, fontes=""):
    return (
        bool(use_deepseek), str(ai_model),
        bool(cfg.get("usar_preferencias", True)),
        bool(cfg.get("usar_preferencias_projeto", True)),
        bool(cfg.get("usar_glossario", True)),
        bool(cfg.get("usar_conhecimento", True)),
        str(fontes or ""),
    )


def _contexto_do_calculo():
    from src.backend.services import uso_dados
    from src.backend.state import chave_do_workspace

    cfg = uso_dados.opcoes()
    ultimo = estado.get("ultimo_modelo") or {}
    use_deepseek = bool(ultimo.get("use_deepseek", True))
    ai_model = str(ultimo.get("ai_model") or ("deepseek-flash" if use_deepseek else "gemini-3.1-pro-preview-customtools"))
    area = chave_do_workspace()
    raiz = str(estado.get("pasta_raiz") or "")
    chave = _chave_de(use_deepseek, ai_model, cfg, _assinatura_das_fontes())
    chave_txt = json.dumps(list(chave), ensure_ascii=False)
    return cfg, use_deepseek, ai_model, area, raiz, chave, chave_txt


def aquecer():
    cfg, use_deepseek, ai_model, area, raiz, chave, chave_txt = _contexto_do_calculo()
    limite = time.time() + 60
    while time.time() < limite:
        with _TRAVA:
            fresco = (_CACHE.get("chave") == chave and _CACHE.get("valores") is not None
                      and (time.time() - (_CACHE.get("quando") or 0)) <= _VALIDADE)
            em_curso = _CACHE.get("em_curso") == chave
            minha_vez = not fresco and not em_curso
            if minha_vez:
                _CACHE["em_curso"] = chave
        if fresco:
            return chave_txt
        if minha_vez:
            _recalcular(chave, use_deepseek, ai_model, area, raiz, chave_txt)
            return chave_txt
        time.sleep(0.2)
    return chave_txt


def mapa_do_contexto(chave_modelo=None):
    from src.backend.services import uso_dados

    cfg, use_deepseek, ai_model, area, raiz, chave, chave_txt = _contexto_do_calculo()
    if chave_modelo is None:
        chave_modelo = "deepseek" if use_deepseek else "gemini"

    agora = time.time()
    arrancar = False
    with _TRAVA:
        fresco = (_CACHE.get("chave") == chave and _CACHE.get("valores") is not None
                  and (agora - (_CACHE.get("quando") or 0)) <= _VALIDADE)
        medido = None
        if (_CACHE.get("valores") is not None
                and _CACHE.get("area") == area and _CACHE.get("raiz") == raiz):
            medido = _CACHE["valores"]
        if not fresco and medido is None:
            do_disco = _entradas_do_disco().get(f"{area}|{raiz}") or {}
            if do_disco.get("medido"):
                medido = do_disco["medido"]
                if (do_disco.get("chave") == chave_txt
                        and (agora - float(do_disco.get("quando") or 0)) <= _VALIDADE):
                    fresco = True
        if not fresco and _CACHE.get("em_curso") != chave:
            _CACHE["em_curso"] = chave
            arrancar = True
    if arrancar:
        threading.Thread(target=_recalcular,
                         args=(chave, use_deepseek, ai_model, area, raiz, chave_txt),
                         daemon=True).start()
    valores = (medido or {}).get("valores")
    detalhes = (medido or {}).get("detalhes") or {}

    usar_historico = bool(cfg.get("usar_historico", True))
    vista = uso_dados.vista_do_modelo(chave_modelo, cfg=cfg)
    historico = vista.get("historico") or {}
    tokens_hist = int(historico.get("tokens") or 0) if usar_historico else 0
    teto = int(vista.get("teto") or 0)
    reservado = int(vista.get("reservado") or 0) if usar_historico else teto

    categorias = []
    if valores:
        nomes = dict(_NOMES)
        ordem = [c for c, _ in _NOMES if c in valores]
        ordem += [c for c in sorted(valores) if c not in nomes]
        for chave_cat in ordem:
            tokens = int(valores.get(chave_cat) or 0)
            if tokens <= 0:
                continue
            nome = nomes.get(chave_cat) or _titulo_legivel(chave_cat)
            partes = sorted(detalhes.get(chave_cat) or [], key=lambda i: -int(i.get("tokens") or 0))
            categorias.append({"chave": chave_cat, "nome": nome, "tokens": tokens, "detalhes": partes})
    if tokens_hist:
        partes = []
        recentes = int(historico.get("tokens_recentes") or 0)
        resumo = int(historico.get("tokens_resumo") or 0)
        if recentes:
            vistas_n = int(historico.get("mensagens") or 0)
            total_n = int(historico.get("mensagens_total") or 0)
            rotulo = f"Mensagens recentes ({vistas_n} de {total_n})" if total_n else "Mensagens recentes"
            partes.append({"nome": rotulo, "tokens": recentes})
        if resumo:
            partes.append({"nome": "Resumo das mensagens antigas", "tokens": resumo})
        if reservado:
            partes.append({"nome": "Reservado pelo sistema", "tokens": reservado, "reserva": True})
        categorias.append({"chave": "historico", "nome": "Histórico da conversa",
                           "tokens": tokens_hist, "detalhes": partes})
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
