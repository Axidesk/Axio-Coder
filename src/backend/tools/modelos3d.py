"""Modelos 3D de terceiros: procurar num catalogo CC0 e trazer o ficheiro para o projeto."""
import json
import os
import re
import time
import urllib.error
import urllib.request

from src.backend.services.materiais import definir_projeto_do_material, destino_de_material, rotulo_de_material
from src.backend.state import emit_event
from src.backend.tools.registry import register

NAVEGADOR = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
}
CATALOGO_POLYHAVEN = "https://api.polyhaven.com/assets?t=models"
FICHEIROS_POLYHAVEN = "https://api.polyhaven.com/files/{identificador}"
GRAB3D = "https://grab3d.com"
RESOLUCOES = ("1k", "2k", "4k")
VALIDADE_DO_CATALOGO = 3600
CATEGORIAS_GRAB3D = ("vehicles", "anatomy", "animals", "buildings", "characters",
                     "creatures", "food", "nature", "objects", "tools", "weapons")
MINIMO_PARA_EXPLODIR = 4

_memoria = {"polyhaven": None, "quando_polyhaven": 0.0,
            "grab3d": None, "quando_grab3d": 0.0}


def _pedir(url, timeout=45):
    pedido = urllib.request.Request(url, headers=NAVEGADOR)
    with urllib.request.urlopen(pedido, timeout=timeout) as resposta:
        return resposta.read()


def _gravar(url, caminho):
    dados = _pedir(url)
    os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
    with open(caminho, "wb") as ficheiro:
        ficheiro.write(dados)
    return len(dados)


def _json_do_glb(bruto):
    if bruto[:4] != b"glTF" or len(bruto) < 20:
        return None
    if bruto[16:20] != b"JSON":
        return None
    tamanho = int.from_bytes(bruto[12:16], "little")
    try:
        return json.loads(bruto[20:20 + tamanho])
    except ValueError:
        return None


def _estrutura_do_ficheiro(caminho):
    with open(caminho, "rb") as ficheiro:
        bruto = ficheiro.read()
    if bruto[:4] == b"glTF":
        return _json_do_glb(bruto)
    try:
        return json.loads(bruto.decode("utf-8", "replace"))
    except ValueError:
        return None


def _pecas(desenho):
    if not desenho:
        return []
    return [no["name"] for no in desenho.get("nodes", [])
            if no.get("mesh") is not None and no.get("name")]


def _triangulos(desenho):
    if not desenho:
        return 0
    acessores = desenho.get("accessors", []) or []
    total = 0
    for malha in desenho.get("meshes", []) or []:
        for primitiva in malha.get("primitives", []) or []:
            onde = primitiva.get("indices")
            if onde is None or onde >= len(acessores):
                continue
            total += int(acessores[onde].get("count", 0)) // 3
    return total


def _veredicto_do_explodir(nomes):
    if not nomes:
        return "estrutura ilegivel - abra no visualizador e conte as pecas"
    if len(nomes) >= MINIMO_PARA_EXPLODIR:
        return f"{len(nomes)} pecas nomeadas - DA para explodir, cada uma com nome e eixo"
    return (f"{len(nomes)} malha com nome unico no glTF. Se for um saco de pecas soltas, "
            "DA para explodir separando por conectividade - confirme com tool_medir_malha, "
            "que conta as pecas ligadas por arestas (um motor de 1 malha deu 118)")


def _catalogo_polyhaven():
    agora = time.time()
    if _memoria["polyhaven"] and agora - _memoria["quando_polyhaven"] < VALIDADE_DO_CATALOGO:
        return _memoria["polyhaven"]
    dados = json.loads(_pedir(CATALOGO_POLYHAVEN))
    _memoria["polyhaven"] = dados
    _memoria["quando_polyhaven"] = agora
    return dados


def _indice_grab3d():
    agora = time.time()
    if _memoria["grab3d"] and agora - _memoria["quando_grab3d"] < VALIDADE_DO_CATALOGO:
        return _memoria["grab3d"]
    indice = {}
    for categoria in CATEGORIAS_GRAB3D:
        try:
            html = _pedir(f"{GRAB3D}/models/{categoria}/", timeout=20).decode("utf-8", "replace")
        except (urllib.error.URLError, OSError, ValueError):
            continue
        for ident in re.findall(rf'href="/models/{categoria}/([a-z0-9\-]+)/"', html):
            indice[ident] = categoria
    _memoria["grab3d"] = indice
    _memoria["quando_grab3d"] = agora
    return indice


def _texto_polyhaven(ident, ficha):
    partes = [ident, ficha.get("name", "")]
    partes.extend(ficha.get("tags", []) or [])
    partes.extend(ficha.get("categories", []) or [])
    return " ".join(str(p) for p in partes).lower()


def _procurar_polyhaven(termo, limite):
    achados = []
    for ident, ficha in _catalogo_polyhaven().items():
        if termo in _texto_polyhaven(ident, ficha):
            achados.append((ident, ficha))
    achados.sort(key=lambda par: -(par[1].get("download_count") or 0))
    linhas = []
    for ident, ficha in achados[:limite]:
        largura = ficha.get("max_resolution") or []
        categorias = " / ".join(ficha.get("categories", []) or [])
        linha = f"- {ficha.get('name') or ident}  [{ident}]"
        detalhe = [categorias or "sem categoria"]
        if largura:
            detalhe.append(f"textura ate {largura[0]}px")
        detalhe.append(f"{ficha.get('download_count') or 0} downloads")
        linhas.append(linha + "\n    " + " | ".join(detalhe))
    return len(achados), linhas


def _procurar_grab3d(termo, limite):
    indice = _indice_grab3d()
    achados = sorted(ident for ident in indice if termo in ident)
    linhas = [f"- {ident}  [{ident}]\n    {indice[ident]} | GLB unico | CC0"
              for ident in achados[:limite]]
    return len(achados), linhas


def _baixar_polyhaven(ident, resolucao, pasta):
    ficha = json.loads(_pedir(FICHEIROS_POLYHAVEN.format(identificador=ident)))
    if "gltf" not in ficha:
        return None, f"o modelo '{ident}' nao tem gltf (tem: {', '.join(ficha) or 'nada'})"
    disponiveis = ficha["gltf"]
    escolhida = resolucao if resolucao in disponiveis else (
        "1k" if "1k" in disponiveis else sorted(disponiveis)[0])
    principal = disponiveis[escolhida]["gltf"]
    caminho = os.path.join(pasta, os.path.basename(principal["url"]))
    total = _gravar(principal["url"], caminho)
    for relativo, info in (principal.get("include") or {}).items():
        alvo = os.path.join(pasta, relativo.replace("\\", "/"))
        total += _gravar(info["url"], alvo)
    return caminho, "", total


def _baixar_grab3d(ident, pasta):
    endereco = f"{GRAB3D}/dl/{ident}/{ident}.glb"
    caminho = os.path.join(pasta, f"{ident}.glb")
    total = _gravar(endereco, caminho)
    return caminho, "", total


@register(
    "tool_buscar_modelo3d",
    "Procura modelos 3D CC0 e baixa-os: Poly Haven (fotorreal, gltf+texturas) e grab3d (GLB unico). Diz quantas pecas nomeadas o modelo tem - o que decide se da para explodir. Sem 'modelo' lista resultados; com 'modelo' baixa. LEIA O MANUAL: tool_manual('tool_buscar_modelo3d').",
    {
        "termo": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "O que procurar, em ingles rende mais: 'chair', 'plant', 'car engine'. Aceita nome, tag e categoria. Vazio mostra o tamanho de cada catalogo.",
        },
        "fonte": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "'polyhaven' (fotorreal, objetos e cenario), 'grab3d' (GLB unico de jogo, ja em metros) ou vazio para as duas.",
        },
        "modelo": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "O identificador devolvido pela procura (ex: 'ArmChair_01' ou 'car-engine'). Preenchido, baixa em vez de procurar.",
        },
        "resolucao": {
            "tipo": "STRING", "obrig": False, "padrao": "1k",
            "desc": "Textura do Poly Haven: '1k' (padrao, para web), '2k' ou '4k'. Cada nivel quadruplica a memoria de placa de video.",
        },
        "limite": {"tipo": "INTEGER", "obrig": False, "padrao": 12,
                   "desc": "Quantos resultados listar."},
        "destino": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Pasta onde gravar. Vazio usa gerados/<projeto>/modelos/.",
        },
        "projeto": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Gaveta de gerados/ (ex: 'unreal'). Vazio usa o projeto aberto; preenchido fixa a sessao nessa gaveta.",
        },
    },
)
def tool_buscar_modelo3d(termo="", fonte="", modelo="", resolucao="1k", limite=12, destino="", projeto=""):
    if (projeto or "").strip():
        definir_projeto_do_material(projeto)
    termo = str(termo or "").strip()
    fonte = str(fonte or "").strip().lower()
    modelo = str(modelo or "").strip()
    resolucao = str(resolucao or "1k").strip().lower()
    if resolucao not in RESOLUCOES:
        return f"ERRO: resolucao '{resolucao}' nao existe. Use uma de: {', '.join(RESOLUCOES)}."
    quantos = max(1, min(40, int(limite or 12)))

    if modelo:
        return _entregar(modelo, fonte, resolucao, destino)

    if not termo:
        try:
            total_polyhaven = len(_catalogo_polyhaven())
        except (urllib.error.URLError, OSError, ValueError) as falha:
            total_polyhaven = 0
            emit_event("executing", function=f"Poly Haven indisponivel: {falha}")
        total_grab3d = len(_indice_grab3d())
        return (f"Poly Haven: {total_polyhaven} modelos CC0 (fotorreal, gltf com texturas).\n"
                f"grab3d: {total_grab3d} modelos CC0 (GLB unico, sem texturas externas).\n\n"
                "Peca um 'termo' para procurar, ou passe 'modelo' com o identificador para baixar.")

    blocos = []
    problemas = []
    soma = 0
    if fonte in ("", "polyhaven"):
        try:
            achados, linhas = _procurar_polyhaven(termo.lower(), quantos)
        except (urllib.error.URLError, OSError, ValueError) as falha:
            achados, linhas = 0, []
            problemas.append(f"Poly Haven falhou: {falha}")
        soma += achados
        blocos.append(f"POLY HAVEN - {achados} resultado(s) para '{termo}'" +
                      ("\n" + "\n".join(linhas) if linhas else "\n    nada encontrado"))
    if fonte in ("", "grab3d"):
        try:
            achados, linhas = _procurar_grab3d(termo.lower(), quantos)
        except (urllib.error.URLError, OSError, ValueError) as falha:
            achados, linhas = 0, []
            problemas.append(f"grab3d falhou: {falha}")
        soma += achados
        blocos.append(f"GRAB3D - {achados} resultado(s) para '{termo}'" +
                      ("\n" + "\n".join(linhas) if linhas else "\n    nada encontrado"))

    texto = "\n\n".join(blocos)
    if problemas:
        texto += "\n\n" + "\n".join(problemas)
    if not soma:
        texto += ("\n\nNada achado em nenhuma fonte: procure o OBJETO pelo nome que o catalogo "
                  "usa (e catalogo de objetos e cenario, nao de mecanica). Se o modelo nao "
                  "existe, modele - modelo de catalogo vem numa malha so e nao desmonta.")
    return texto


def _entregar(modelo, fonte, resolucao, destino):
    if destino:
        pasta = os.path.abspath(destino)
        os.makedirs(pasta, exist_ok=True)
    else:
        pasta = os.path.dirname(destino_de_material("modelo", "x.glb"))
        os.makedirs(pasta, exist_ok=True)

    emit_event("executing", function=f"Baixando modelo 3D: {modelo}")
    tentativas = [fonte] if fonte in ("polyhaven", "grab3d") else ["polyhaven", "grab3d"]
    erros = []
    for qual in tentativas:
        tamanho = 0
        try:
            if qual == "polyhaven":
                caminho, erro, tamanho = _baixar_polyhaven(modelo, resolucao, pasta)
            else:
                caminho, erro, tamanho = _baixar_grab3d(modelo, pasta)
        except (urllib.error.URLError, OSError, ValueError) as falha:
            caminho, erro = None, f"{type(falha).__name__}: {falha}"
        if caminho:
            return _relatar(caminho, qual, tamanho)
        erros.append(f"{qual}: {erro}")
    return ("ERRO: nao consegui baixar '" + modelo + "'.\n  " + "\n  ".join(erros) +
            "\nConfira o identificador com uma procura sem 'modelo'.")


def _relatar(caminho, fonte, tamanho=0):
    if not tamanho:
        tamanho = os.path.getsize(caminho)
    desenho = _estrutura_do_ficheiro(caminho)
    nomes = _pecas(desenho)
    linhas = [
        f"BAIXADO ({fonte}): {rotulo_de_material(caminho)}",
        f"  {tamanho / 1024:.0f} KB no total (modelo + binario + texturas)",
        f"  pecas: {_veredicto_do_explodir(nomes)}",
    ]
    if nomes:
        linhas.append("  nomes: " + ", ".join(nomes[:12]) + ("..." if len(nomes) > 12 else ""))
    if desenho:
        triangulos = _triangulos(desenho)
        linhas.append(f"  malhas: {len(desenho.get('meshes', []))} | "
                      f"materiais: {len(desenho.get('materials', []))}")
        if triangulos:
            orcamento = "cabe num celular" if triangulos < 100000 else "PESADO: decimar antes da web"
            linhas.append(f"  {triangulos:,} triangulos ({orcamento})".replace(",", " "))
    linhas.append("  licenca: CC0 (sem atribuicao)."
                  " Confira com tool_medir_malha e OLHE com tool_ver_imagem antes de usar.")
    return "\n".join(linhas)
