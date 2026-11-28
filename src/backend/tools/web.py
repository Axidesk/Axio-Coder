import html as html_lib
import json
import os
import re
import time
from urllib.parse import urlparse

from src.backend.config import APP_ROOT, caminho_data
from src.backend.services import busca_deepseek, paginas_web
from src.backend.state import emit_event, estado
from src.backend.tools.registry import register

_tavily_client = None
_tavily_client_key = None

def _get_tavily_api_key():
    try:
        from src.backend.services.settings import load_settings
        return (load_settings().get("tavily") or {}).get("api_key", "") or os.getenv("TAVILY_API_KEY", "")
    except Exception:
        return os.getenv("TAVILY_API_KEY", "")

def tavily_configurada():
    if not _get_tavily_api_key():
        return False
    try:
        from src.backend.services.settings import load_settings
        tv = (load_settings().get("tavily") or {})
    except Exception:
        tv = {}
    if "enabled" in tv:
        return bool(tv.get("enabled"))
    return True

def _get_tavily_client():
    global _tavily_client, _tavily_client_key
    api_key = _get_tavily_api_key()
    if not api_key:
        _tavily_client = None
        _tavily_client_key = None
        return None
    if _tavily_client is not None and _tavily_client_key == api_key:
        return _tavily_client
    from tavily import TavilyClient
    _tavily_client = TavilyClient(api_key=api_key)
    _tavily_client_key = api_key
    return _tavily_client

_NOMES_DOS_PROVEDORES = {"tavily": "Tavily", "deepseek": "DeepSeek"}
_FALHAS_RECENTES = {}
_VALIDADE_DA_FALHA = 6 * 3600
_SINAIS_DE_BLOQUEIO = (
    "usage limit", "quota", "exceeds your plan", "insufficient balance",
    "unauthorized", "invalid api key", "401", "402", "403", "429", "432",
)

def _falha_definitiva(erro):
    """A falha que nao vale a pena repetir na proxima busca: cota gasta, chave recusada."""
    texto = str(erro or "").lower()
    return any(sinal in texto for sinal in _SINAIS_DE_BLOQUEIO)

def _em_falha(provedor):
    quando = _FALHAS_RECENTES.get(provedor)
    return bool(quando and time.time() - quando < _VALIDADE_DA_FALHA)

def busca_configurada():
    """Existe pelo menos um provedor de busca pronto a usar."""
    return tavily_configurada() or busca_deepseek.configurada()

def _ordem_dos_provedores():
    """Provedores a tentar, com o preferido em primeiro e o outro como rede."""
    from src.backend.services.settings import provedor_de_busca
    prontos = []
    if tavily_configurada():
        prontos.append("tavily")
    if busca_deepseek.configurada():
        prontos.append("deepseek")
    preferido = provedor_de_busca()
    if preferido in prontos:
        prontos = [preferido] + [p for p in prontos if p != preferido]
    return [p for p in prontos if not _em_falha(p)] + [p for p in prontos if _em_falha(p)]

def _nomes_dos_provedores(lista):
    return ", ".join(_NOMES_DOS_PROVEDORES.get(p, p) for p in lista if p)

DOMINIOS_OFICIAIS = (
    "developer.mozilla.org", "docs.python.org", "nodejs.org", "pypi.org", "npmjs.com",
    "learn.microsoft.com", "developer.apple.com", "developer.android.com", "w3.org",
    "ietf.org", "rfc-editor.org", "sqlite.org", "kubernetes.io", "git-scm.com",
    "kernel.org", "rust-lang.org", "go.dev", "php.net", "ruby-lang.org", "docker.com",
    "postgresql.org", "mysql.com", "mongodb.com", "redis.io", "readthedocs.io",
    "buildingsmart.org", "iso.org", "iec.ch", "arxiv.org", "doi.org",
)

DOMINIOS_DE_CODIGO = (
    "github.com", "githubusercontent.com", "github.io", "gist.github.com",
    "gitlab.com", "bitbucket.org", "codeberg.org", "gitea.com", "sourceforge.net",
    "sr.ht", "gitee.com",
)

DOMINIOS_FRACOS = (
    "linkedin.com", "medium.com", "dev.to", "blogspot.", "wordpress.com", "quora.com",
    "reddit.com", "csdn.net", "juejin.cn", "zhihu.com", "qiita.com", "zenn.dev",
    "cnblogs.com", "segmentfault.com", "tutorialspoint.com", "javatpoint.com",
    "geeksforgeeks.org", "w3schools.com", "programiz.com", "bilibili.com", "scribd.com",
    "slideshare.net",
)

ETIQUETAS_DE_FONTE = {
    "oficial": "OFICIAL",
    "codigo": "REPOSITORIO",
    "comunidade": "COMUNIDADE",
    "blog": "BLOG (fonte fraca)",
    "outra": "NAO CLASSIFICADA (verificar origem)",
}

def _dominio(url):
    return (urlparse(url or "").netloc or "").lower().removeprefix("www.")

def _nivel_da_fonte(url):
    """Confianca da fonte: oficial, codigo, comunidade, blog ou outra (nao classificada)."""
    dominio = _dominio(url)
    if not dominio:
        return "outra"
    if dominio.startswith(("docs.", "developer.", "learn.")):
        return "oficial"
    if dominio.startswith("blog."):
        return "blog"
    if any(d in dominio for d in DOMINIOS_OFICIAIS):
        return "oficial"
    if any(d in dominio for d in DOMINIOS_DE_CODIGO):
        return "codigo"
    if "stackexchange" in dominio or dominio.startswith("stackoverflow."):
        return "comunidade"
    if any(d in dominio for d in DOMINIOS_FRACOS):
        return "blog"
    return "outra"

def _lista_de_dominios(texto):
    limpos = []
    for bruto in re.split(r"[,;\s]+", texto or ""):
        bruto = bruto.strip().lower()
        if not bruto:
            continue
        dominio = (urlparse(bruto if "//" in bruto else "//" + bruto).netloc or bruto).strip("/")
        dominio = dominio.removeprefix("www.")
        if dominio and dominio not in limpos:
            limpos.append(dominio)
    return limpos

def _aviso_de_fontes(niveis):
    """Aviso quando NENHUMA fonte e oficial ou repositorio: refazer na fonte primaria.

    Fonte nao classificada conta como fraca: cair fora das tabelas nao e atestado de
    confianca, e um blog aleatorio nao se distingue de um site serio sem a etiqueta.
    """
    if not niveis or any(n in ("oficial", "codigo") for n in niveis):
        return ""
    return (
        "\n⚠️ NENHUMA fonte oficial ou repositorio entre as encontradas.\n"
        "Nao afirme facto tecnico a partir destas fontes: repita a pesquisa com 'dominios' apontado\n"
        "a documentacao oficial (ex: dominios=\"docs.python.org\") ou use 'url_especifica' na pagina oficial.\n"
    )

def _motivo_da_falha(resultado):
    """Diz PORQUE uma extracao nao trouxe nada, em vez de responder so 'nenhum resultado'."""
    if not resultado:
        return "a API nao devolveu resposta"
    falhas = resultado.get("failed_results") or []
    if falhas:
        return "; ".join(
            f"{f.get('url', '?')}: {f.get('error', 'erro nao informado')}" for f in falhas
        )
    return "a API respondeu sem resultados e sem motivo declarado"

_BLOCOS_DE_NAVEGACAO = (
    ("Skip to content", "Repository files navigation"),
    ("Skip to content", "File metadata and controls"),
    ("Skip to content", "Footer"),
)

def _sem_navegacao_do_repositorio(conteudo):
    """Tira o menu do GitHub que vem agarrado ao README de qualquer repositorio.

    Medido a 2026-10-18: o README do GaussianSplats3D chegou precedido de metade da
    navegacao da pagina, e o conteudo util ficou escondido no meio disso. O corte so
    acontece quando o bloco e grande: numa pagina que apenas MENCIONE o texto, nada
    e removido.
    """
    texto = conteudo or ""
    for inicio, fim in _BLOCOS_DE_NAVEGACAO:
        abertura = texto.find(inicio)
        if abertura < 0:
            continue
        fecho = texto.find(fim, abertura)
        if fecho < 0 or fecho - abertura < 1500:
            continue
        texto = texto[:abertura] + texto[fecho:]
    return texto

def _conteudo_ilegivel(conteudo):
    """Detecta se o conteúdo extraído está ilegível/garbled (ex: Shiki, JS toggles).
    Retorna (bool, str): (é_ilegivel, motivo)"""
    if not conteudo or len(conteudo) < 50:
        return False, ""

    texto = conteudo.strip()
    if texto[:1] in "{[":
        try:
            json.loads(texto)
            return False, ""
        except (ValueError, TypeError):
            pass
    
    chars = len(conteudo)
    sem_urls = re.sub(r'https?://\S+', '', conteudo)
    base_espacos = len(sem_urls)
    densidade_espacos = sem_urls.count(' ') / base_espacos if base_espacos > 0 else 0
    
    tem_view_code = 'View Code' in conteudo or 'View Format' in conteudo
    tem_copy = 'Copy' in conteudo
    
    tags_html = conteudo.count('<span') + conteudo.count('<div') + conteudo.count('<code') + conteudo.count('</span>') + conteudo.count('</div>')
    densidade_tags = tags_html / (chars / 1000) if chars > 0 else 0
    
    trechos = conteudo[:5000]
    coladas = re.findall(r'[A-Za-z]{20,}', trechos)
    palavras_coladas = len(coladas)
    
    linhas = conteudo.split('\n')
    imports_duplicados = 0
    for linha in linhas:
        imports_na_linha = re.findall(r'import\s+\{[^}]+\}\s+from\s+["\'][^"\']+["\']', linha)
        if len(imports_na_linha) >= 3:
            imports_duplicados += 1
    
    jsx_garbled = len(re.findall(r'<\s+[A-Z][a-zA-Z]*\s*>?\s*[A-Z]', conteudo[:10000]))
    
    tags_duplicadas = len(re.findall(r'</?(\w+)\s*>?\s*</?\s*\1\s*>', conteudo[:10000]))
    
    motivos = []
    sinais_fortes = 0

    if densidade_espacos < 0.05:
        sinais_fortes += 1
        motivos.append(f"densidade de espaços muito baixa ({densidade_espacos:.1%})")

    if tem_view_code and tem_copy and densidade_espacos < 0.08:
        sinais_fortes += 1
        motivos.append("código colapsado atrás de toggle JS (View Code/Copy)")

    if densidade_tags > 15:
        sinais_fortes += 1
        motivos.append(f"alta densidade de tags HTML ({densidade_tags:.0f}/1k chars) — provável Shiki/syntax highlighter")

    if imports_duplicados >= 1:
        sinais_fortes += 1
        motivos.append(f"imports duplicados/colados ({imports_duplicados} linhas com 3+ imports) — Shiki garbled")

    if jsx_garbled >= 3:
        sinais_fortes += 1
        motivos.append(f"JSX corrompido ({jsx_garbled} tags com espaço após '<') — artefato Shiki")

    if tags_duplicadas >= 4:
        sinais_fortes += 1
        motivos.append(f"tags React duplicadas consecutivas ({tags_duplicadas} ocorrências) — Shiki garbled")

    tokens_analise = trechos.split() or [""]
    fracao_coladas = palavras_coladas / len(tokens_analise)
    if fracao_coladas >= 0.3:
        sinais_fortes += 1
        motivos.append(f"muitas palavras coladas ({palavras_coladas} sequências, {fracao_coladas:.0%} dos tokens)")

    if sinais_fortes > 0:
        return True, "; ".join(motivos)
    return False, ""


_EXTENSOES_DE_MIDIA = (
    ".mp4", ".webm", ".mov", ".mkv", ".avi",
    ".mp3", ".wav", ".ogg", ".m4a",
    ".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif",
)


def _enderecos_de_midia(texto):
    """Enderecos diretos de ficheiros de midia num texto.

    Uma busca devolve paginas, nao arquivos: pedir um video trazia listagens com o
    endereco do .mp4 enterrado no meio de menu e miniaturas em base64. Aqui os
    enderecos saem por extensao, numa lista curta.
    """
    urls = re.findall(r'https?://[^\s"\'<>()\[\]]+', texto or "")
    encontrados = []
    for url in urls:
        limpo = url.rstrip(".,;:!?)]}>")
        base = limpo.split("?")[0].lower()
        if base.endswith(_EXTENSOES_DE_MIDIA) and limpo not in encontrados:
            encontrados.append(limpo)
    return encontrados


def _texto_dos_blocos_de_codigo(conteudo, minimo_linhas=2):
    """Recupera o codigo que o markdown perdeu quando a pagina e renderizada por Shiki/Prism.

    O texto chega embaralhado e marcado como ilegivel - mas o codigo continua dentro
    das tags <pre><code> do HTML, que e de onde se tira sem adivinhar.
    """
    blocos = re.findall(r"<pre\b[^>]*>(.*?)</pre>", conteudo or "", flags=re.S | re.I)
    pedacos = []
    for bloco in blocos:
        texto = re.sub(r"<br\s*/?>", "\n", bloco, flags=re.I)
        texto = re.sub(r"</(p|div|li|tr)>", "\n", texto, flags=re.I)
        texto = re.sub(r"<[^>]+>", "", texto)
        texto = html_lib.unescape(texto).strip("\n")
        if len([linha for linha in texto.splitlines() if linha.strip()]) >= minimo_linhas:
            pedacos.append(texto)
    return pedacos


def _extrair_cru(tavily_client, endereco):
    if "?" in endereco:
        return None
    try:
        resposta = tavily_client.extract(urls=[endereco + "?action=raw"], extract_depth="advanced")
    except Exception:
        return None
    achados = (resposta or {}).get('results') or []
    if not achados:
        return None
    for item in achados:
        item['url'] = endereco
    return {"results": achados}


def _extrair_tavily(endereco):
    cliente = _get_tavily_client()
    if not cliente:
        raise RuntimeError("cliente Tavily nao inicializado")
    resultado = cliente.extract(urls=[endereco], extract_depth="advanced")
    achados = (resultado or {}).get("results") or []
    if achados:
        return achados[0]
    cru = _extrair_cru(cliente, endereco)
    achados = (cru or {}).get("results") or []
    if achados:
        return achados[0]
    raise RuntimeError(_motivo_da_falha(resultado))


def _extrair_uma(endereco):
    ultimo = ""
    for provedor in _ordem_dos_provedores():
        try:
            if provedor == "tavily":
                item = _extrair_tavily(endereco)
            else:
                item = busca_deepseek.extrair(endereco)
        except Exception as erro:
            ultimo = str(erro)
            continue
        if item and item.get("content"):
            return item, provedor, ""
        ultimo = "o extrator nao devolveu conteudo"
    return None, "", ultimo or "nenhum provedor de busca configurado"


def _extrair_paginas(enderecos):
    itens, falhados, origens = [], [], []
    for endereco in enderecos:
        item, provedor, erro = _extrair_uma(endereco)
        if item:
            itens.append(item)
            if provedor and provedor not in origens:
                origens.append(provedor)
        else:
            falhados.append({"url": endereco, "error": erro})
    return {"results": itens, "failed_results": falhados}, origens, falhados


def _pesquisar_tavily(query, dominios):
    cliente = _get_tavily_client()
    if not cliente:
        raise RuntimeError("cliente Tavily nao inicializado")
    opcoes = {"query": query, "max_results": 3, "search_depth": "advanced"}
    preferidos = _lista_de_dominios(dominios)
    if preferidos:
        opcoes["include_domains"] = preferidos
        opcoes["include_domains_mode"] = "prefer"
        emit_event("status", message=f"Navegando: privilegiando {', '.join(preferidos)}")
    busca = cliente.search(**opcoes)
    urls = [r["url"] for r in busca.get("results", []) if r.get("url")]
    if not urls:
        return {"results": []}
    emit_event("status", message=f"Navegando: {', '.join(urls)}")
    return cliente.extract(urls=urls, extract_depth="advanced") or {"results": []}


def _pesquisar(query, dominios, ler=False):
    falhas = []
    for provedor in _ordem_dos_provedores():
        nome = _NOMES_DOS_PROVEDORES.get(provedor, provedor)
        emit_event("status", message=f"Navegando: pesquisando '{query[:60]}' pelo {nome}")
        try:
            if provedor == "tavily":
                resultado = _pesquisar_tavily(query, dominios)
            else:
                resultado = {
                    "results": busca_deepseek.pesquisar(
                        query, count=5, dominios=_lista_de_dominios(dominios), ler=ler
                    )
                }
        except Exception as erro:
            falhas.append((provedor, str(erro)))
            if _falha_definitiva(erro):
                _FALHAS_RECENTES[provedor] = time.time()
            continue
        if resultado.get("results"):
            urls = [r.get("url") for r in resultado["results"][:6] if r.get("url")]
            if urls:
                emit_event("status", message=f"Navegando: {', '.join(urls)}")
            return resultado, [provedor], falhas
        falhas.append((provedor, "nenhum resultado"))
    return {"results": []}, [], falhas


def _texto_das_falhas(falhas):
    linhas = ["Nenhum resultado encontrado na web."]
    for provedor, motivo in falhas:
        linhas.append(f"  {_NOMES_DOS_PROVEDORES.get(provedor, provedor)}: {motivo}")
    linhas.append(
        "Se um dos provedores ficou sem cota ou com a chave recusada, troque o outro em "
        "Configuracoes -> APIs -> Busca na web."
    )
    return "\n".join(linhas)


def _termos(filtro):
    return [p.strip().lower() for linha in (filtro or "").splitlines() for p in linha.split("|") if p.strip()]


def _nivel_do_resultado(res):
    autoridade = res.get("authority")
    if isinstance(autoridade, int) and autoridade >= 3:
        return "oficial"
    return _nivel_da_fonte(res.get("url", ""))


LIMITE_DO_MENU = 90
LIMITE_DAS_OUTRAS = 30
LIMITE_DO_COMPLEMENTO = 12000


def _linhas_do_mapa(indice, endereco, dados, gravadas=None, falhadas=None, completo=False):
    """O que a pagina mostra: secoes do indice, menu daquela secao e imagens."""
    linhas = [f"FONTE {indice}: {endereco}"]
    if dados.get("erro"):
        linhas.append(f"  (menu indisponivel: {dados['erro']} - o texto da pagina continua valido)")
        return linhas

    secoes = dados.get("secoes") or []
    if secoes:
        linhas.append("  Secoes desta pagina (o indice 'Contents'):")
        for secao in secoes[:40]:
            recuo = "  " * max(0, secao["nivel"] - 2)
            linhas.append(f"    {recuo}{secao['texto']}")

    ligacoes = dados.get("ligacoes") or []
    profundidade = len([s for s in urlparse(endereco).path.split("/") if s])
    limiar = max(2, profundidade - 2)
    perto = [item for item in ligacoes if item["comum"] >= limiar]
    longe = [item for item in ligacoes if item["comum"] < limiar]

    if perto:
        quantas = LIMITE_DO_MENU if completo else 15
        linhas.append(f"  Menu desta secao ({len(perto)} ligacao(oes)):")
        for item in perto[:quantas]:
            linhas.append(f"    -> {item['texto']} : {item['url']}")
        if len(perto) > quantas:
            resto = len(perto) - quantas
            aviso = "" if completo else " - repita com mapa='completo' para as ver todas"
            linhas.append(f"    (+{resto} nao mostradas{aviso})")

    vistas, outras = set(), []
    for item in longe:
        segmentos = [s for s in urlparse(item["url"]).path.split("/") if s]
        chave = "/".join(segmentos[:limiar]) or item["pasta"]
        if chave in vistas:
            continue
        vistas.add(chave)
        outras.append(item)
    if outras:
        linhas.append(f"  Outras secoes do site (1 por pasta, {len(outras)} de {len(longe)} ligacoes):")
        for item in outras[:LIMITE_DAS_OUTRAS]:
            linhas.append(f"    -> {item['texto']} : {item['url']}")
        if len(outras) > LIMITE_DAS_OUTRAS:
            linhas.append(f"    (+{len(outras) - LIMITE_DAS_OUTRAS} nao mostradas)")

    imagens = dados.get("imagens") or []
    if gravadas is not None:
        if gravadas:
            linhas.append(f"  Imagens baixadas ({len(gravadas)}) - abra cada uma com tool_ver_imagem:")
            for item in gravadas:
                linhas.append(f"    [{item['texto']}] {item['caminho']} ({max(1, item['bytes'] // 1024)} KB)")
        elif not falhadas:
            linhas.append("  Imagens: a pagina nao tem nenhuma imagem util (so icones ou nenhuma).")
        for item in (falhadas or []):
            linhas.append(f"    [{item['texto']}] nao baixou ({item['erro']}): {item['url']}")
    elif imagens:
        linhas.append(f"  Imagens da pagina ({len(imagens)}) - para as VER repita com imagens=true:")
        for item in imagens[:8]:
            linhas.append(f"    [{item['texto']}] {item['url']}")
    return linhas


def _corpo_sem_menu(dados):
    """Texto da pagina sem as linhas que sao rotulos do menu."""
    rotulos = {item["texto"].strip().lower() for item in (dados.get("ligacoes") or [])}
    rotulos.update(rotulo.strip().lower() for rotulo in (dados.get("rotulos") or []))
    linhas = [linha for linha in (dados.get("texto") or "").splitlines()
              if linha.strip().lower() not in rotulos]
    corpo = "\n".join(linhas)
    return corpo if len(corpo) >= 200 else (dados.get("texto") or "")


def _tabelas_perdidas(markdown, tabelas):
    alvo = (markdown or "").lower()
    perdidas = []
    for tabela in tabelas:
        celulas = [celula for linha in tabela for celula in linha if len(celula) >= 3]
        if celulas and any(celula.lower() not in alvo for celula in celulas):
            perdidas.append(tabela)
    return perdidas


_FIM_DO_CORPO = ("all rights reserved", "manage cookies", "cookie preferences",
                 "copyright by", "todos os direitos reservados")

_RUIDO_DO_CORPO = ("internet explorer", "netscape", "javascript is disabled",
                   "your browser", "supported browser", "outdated browser",
                   "enable javascript")

_SO_NUMERO = re.compile(r"[\d.,:/%+-]+")

LIMITE_DO_PARAGRAFO = 300


def _para_comparar(texto):
    """Forma normalizada de um trecho, para saber se ele ja aparece no markdown."""
    limpo = re.sub(r"[^\w\s]", " ", html_lib.unescape(texto or "").lower())
    return " ".join(limpo.split())


def _e_nome_do_site(linha, titulo):
    """A linha que repete o <title> e o cabecalho do site, nao conteudo."""
    alvo = _para_comparar(linha)
    return bool(titulo) and bool(alvo) and alvo in _para_comparar(titulo)


def _e_barra_de_numeros(linha):
    """Linha feita de contadores (jogadores online, visitas) nao e texto da pagina."""
    palavras = linha.split()
    if len(palavras) < 4:
        return False
    numeros = sum(1 for palavra in palavras if _SO_NUMERO.fullmatch(palavra))
    return numeros / len(palavras) >= 0.4


def _linhas_do_complemento(dados, markdown, termos=None):
    """Tabelas e texto do HTML cru que o conversor de markdown perdeu."""
    tabelas = dados.get("tabelas") or []
    perdidas = _tabelas_perdidas(markdown, tabelas)
    corpo = _corpo_sem_menu(dados)
    falta_texto = len(corpo) > len(markdown or "") * 1.4 and len(corpo) - len(markdown or "") > 400
    if not perdidas and not falta_texto:
        return []

    ja_no_markdown = _para_comparar(markdown)

    def falta(texto):
        trecho = _para_comparar(texto)
        return bool(trecho) and trecho not in ja_no_markdown

    def serve(linha):
        return not termos or any(termo in linha.lower() for termo in termos)

    linhas = []
    ja_ditas = set()
    blocos = []
    for tabela in perdidas:
        linhas_da_tabela = []
        for linha in tabela:
            texto = " | ".join(celula for celula in linha if celula)
            if not texto or not serve(texto):
                continue
            if not any(falta(celula) for celula in linha if celula):
                continue
            chave = _para_comparar(texto)
            if chave in ja_ditas:
                continue
            ja_ditas.add(chave)
            linhas_da_tabela.append(f"  {texto}")
        if linhas_da_tabela:
            blocos.append(linhas_da_tabela)
    if blocos:
        linhas.append(f"TABELAS COMPLETAS ({len(blocos)} de {len(tabelas)} que o conversor perdeu):")
        for bloco in blocos:
            linhas.extend(bloco)

    if falta_texto:
        titulo = dados.get("titulo") or ""
        corpo_util = []
        for linha in corpo.splitlines():
            baixa = linha.lower()
            if any(marca in baixa for marca in _FIM_DO_CORPO):
                break
            if any(marca in baixa for marca in _RUIDO_DO_CORPO):
                continue
            if len(linha) > LIMITE_DO_PARAGRAFO:
                continue
            if _e_nome_do_site(linha, titulo) or _e_barra_de_numeros(linha):
                continue
            if not serve(linha) or not falta(linha) or _para_comparar(linha) in ja_ditas:
                continue
            corpo_util.append(linha)
        if corpo_util:
            linhas.append(f"TEXTO DO CORPO (so o que o markdown nao tem): {len(corpo)} chars na pagina, "
                          f"{len(markdown or '')} no markdown.")
            usado, cortado = 0, False
            for linha in corpo_util:
                if usado + len(linha) > LIMITE_DO_COMPLEMENTO:
                    cortado = True
                    break
                linhas.append(f"  {linha}")
                usado += len(linha) + 1
            if cortado:
                linhas.append(f"  [+{len(corpo) - usado} chars nao mostrados - o texto integral esta em data/busca.txt]")

    if len(linhas) <= 1:
        return []
    return ["--- O QUE O MARKDOWN NAO TROUXE (lido do HTML cru) ---"] + linhas


@register(
    "tool_buscar_web",
    "Pesquisa na internet (Tavily ou DeepSeek) ou extrai uma URL específica. 'query' busca por termo e 'url_especifica' extrai uma página. Cada fonte volta etiquetada por confiança (OFICIAL, REPOSITORIO, COMUNIDADE, BLOG): sem nenhuma OFICIAL, repita a busca com 'dominios' apontado à documentação do projeto. Com 'ler' a MESMA chamada traz o texto das páginas (na DeepSeek é o mesmo pedido com need_content, sem um segundo pedido por URL); sem ele vem só o resumo de ~700 caracteres e o Fetch (4s por página) é o caminho para ler. Na dúvida, ligue 'ler' quando for para ler o conteúdo e deixe desligado quando for só escolher onde clicar. O conteúdo bruto fica em data/busca.txt. Ao extrair uma URL (sem 'filtro'), a resposta termina com a NAVEGACAO da pagina - o menu e os links dela, da mesma secao primeiro - que e o caminho para achar a pagina certa quando a que se recebeu nao e a que interessa: leia ali e peca a escolhida por 'url_especifica'. Com 'filtro' (um termo por linha, ex: Sigurd|Sells) o conteúdo devolvido fica reduzido às linhas que contêm algum desses termos, com a contagem — o texto integral continua no ficheiro. O mapa traz ainda as SECOES do indice da pagina, o MENU daquela secao (todas as ligacoes irmas, e uma por pasta do resto do site) e as IMAGENS: com 'imagens'=True elas são baixadas e ficam prontas para tool_ver_imagem. O markdown vem do conversor do provedor e perde conteúdo em páginas antigas (tabelas HTML, células com imagem): quando isso acontece a resposta acrescenta o bloco 'O QUE O MARKDOWN NAO TROUXE' com as tabelas e o corpo lidos do HTML cru, sem um segundo pedido, mostrando SO o que o markdown não trouxe (uma tabela de personagem do Tibia sai com tudo numa chamada só). Use-o sempre que só lhe interessar uma parte da página. Aceita VÁRIOS pedidos numa só chamada: um termo por linha em 'query' (uma busca por linha) ou uma URL por linha em 'url_especifica' (uma única extração para todas) — o resultado vem agrupado por pedido.",
    {
        'query': {"tipo": "STRING", "desc": 'Termo de busca na web. Vários assuntos? um por linha: faz uma busca para cada e agrupa o resultado.', "padrao": ""},
        'url_especifica': {"tipo": "STRING", "desc": 'URL específica para extrair conteúdo. Várias páginas? uma por linha, numa só extração.', "padrao": ""},
        'dominios': {"tipo": "STRING", "desc": 'Domínios a privilegiar, separados por vírgula (ex: docs.python.org,mozilla.org). Use para refazer a busca quando as fontes vierem de blogs.', "padrao": ""},
        'filtro': {"tipo": "STRING", "desc": 'Mostra só as linhas do conteúdo extraído que contêm algum destes termos (um por linha, sem distinguir maiúsculas). O texto integral fica em data/busca.txt — use o filtro para não encher o contexto com uma página inteira.', "padrao": ""},
        'ler': {"tipo": "BOOLEAN", "desc": 'Traz o TEXTO das páginas junto com a lista, na MESMA chamada (na DeepSeek é o mesmo pedido com need_content). Sem ele volta só o resumo de ~700 caracteres e ler a página custaria um segundo pedido por URL. Use quando precisar mesmo do conteúdo; para só escolher onde clicar, deixe desligado.', "padrao": False},
        'imagens': {"tipo": "BOOLEAN", "desc": 'Baixa as imagens da página extraída para .axio/web e devolve o caminho de cada uma, para as VER com tool_ver_imagem (diagramas, capturas de ecrã, prints de resultado). Sem ele a resposta só lista as imagens com o endereço. Ligar apenas quando a imagem for necessária: cada uma gasta contexto ao ser olhada.', "padrao": False},
        'mapa': {"tipo": "STRING", "desc": "Quanto do menu da página extraída volta: 'auto' (padrão) traz o índice, as outras seções do site e as 15 ligações mais próximas; 'completo' traz todas as ligações da secção (menus grandes custam contexto). Use 'completo' quando for navegar pelo menu.", "padrao": "auto"},
    },
    disponivel="web",
)
def tool_buscar_web(query="", url_especifica="", dominios="", filtro="", ler=False, imagens=False, mapa="auto"):
    """Busca na web pelo provedor escolhido e extrai paginas por URL."""
    if not busca_configurada():
        return ("ERRO: navegacao web desativada. Ative a chave do DeepSeek ou da Tavily em "
                "Configuracoes -> APIs e escolha o provedor em 'Busca na web'.")

    pedidos = [linha.strip() for linha in query.splitlines() if linha.strip()]
    if len(pedidos) > 1 and not url_especifica:
        partes = []
        for indice, termo in enumerate(pedidos, 1):
            partes.append(f"===== BUSCA {indice}/{len(pedidos)}: {termo} =====")
            partes.append(tool_buscar_web(query=termo, dominios=dominios, filtro=filtro))
        return "\n\n".join(partes)

    termos = _termos(filtro)

    try:
        origem_servida = []
        aviso_do_provedor = ""
        nota_do_filtro = ""
        if url_especifica:
            pedidas = [linha.strip() for linha in url_especifica.splitlines() if linha.strip()]
            emit_event("status", message=f"Navegando: {', '.join(pedidas)[:120]}")
            resultado, origem_servida, _ = _extrair_paginas(pedidas)
        elif query:
            resultado, origem_servida, falhas = _pesquisar(query, dominios, ler=ler)
            if "deepseek" in origem_servida:
                nota_do_filtro = busca_deepseek.ultima_nota()
            if not resultado.get("results") and falhas:
                return _texto_das_falhas(falhas)
            if falhas:
                motivos = "; ".join(
                    f"{_NOMES_DOS_PROVEDORES.get(p, p)}: {m}" for p, m in falhas
                )
                aviso_do_provedor = (
                    f"⚠️ {motivos} — usei {_nomes_dos_provedores(origem_servida)}.\n"
                )
        else:
            return "ERRO: Forneça 'query' ou 'url_especifica'."

        if not resultado or not resultado.get('results'):
            if url_especifica:
                abertas = [u.strip() for u in url_especifica.splitlines() if u.strip()]
                estado["urls_navegadas_turno"].update(abertas)
            return "Nenhum resultado encontrado na web."

        contexto = ""
        contexto_debug = ""
        fontes = []
        fontes_ilegiveis = []
        leituras = {}
        complementadas = []
        
        for idx, res in enumerate(resultado.get('results', []), 1):
            url = res.get('url', '')
            fontes.append(url)
            conteudo = _sem_navegacao_do_repositorio(res.get('raw_content', '') or res.get('content', ''))
            
            ilegivel, motivo = _conteudo_ilegivel(conteudo)
            
            contexto_debug += f"--- FONTE {idx}: {url} ---\n"
            if ilegivel:
                contexto_debug += f"⚠️ CONTEÚDO ILEGÍVEL DETECTADO: {motivo}\n"
                fontes_ilegiveis.append((idx, url, motivo))
            contexto_debug += f"{res.get('debug_content') or conteudo}\n\n"
            
            contexto += f"--- FONTE {idx}: {url} ---\n"
            if ilegivel:
                contexto += f"⚠️ CONTEÚDO ILEGÍVEL ({motivo}). NÃO INVENTE CÓDIGO — avise o usuário que esta fonte não pôde ser extraída corretamente.\n"
                recuperados = _texto_dos_blocos_de_codigo(res.get("raw_content", "") or res.get("content", ""))
                if recuperados:
                    contexto += (
                        f"CÓDIGO RECUPERADO DAS TAGS <pre> ({len(recuperados)} bloco(s)) — esta parte é "
                        "fiel ao que a página mostra:\n"
                    )
                    for bloco in recuperados[:10]:
                        contexto += "```\n" + bloco[:4000] + "\n```\n"
                    contexto += "\n"
            if termos:
                linhas = conteudo.splitlines()
                achadas = [linha for linha in linhas if any(t in linha.lower() for t in termos)]
                contexto += f"   [filtro: {len(achadas)} linha(s) de {len(linhas)}]\n"
                if achadas:
                    contexto += "\n".join(achadas)[:12000] + "\n\n"
                else:
                    inicio = [linha for linha in linhas if linha.strip()][:15]
                    contexto += ("   O filtro NAO casou nenhuma linha, mas a pagina TEM conteudo. "
                                 "O texto completo ficou em data/busca.txt (tool_ler_trecho_arquivo). "
                                 "Comeco da pagina:\n")
                    contexto += "\n".join(inicio)[:12000] + "\n\n"
            else:
                midia = _enderecos_de_midia(conteudo)
                if midia:
                    contexto += (
                        f"   MIDIA ({len(midia)} endereco(s) diretos nesta pagina — use tool_baixar_arquivo "
                        "para os trazer):\n" + "\n".join("     " + endereco for endereco in midia[:20]) + "\n"
                    )
                limite_do_texto = 30000
                if len(conteudo) > limite_do_texto:
                    contexto += (f"{conteudo[:limite_do_texto]}\n\n"
                                 f"[PAGINA CORTADA: faltam {len(conteudo) - limite_do_texto} caracteres. "
                                 f"O texto inteiro esta em data/busca.txt - leia o resto com "
                                 f"tool_ler_trecho_arquivo.]\n\n")
                else:
                    contexto += f"{conteudo}\n\n"

            if url_especifica:
                dados = paginas_web.mapa(url)
                leituras[idx] = dados
                complemento = _linhas_do_complemento(dados, conteudo, termos)
                if complemento:
                    complementadas.append(url)
                    bloco = "\n".join(complemento) + "\n\n"
                    contexto += bloco
                    contexto_debug += bloco
        
        navegacao = ""
        if url_especifica and not termos:
            linhas_do_mapa = []
            for idx, res in enumerate(resultado.get("results", []), 1):
                endereco = res.get("url", "")
                dados = leituras.get(idx) or paginas_web.mapa(endereco)
                gravadas, falhadas = [], []
                if imagens and dados.get("imagens"):
                    emit_event("status", message=f"Navegando: baixando as imagens de {endereco[:70]}")
                    gravadas, falhadas = paginas_web.gravar_imagens(
                        dados["imagens"], os.path.join(APP_ROOT, ".axio", "web")
                    )
                completo = (mapa or "").strip().lower() in ("completo", "completa", "tudo")
                linhas_do_mapa.extend(_linhas_do_mapa(idx, endereco, dados,
                                                      gravadas if imagens else None, falhadas, completo))
            if linhas_do_mapa:
                navegacao = ("\n=== ESTRUTURA DA PAGINA (secoes do indice, menu da secao e imagens) ===\n"
                             + "\n".join(linhas_do_mapa) + "\n"
                             "Para abrir uma ligacao use 'url_especifica' (varias? uma por linha).\n")

        estado["urls_navegadas_turno"].update(fontes)

        emit_event("tool_sources", urls=fontes)
        
        debug_path = caminho_data("busca.txt")
        try:
            os.makedirs(os.path.dirname(debug_path), exist_ok=True)
            with open(debug_path, "w", encoding="utf-8") as f:
                f.write(contexto_debug)
        except OSError:
            debug_path = ""
        
        total = len(fontes)
        total_ilegiveis = len(fontes_ilegiveis)
        total_legiveis = total - total_ilegiveis
        
        resumo = f"✅ Busca concluída! {total} fonte(s) encontrada(s)"
        if total_ilegiveis > 0:
            resumo += f" — ⚠️ {total_ilegiveis} ILEGÍVEL(is)"
        resumo += ":\n"
        if origem_servida:
            resumo += f"🔎 provedor: {_nomes_dos_provedores(origem_servida)}\n"
        if aviso_do_provedor:
            resumo += aviso_do_provedor
        if nota_do_filtro:
            resumo += f"🌐 {nota_do_filtro}\n"
        if complementadas:
            resumo += (f"📊 {len(complementadas)} pagina(s) com markdown incompleto - "
                       f"as tabelas e o texto que faltavam foram lidos do HTML cru abaixo.\n")

        niveis = [_nivel_do_resultado(res) for res in resultado.get("results", [])]

        for i, (res, url) in enumerate(zip(resultado.get("results", []), fontes), 1):
            status_fonte = ""
            for fi, fu, fm in fontes_ilegiveis:
                if fi == i:
                    status_fonte = f" ⚠️ ILEGÍVEL: {fm}"
                    break
            etiqueta = ETIQUETAS_DE_FONTE.get(niveis[i - 1], "")
            marca = f" — {etiqueta}" if etiqueta else ""
            autoridade = res.get("authority")
            if isinstance(autoridade, int) and autoridade >= 0:
                marca += f" (autoridade {autoridade}/4)"
            data = res.get("date") or ""
            if data:
                marca += f" · {data[:10]}"
            resumo += f"  [{i}] {url}{marca}{status_fonte}\n"

        resumo += _aviso_de_fontes(niveis)

        falhados = resultado.get("failed_results") or []
        if falhados:
            resumo += "\n⚠️ PÁGINA(S) NÃO EXTRAÍDA(S):\n"
            for falhou in falhados:
                resumo += f"  ⚠️ {falhou.get('url', '?')} — {falhou.get('error') or 'o extrator nao devolveu conteudo'}\n"

        resumo += f"\n📄 Log COMPLETO salvo em '{debug_path or 'busca.txt'}'.\n"
        
        if total_ilegiveis > 0:
            resumo += f"\n⚠️ ATENÇÃO: {total_ilegiveis} de {total} fonte(s) tiveram conteúdo ILEGÍVEL.\n"
            resumo += f"Isso acontece em sites com renderização client-side pesada (Shiki, JS toggles).\n"
            resumo += f"O conteúdo dessas fontes NÃO pode ser usado para extrair código.\n"
            if total_legiveis == 0:
                resumo += f"🚫 NENHUMA fonte legível. NÃO INVENTE CÓDIGO — informe o usuário honestamente.\n"
            resumo += f"\n"
        
        if termos:
            resumo += f"=== CONTEÚDO FILTRADO por {', '.join(termos)} (o integral está no log) ===\n" + contexto
        elif url_especifica:
            resumo += "=== PAGINA EXTRAIDA (Markdown) ===\n" + contexto
        elif ler:
            resumo += "=== TEXTO DAS FONTES (até 12000 chars por fonte) ===\n" + contexto
        else:
            resumo += ("=== RESUMO DAS FONTES (sem o texto completo) ===\n"
                       "Para ler uma página inteira repita a busca com ler=true, numa única chamada.\n") + contexto

        resumo += navegacao

        return resumo
        
    except Exception as e:
        return f"ERRO na busca web: {str(e)}"
