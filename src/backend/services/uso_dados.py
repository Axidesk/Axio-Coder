"""O que o Axio injeta no prompt e o que ele guarda em cache - para a aba Uso de dados."""

import json
import os
import re
import shutil
import threading
import time
import unicodedata

from src.backend.config import APP_ROOT, caminho_data
from src.backend.services import materiais, preferencias
from src.backend.services.settings import atualizar_settings, load_settings
from src.backend.services.transferencia import ancestral_existente
from src.backend.state import estado


def _pasta_do_estado_do_projeto(nome):
    from src.backend.state import caminho_estado_projeto
    return caminho_estado_projeto(nome) or os.path.join(APP_ROOT, ".axio", nome)


PASTAS = (
    ("anexos", "Imagens anexadas no chat", "Imagens que você colou no chat.", lambda: _pasta_do_estado_do_projeto("anexos")),
    ("prints", "Prints das ferramentas", "Prints que as ferramentas tiraram.", lambda: _pasta_do_estado_do_projeto("prints")),
    ("imagens", "Imagens geradas", "Imagens feitas por IA.", lambda: os.path.join(materiais.raiz_do_material(), "imagens")),
    ("pesquisas", "Pesquisas salvas", "Textos das buscas na web.", lambda: os.path.join(materiais.raiz_do_material(), "pesquisas")),
    ("videos", "Vídeos gerados", "Vídeos feitos por IA.", lambda: os.path.join(materiais.raiz_do_material(), "videos")),
    ("capturas", "Capturas", "Capturas de prova do projeto.", lambda: os.path.join(materiais.raiz_do_material(), "capturas")),
    ("gravacoes", "Gravações", "Gravações de tela.", lambda: os.path.join(materiais.raiz_do_material(), "gravacoes")),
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


LIXEIRA = os.path.join(APP_ROOT, ".axio", "_limpeza")

PASTAS_GLOBAIS = (
    ("cache_modelos", "Modelos em cache", "Cache de modelos e indexação de IA do Axio.", lambda: caminho_data("cache_modelos")),
    ("lixeira", "Lixeira", "Ficheiros apagados à espera de saída.", lambda: LIXEIRA),
)


def _apagar_ficheiro_a_ficheiro(caminho):
    ficheiros = 0
    total = 0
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


def _apagar_em_segundo_plano(alvo):
    shutil.rmtree(alvo, ignore_errors=True)


def _recolher_lixeira():
    if not os.path.isdir(LIXEIRA):
        return
    for nome in os.listdir(LIXEIRA):
        threading.Thread(target=_apagar_em_segundo_plano, args=(os.path.join(LIXEIRA, nome),), daemon=True).start()


def _limpar_pasta(caminho):
    try:
        if not os.path.isdir(caminho) or not os.listdir(caminho):
            return 0, 0
    except OSError:
        return 0, 0
    ficheiros, total = _medir_pasta(caminho)
    _recolher_lixeira()
    try:
        os.makedirs(LIXEIRA, exist_ok=True)
        destino = os.path.join(LIXEIRA, f"{os.path.basename(caminho.rstrip(os.sep))}_{int(time.time() * 1000)}")
        os.rename(caminho, destino)
    except OSError:
        return _apagar_ficheiro_a_ficheiro(caminho)
    try:
        os.makedirs(caminho, exist_ok=True)
    except OSError:
        pass
    threading.Thread(target=_apagar_em_segundo_plano, args=(destino,), daemon=True).start()
    return ficheiros, total


PADRAO = {
    "usar_historico": True,
    "usar_preferencias": True,
    "usar_preferencias_projeto": True,
    "usar_glossario": True,
    "usar_conhecimento": True,
    "teto_gemini": 30000,
    "teto_deepseek": 74000,
}

MODELOS = {
    "deepseek": {"nome": "DeepSeek", "chave": "teto_deepseek", "min": 8000, "max": 600000, "padrao": 74000},
    "gemini": {"nome": "Gemini", "chave": "teto_gemini", "min": 8000, "max": 900000, "padrao": 30000},
}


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
    base["usar_historico"] = bool(base["usar_historico"])
    base["usar_preferencias"] = bool(base["usar_preferencias"])
    base["usar_preferencias_projeto"] = bool(base["usar_preferencias_projeto"])
    base["usar_glossario"] = bool(base["usar_glossario"])
    base["usar_conhecimento"] = bool(base["usar_conhecimento"])
    for info in MODELOS.values():
        chave = info["chave"]
        try:
            base[chave] = max(info["min"], min(int(base[chave]), info["max"]))
        except (TypeError, ValueError):
            base[chave] = PADRAO[chave]
    return base


def teto_do_modelo(modelo):
    return opcoes()[MODELOS[modelo]["chave"]]


_cache_hist = {}
_cache_tokens_por_texto = {}


def _tokens_do_texto(texto):
    achado = _cache_tokens_por_texto.get(texto)
    if achado is not None:
        return achado
    from src.backend.ai.context import contar_tokens
    valor = contar_tokens(texto)
    if len(_cache_tokens_por_texto) > 4000:
        _cache_tokens_por_texto.clear()
    _cache_tokens_por_texto[texto] = valor
    return valor


def _contar_conversas(area_chave=None):
    from src.backend.services.historico_chat import caminho_do_historico
    try:
        return 1 if os.path.isfile(caminho_do_historico(_area_das_opcoes(area_chave))) else 0
    except OSError:
        return 0


def _medir_historico(chave):
    from src.backend.ai.context import contar_tokens, texto_completo_de_content
    from src.backend.services.historico_chat import caminho_do_historico

    hist = estado.get("historico_chat", []) or []
    if hist:
        textos = [texto_completo_de_content(c) for c in hist]
        assinatura = (chave, "mem", len(textos), sum(len(t) for t in textos), textos[-1][-64:] if textos else "")
    else:
        try:
            caminho = caminho_do_historico(chave)
            info = os.stat(caminho)
            assinatura = (chave, "disco", info.st_mtime_ns, info.st_size)
            with open(caminho, "r", encoding="utf-8") as f:
                msgs = (json.load(f) or {}).get("mensagens") or []
            textos = [str((m or {}).get("text") or "") for m in msgs]
        except Exception:
            return 0, 0, []
    if _cache_hist.get("assinatura") == assinatura:
        return _cache_hist["mensagens"], _cache_hist["tokens"], _cache_hist["por_mensagem"]
    por_mensagem = [_tokens_do_texto(t) for t in textos]
    tokens = sum(por_mensagem)
    _cache_hist.update({"assinatura": assinatura, "mensagens": len(textos), "tokens": tokens,
                        "por_mensagem": por_mensagem})
    return len(textos), tokens, por_mensagem


def resumo_do_historico(chave_area=None):
    area = chave_area or _area_das_opcoes()
    mensagens, tokens, _ = _medir_historico(area)
    return {"mensagens": mensagens, "tokens": tokens, "conversas": _contar_conversas(area)}


def _historico_do_contexto(area_chave):
    hist = estado.get("historico_chat") or []
    if hist:
        return hist
    try:
        from google.genai import types
        from src.backend.services.historico_chat import caminho_do_historico
        with open(caminho_do_historico(area_chave), "r", encoding="utf-8") as f:
            msgs = (json.load(f) or {}).get("mensagens") or []
    except Exception:
        return []
    return [types.Content(role=(m or {}).get("role") or "user",
                          parts=[types.Part.from_text(text=(m or {}).get("text") or "")])
            for m in msgs]


def _vista_do_modelo(chave_modelo, area_chave, mensagens_hist, por_mensagem, mensagens_estimadas, alvo):
    from src.backend.ai.context import _carregar_resumos_do_disco, contar_tokens
    cache = estado.get("resumos_do_historico")
    if not isinstance(cache, dict) or not cache:
        hist_ctx = _historico_do_contexto(area_chave)
        carregado = _carregar_resumos_do_disco(hist_ctx) if hist_ctx else {}
        if carregado:
            estado["resumos_do_historico"] = carregado
            cache = carregado
    guardado = (cache or {}).get(chave_modelo) or {}
    resumo = guardado.get("resumo") or ""
    ate = int(guardado.get("ate") or 0)
    if resumo and 0 < ate < mensagens_hist:
        mensagens_vista = mensagens_hist - ate
        tokens_resumo = contar_tokens(resumo)
        tokens_recentes = sum(por_mensagem[-mensagens_vista:]) if mensagens_vista else 0
        if tokens_recentes + tokens_resumo <= alvo:
            return mensagens_vista, tokens_recentes, tokens_resumo
    tokens_recentes = sum(por_mensagem[-mensagens_estimadas:]) if mensagens_estimadas else 0
    return mensagens_estimadas, tokens_recentes, 0


def _retrato_das_pastas(lista):
    saida = []
    for chave, rotulo, descricao, caminho_fn in lista:
        caminho = caminho_fn()
        f, b = _medir_pasta(caminho)
        saida.append({"chave": chave, "rotulo": rotulo, "descricao": descricao, "ficheiros": f,
                      "mb": round(b / (1024 * 1024), 2),
                      "local": caminho,
                      "caminho": ancestral_existente(caminho),
                      "selecionar": False})
    return saida


def vista_do_modelo(chave_modelo, area_chave=None, cfg=None, medido=None, conversas=None):
    """O historico que este modelo recebe e quanto do teto fica reservado."""
    from src.backend.ai.context import alvo_do_historico, espaco_das_recentes, recentes_que_cabem

    info = MODELOS[chave_modelo]
    if cfg is None:
        cfg = opcoes()
    if area_chave is None:
        from src.backend.state import chave_do_workspace
        area_chave = chave_do_workspace()
    if medido is None:
        medido = _medir_historico(area_chave)
    if conversas is None:
        conversas = _contar_conversas(area_chave)
    mensagens_hist, tokens_hist, por_mensagem = medido
    teto = cfg.get(info["chave"], info["padrao"])
    no_teto = tokens_hist > teto
    tokens_resumo = 0
    if no_teto:
        mensagens_vista, tokens_recentes, tokens_resumo = _vista_do_modelo(
            chave_modelo, area_chave, mensagens_hist, por_mensagem,
            recentes_que_cabem(por_mensagem, espaco_das_recentes(teto)), alvo_do_historico(teto))
        tokens_vista = tokens_recentes + tokens_resumo
    else:
        mensagens_vista = mensagens_hist
        tokens_recentes = tokens_hist
        tokens_vista = tokens_hist
    reservado = max(0, teto - tokens_vista)
    return {
        "id": chave_modelo,
        "nome": info["nome"],
        "chave": info["chave"],
        "teto": teto,
        "min": info["min"],
        "max": info["max"],
        "padrao": info["padrao"],
        "reservado": reservado,
        "historico": {
            "mensagens": mensagens_vista,
            "mensagens_total": mensagens_hist,
            "tokens": tokens_vista,
            "tokens_recentes": tokens_recentes,
            "tokens_resumo": tokens_resumo,
            "total": tokens_hist,
            "no_teto": no_teto,
            "conversas": conversas,
        },
    }


_ARQUIVOS_DO_HISTORICO = {}


def _kb_do_intervalo(mensagens, de, ate):
    return round(sum(len(str((m or {}).get("text") or "")) for m in mensagens[de:ate]) / 1024, 1)


def arquivos_do_historico(area_chave=None):
    from src.backend.services.historico_chat import caminho_do_historico, preencher_tarefas

    chave = _area_das_opcoes(area_chave)
    caminho = caminho_do_historico(chave)
    try:
        info = os.stat(caminho)
    except OSError:
        return []
    marca = (caminho, info.st_mtime_ns, info.st_size)
    guardado = _ARQUIVOS_DO_HISTORICO.get(caminho)
    if guardado is not None and guardado[0] == marca:
        return guardado[1]
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            dados = json.load(fh) or {}
    except Exception:
        return []
    if not dados.get("tarefas_retroativas") and dados.get("mensagens"):
        preencher_tarefas(chave)
        try:
            with open(caminho, "r", encoding="utf-8") as fh:
                dados = json.load(fh) or {}
            info = os.stat(caminho)
            marca = (caminho, info.st_mtime_ns, info.st_size)
        except Exception:
            pass
    mensagens = dados.get("mensagens") or []
    total = len(mensagens)
    tarefas = [t for t in (dados.get("tarefas") or []) if isinstance(t, dict)]
    tarefas.sort(key=lambda t: int(t.get("ate") or 0))
    lista = []
    for tarefa in tarefas:
        de = max(0, min(total, int(tarefa.get("de") or 0)))
        ate = max(de, min(total, int(tarefa.get("ate") or 0)))
        if ate <= de:
            continue
        commit = str(tarefa.get("commit") or "")
        data = str(tarefa.get("data") or "")
        nome = str(tarefa.get("nome") or "Tarefa")
        lista.append({
            "chave": str(tarefa.get("id") or f"tarefa-{ate}"),
            "nome": nome + (" - " + data if data else ""),
            "titulo": str(tarefa.get("titulo") or ""),
            "data": data,
            "mensagens": ate - de,
            "kb": _kb_do_intervalo(mensagens, de, ate),
            "commit": commit[:7] if commit else "",
            "commit_nome": str(tarefa.get("commit_nome") or ""),
            "de": de,
            "ate": ate,
            "atual": ate >= total,
        })
    lista.reverse()
    primeiro = min([f["de"] for f in lista], default=total)
    if primeiro > 0:
        lista.append({
            "chave": "anterior",
            "nome": "Conversa anterior",
            "titulo": "",
            "data": "",
            "mensagens": primeiro,
            "kb": _kb_do_intervalo(mensagens, 0, primeiro),
            "commit": "",
            "commit_nome": "",
            "de": 0,
            "ate": primeiro,
            "atual": False,
        })
    _ARQUIVOS_DO_HISTORICO[caminho] = (marca, lista)
    return lista


def retrato():
    from src.backend.services.mapa_contexto import mapa_do_contexto
    from src.backend.state import chave_do_workspace, workspace_atual

    area_chave = chave_do_workspace()
    medido = _medir_historico(area_chave)
    pastas = _retrato_das_pastas(PASTAS)
    pastas_globais = _retrato_das_pastas(PASTAS_GLOBAIS)
    conversas = _contar_conversas(area_chave)
    cfg = opcoes()
    modelos = [vista_do_modelo(chave_modelo, area_chave, cfg, medido, conversas) for chave_modelo in MODELOS]
    mensagens_hist, tokens_hist, _por_mensagem = medido
    area = workspace_atual()
    return {
        "ok": True,
        "area": {"chave": area_chave, "nome": area.nome or area_chave},
        "modelos": modelos,
        "historico": {"mensagens": mensagens_hist, "tokens": tokens_hist, "conversas": conversas,
                      "descricao": "A conversa guardada desta área, que todos os modelos leem."},
        "pastas": pastas,
        "pastas_globais": pastas_globais,
        "arquivos_do_historico": arquivos_do_historico(area_chave),
        "mapa": mapa_do_contexto(),
    }


def aquecer():
    try:
        retrato()
    except Exception:
        pass
    from src.backend.services.mapa_contexto import aquecer as aquecer_mapa
    try:
        aquecer_mapa()
    except Exception:
        pass


def aquecer_em_segundo_plano(porta=0, espera=1.0):
    from src.backend.services.aquecimento import depois_do_arranque
    return depois_do_arranque(porta, aquecer, espera=espera, nome="uso-de-dados")


def definir(chave, valor, chave_area=None):
    if chave not in PADRAO:
        raise ValueError("chave desconhecida")
    limites = next((info for info in MODELOS.values() if info["chave"] == chave), None)
    if limites:
        try:
            numero = int(float(valor))
        except (TypeError, ValueError):
            raise ValueError("valor invalido")
        valor = max(limites["min"], min(numero, limites["max"]))
    else:
        valor = bool(valor)
    atualizar_settings({"dados_por_area": {_area_das_opcoes(chave_area): {chave: valor}}})
    return True


def limpar(chave):
    for c, _rotulo, caminho_fn in PASTAS + PASTAS_GLOBAIS:
        if c == chave:
            f, b = _limpar_pasta(caminho_fn())
            return {"ok": True, "ficheiros": f, "mb": round(b / (1024 * 1024), 2)}
    raise ValueError("pasta desconhecida")


CAMPOS_DO_GLOSSARIO = ("termo", "identificador", "arquivo", "aliases", "descricao", "detalhe")


def texto_das_preferencias(escopo="global"):
    """Texto editavel: areas '## CATEGORIA' e, dentro, '### TITULO - dd/mm/aaaa'."""
    blocos = []
    for categoria, itens in preferencias.areas_por_categoria(preferencias.carregar(escopo)["itens"]):
        linhas = [f"## {categoria}"]
        for item in itens:
            corpo = (item.get("texto") or "").strip()
            titulo = preferencias.titulo_de(item)
            data = preferencias.data_de(item)
            cabeca = f"{titulo} - {data}" if data else titulo
            linhas.append(f"### {cabeca}\n{corpo}")
        blocos.append("\n\n".join(linhas))
    return "\n\n".join(blocos)


def _slug_do_titulo(titulo):
    texto = unicodedata.normalize("NFKD", str(titulo or "")).encode("ascii", "ignore").decode("ascii")
    texto = re.sub(r"[^a-zA-Z0-9]+", "-", texto).strip("-").lower()
    return texto or "preferencia"


def _ler_preferencias_do_texto(texto):
    itens = []
    categoria = ""
    titulo = None
    linhas = []

    def fechar():
        if titulo is None:
            return
        corpo = "\n".join(linhas).strip()
        if not corpo:
            raise ValueError(f"a preferencia '{titulo}' esta sem texto")
        itens.append((categoria, titulo.strip(), corpo))

    for bruta in (texto or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        grupo = re.match(r"^####\s+(.*?\S)\s*####\s*$", bruta) or re.match(r"^##(?!#)\s+(.*\S)\s*$", bruta)
        if grupo:
            fechar()
            titulo = None
            linhas = []
            categoria = grupo.group(1).strip().upper()
            continue
        achado = re.match(r"^###\s+(.*\S)\s*$", bruta) or re.match(r"^##\s+(.*\S)\s*$", bruta)
        if achado:
            fechar()
            cabeca = re.sub(r"\s+-\s+\d{2}/\d{2}/\d{4}\s*$", "", achado.group(1).strip()).strip()
            titulo = cabeca
            linhas = []
            continue
        if titulo is None:
            if bruta.strip():
                raise ValueError("cada preferencia comeca por uma linha '### TITULO - dd/mm/aaaa' (a area vai numa linha '## NOME' acima)")
            continue
        linhas.append(bruta)
    fechar()
    if not itens:
        raise ValueError("nenhuma preferencia encontrada: cada uma comeca por uma linha '### TITULO - dd/mm/aaaa'")
    vistas = set()
    for _cat, nome, _corpo in itens:
        if nome.lower() in vistas:
            raise ValueError(f"a preferencia '{nome}' aparece duas vezes")
        vistas.add(nome.lower())
    return itens


def gravar_preferencias_do_texto(texto, escopo="global"):
    novos = _ler_preferencias_do_texto(texto)
    antigos = preferencias.carregar(escopo)["itens"]
    por_titulo = {preferencias.titulo_de(i).lower(): i for i in antigos}
    por_area = {(i.get("area") or "").strip().lower(): i for i in antigos}
    agora = time.strftime("%Y-%m-%d %H:%M:%S")
    usadas = set()
    saida = []
    for categoria, titulo, corpo in novos:
        antigo = por_titulo.get(titulo.lower()) or por_area.get(titulo.lower())
        if antigo:
            area = (antigo.get("area") or "").strip().lower()
            cat = categoria or preferencias.categoria_de(antigo)
            igual = ((antigo.get("texto") or "").strip() == corpo
                     and preferencias.titulo_de(antigo) == titulo.upper()
                     and preferencias.categoria_de(antigo) == cat)
            if igual:
                saida.append(antigo)
            else:
                novo = dict(antigo)
                novo["titulo"] = titulo.upper()
                novo["categoria"] = cat
                novo["texto"] = corpo
                novo["atualizado"] = agora
                saida.append(novo)
        else:
            base = _slug_do_titulo(titulo)
            area = base
            n = 2
            while area in usadas or area in por_area:
                area = f"{base}-{n}"
                n += 1
            saida.append({"area": area, "titulo": titulo.upper(), "categoria": categoria or "OUTROS",
                          "texto": corpo, "atualizado": agora})
        usadas.add(area)
    preferencias.substituir(saida, escopo)
    return len(saida)


def texto_do_glossario():
    """Texto editavel por areas: '## AREA' e, em cada uma, '### TERMO n: nome - dd/mm/aaaa' (n reinicia na area)."""
    from src.backend.memory.glossary import load_glossary, areas_do_glossario
    blocos = []
    for categoria, termos in areas_do_glossario(load_glossary().get("termos", [])):
        linhas_da_area = [f"## {categoria}"]
        for numero, entrada in enumerate(termos, 1):
            local = entrada.get("localizacao")
            arquivo = local.get("arquivo") if isinstance(local, dict) else ""
            cabeca = f"### TERMO {numero}: {entrada.get('termo') or ''}"
            data = _data_do_glossario(entrada)
            if data:
                cabeca += f" - {data}"
            linhas = [cabeca, f"identificador: {entrada.get('identificador') or ''}"]
            if arquivo:
                linhas.append(f"arquivo: {arquivo}")
            aliases = entrada.get("aliases") or []
            if aliases:
                linhas.append("aliases: " + ", ".join(str(a) for a in aliases))
            descricao = " ".join(str(entrada.get("descricao") or "").split())
            if descricao:
                linhas.append(f"descricao: {descricao}")
            detalhe = " ".join(str(entrada.get("detalhe") or "").split())
            if detalhe:
                linhas.append(f"detalhe: {detalhe}")
            linhas_da_area.append("\n".join(linhas))
        blocos.append("\n\n".join(linhas_da_area))
    return "\n\n".join(blocos)


def _atualizado_do_glossario(entrada):
    bruto = str(entrada.get("atualizado") or "")
    if len(bruto) >= 10 and bruto[4] == "-" and bruto[7] == "-":
        return bruto
    local = entrada.get("localizacao")
    conferido = local.get("conferido") if isinstance(local, dict) else None
    if isinstance(conferido, (list, tuple)) and conferido:
        try:
            return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(float(conferido[0])))
        except (TypeError, ValueError, OSError):
            return ""
    return ""


def _data_do_glossario(entrada):
    bruto = _atualizado_do_glossario(entrada)
    if len(bruto) >= 10:
        return f"{bruto[8:10]}/{bruto[5:7]}/{bruto[0:4]}"
    return ""


def _ler_glossario_do_texto(texto):
    registos = []
    atual = {}
    ultimo = None
    categoria = ""
    for bruta in (texto or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if not bruta.strip():
            if atual:
                registos.append(atual)
                atual = {}
                ultimo = None
            continue
        grupo = re.match(r"^####\s+(.*?\S)\s*####\s*$", bruta) or re.match(r"^##(?!#)\s+(.*\S)\s*$", bruta)
        if grupo:
            if atual:
                registos.append(atual)
                atual = {}
                ultimo = None
            categoria = grupo.group(1).strip().upper()
            continue
        cabeca = re.match(r"^(?:###\s*)?termo\s*\d*\s*:\s*(.*)$", bruta, re.IGNORECASE)
        if cabeca:
            if "termo" in atual:
                raise ValueError("o campo 'termo' repete-se num termo")
            atual["termo"] = re.sub(r"\s+-\s+\d{2}/\d{2}/\d{4}\s*$", "", cabeca.group(1).strip()).strip()
            if categoria:
                atual["categoria"] = categoria
            ultimo = "termo"
            continue
        par = re.match(r"^([A-Za-z_]+)\s*:\s*(.*)$", bruta)
        if par and par.group(1).lower() in CAMPOS_DO_GLOSSARIO:
            campo = par.group(1).lower()
            if campo in atual:
                raise ValueError(f"o campo '{campo}' repete-se num termo")
            atual[campo] = par.group(2).strip()
            ultimo = campo
            continue
        if ultimo is None:
            raise ValueError(f"linha fora de um campo: '{bruta.strip()[:60]}' (use 'termo: ...')")
        atual[ultimo] = (atual[ultimo] + " " + bruta.strip()).strip()
    if atual:
        registos.append(atual)
    vistas = set()
    saida = []
    for registo in registos:
        termo = (registo.get("termo") or "").strip()
        ident = (registo.get("identificador") or "").strip()
        if not termo:
            raise ValueError("ha um termo sem a linha 'termo: ...'")
        if not ident:
            raise ValueError(f"o termo '{termo}' esta sem identificador")
        chave = termo.lower()
        if chave in vistas:
            raise ValueError(f"o termo '{termo}' aparece duas vezes")
        vistas.add(chave)
        aliases = [a.strip() for a in (registo.get("aliases") or "").split(",") if a.strip()]
        entrada = {"termo": termo, "aliases": aliases, "identificador": ident,
                   "descricao": (registo.get("descricao") or "").strip(),
                   "detalhe": (registo.get("detalhe") or "").strip()}
        if registo.get("categoria"):
            entrada["categoria"] = registo["categoria"]
        arquivo = (registo.get("arquivo") or "").strip()
        if arquivo:
            entrada["localizacao"] = {"arquivo": arquivo}
        saida.append(entrada)
    return saida


def gravar_glossario_do_texto(texto):
    from src.backend.memory.glossary import load_glossary, save_glossary, categoria_do_termo
    novos = _ler_glossario_do_texto(texto)
    atual = load_glossary()
    anteriores = {}
    agora = time.strftime("%Y-%m-%d %H:%M:%S")
    for entrada in atual.get("termos", []):
        anteriores[(entrada.get("termo") or "").strip().lower()] = entrada
    saida = []
    for entrada in novos:
        antigo = anteriores.get(entrada["termo"].lower())
        if not entrada.get("categoria"):
            entrada["categoria"] = (antigo or {}).get("categoria") or categoria_do_termo(antigo or entrada)
        if antigo and antigo.get("identificador") == entrada["identificador"]:
            local = antigo.get("localizacao")
            if isinstance(local, dict):
                novo_arquivo = (entrada.get("localizacao") or {}).get("arquivo")
                if novo_arquivo and local.get("arquivo") != novo_arquivo:
                    entrada["localizacao"] = {"arquivo": novo_arquivo}
                else:
                    entrada["localizacao"] = local
            igual = (" ".join((antigo.get("descricao") or "").split()) == entrada.get("descricao", "")
                     and " ".join((antigo.get("detalhe") or "").split()) == entrada.get("detalhe", "")
                     and (antigo.get("aliases") or []) == entrada.get("aliases", [])
                     and categoria_do_termo(antigo) == entrada["categoria"])
            entrada["atualizado"] = _atualizado_do_glossario(antigo) if igual else agora
        else:
            entrada["atualizado"] = agora
        saida.append(entrada)
    dados = dict(atual) if isinstance(atual, dict) else {}
    dados["termos"] = saida
    save_glossary(dados)
    return len(saida)


_CACHE_TEXTOS = {}


def _assinatura_do_arquivo(caminho):
    try:
        st = os.stat(caminho)
        return (st.st_mtime_ns, st.st_size)
    except OSError:
        return None


def _texto_com_cache(chave, caminho, montar):
    assinatura = _assinatura_do_arquivo(caminho)
    guardado = _CACHE_TEXTOS.get(chave)
    if guardado is not None and guardado[0] == assinatura:
        return guardado[1]
    texto = montar()
    _CACHE_TEXTOS[chave] = (assinatura, texto)
    return texto


def _ler_texto_do_arquivo(caminho):
    try:
        with open(caminho, "r", encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def _mensagens_do_historico_editado(texto):
    try:
        dados = json.loads(texto)
    except ValueError as erro:
        raise ValueError("JSON inválido: " + str(erro))
    if not isinstance(dados, dict):
        raise ValueError("O histórico tem de ser um objeto JSON com a chave 'mensagens'.")
    mensagens = dados.get("mensagens")
    if not isinstance(mensagens, list):
        raise ValueError("O histórico precisa de uma lista 'mensagens'.")
    for indice, item in enumerate(mensagens, 1):
        if not isinstance(item, dict):
            raise ValueError(f"A mensagem {indice} não é um objeto.")
        papel = item.get("role") or "user"
        if papel not in ("user", "model"):
            raise ValueError(f"A mensagem {indice} tem um role desconhecido: {papel}.")
        if not isinstance(item.get("text"), str):
            raise ValueError(f"A mensagem {indice} não tem texto.")
    return {"mensagens": mensagens, "tarefas": dados.get("tarefas")}


def _gravar_historico_do_texto(texto):
    from google.genai import types
    from src.backend.services.historico_chat import substituir
    from src.backend.state import workspace_atual

    ws = workspace_atual()
    if ws is not None and ws.turno_esta_ocupado():
        raise ValueError("Há uma rodada a correr: edite o histórico quando ela terminar.")
    editado = _mensagens_do_historico_editado(texto)
    mensagens = editado["mensagens"]
    chave = _area_das_opcoes()
    total = substituir(chave, estado.get("pasta_raiz") or "", mensagens, editado.get("tarefas"))
    _CACHE_TEXTOS.pop(("historico", chave), None)
    if ws is not None:
        ws.dados["historico_chat"] = [
            types.Content(role=(m.get("role") or "user"), parts=[types.Part.from_text(text=m["text"])])
            for m in mensagens if (m.get("text") or "").strip()
        ]
        ws.dados["resumos_do_historico"] = {}
    return total


def texto_editavel(qual):
    if qual == "preferencias":
        return _texto_com_cache(("preferencias", "global"), preferencias.caminho("global"),
                                lambda: texto_das_preferencias("global"))
    if qual == "preferencias_projeto":
        return _texto_com_cache(("preferencias", "projeto"), preferencias.caminho("projeto"),
                                lambda: texto_das_preferencias("projeto"))
    if qual == "glossario":
        from src.backend.memory.glossary import caminho_do_glossario
        return _texto_com_cache(("glossario",), caminho_do_glossario(), texto_do_glossario)
    if qual == "historico":
        from src.backend.services.historico_chat import caminho_do_historico
        chave = _area_das_opcoes()
        caminho = caminho_do_historico(chave)
        return _texto_com_cache(("historico", chave), caminho, lambda: _ler_texto_do_arquivo(caminho))
    raise ValueError("texto desconhecido")


def gravar_texto_editavel(qual, texto):
    if qual == "preferencias":
        _CACHE_TEXTOS.pop(("preferencias", "global"), None)
        return gravar_preferencias_do_texto(texto, "global")
    if qual == "preferencias_projeto":
        _CACHE_TEXTOS.pop(("preferencias", "projeto"), None)
        return gravar_preferencias_do_texto(texto, "projeto")
    if qual == "glossario":
        _CACHE_TEXTOS.pop(("glossario",), None)
        return gravar_glossario_do_texto(texto)
    if qual == "historico":
        return _gravar_historico_do_texto(texto)
    raise ValueError("texto desconhecido")
