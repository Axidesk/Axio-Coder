"""Imagens do projeto: pedir uma nova a um gerador externo e conferir as que ja sao usadas."""
import os
import re

from src.backend.services import imagens_geradas
from src.backend.services.file_service import resolver_caminho
from src.backend.services.imagem import (
    codificar_para_envio,
    conferir_imagens,
    dimensoes_da_imagem,
    registar_imagem_olhada,
)
from src.backend.services.materiais import definir_projeto_do_material, destino_de_material, rotulo_de_material
from src.backend.state import emit_event, estado
from src.backend.tools.registry import register

PADROES_DE_IMAGEM = (
    re.compile(r"""<img[^>]+src\s*=\s*["']([^"']+)""", re.I),
    re.compile(r"""srcset\s*=\s*["']([^"']+)""", re.I),
    re.compile(r"""url\(\s*["']?([^"')]+)""", re.I),
)
SUFIXOS_WEB = (".html", ".htm", ".css", ".vue", ".svelte", ".jsx", ".tsx")
EXTENSOES_DE_IMAGEM = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".svg", ".bmp",
                       ".ico", ".tiff", ".tif")
PASTAS_FORA = {".git", "node_modules", ".venv", "dist", "build", "__pycache__", ".axio", "vendor"}


@register(
    "tool_gerar_imagem",
    "Pede a um gerador externo a imagem descrita no prompt, grava-a em gerados/<projeto>/imagens/ e entrega-a a voce para julgar. Cadeia gratuita: Pollinations (sem chave) e, se houver cartao no cofre, Cloudflare e HuggingFace. LEIA O MANUAL: tool_manual('tool_gerar_imagem').",
    {
        "prompt": {
            "tipo": "STRING", "obrig": True,
            "desc": "O que a imagem mostra, em ingles rende mais nos modelos. Diga o assunto, o enquadramento, a luz e o estilo - e o que NAO quer. Ex: 'editorial photo of a drone over a vineyard at golden hour, shallow depth of field, no text'.",
        },
        "destino": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Caminho do ficheiro a gravar. Vazio usa gerados/<projeto>/imagens/<data>_<prompt>.<ext>. A imagem que vai para o site deve ser copiada para a pasta do projeto depois de aprovada.",
        },
        "largura": {"tipo": "INTEGER", "obrig": False, "padrao": 1024,
                    "desc": "Largura em pixeis. Use a proporcao que o layout pede (heroi 16:9 -> 1536x864; cartao quadrado -> 1024x1024)."},
        "altura": {"tipo": "INTEGER", "obrig": False, "padrao": 1024, "desc": "Altura em pixeis."},
        "seed": {"tipo": "INTEGER", "obrig": False, "padrao": 0,
                 "desc": "Semente. A mesma semente com o mesmo prompt repete a imagem; mude-a para variar."},
        "modelo": {"tipo": "STRING", "obrig": False, "padrao": "",
                   "desc": "Modelo do provedor (ex: 'flux', 'turbo'). Vazio deixa o provedor escolher."},
        "provedor": {"tipo": "STRING", "obrig": False, "padrao": "",
                     "desc": "Forca um so provedor: 'google', 'cloudflare', 'huggingface' ou 'pollinations'. Vazio percorre a cadeia pela ordem do custo (o Google entra primeiro se o icone da imagem estiver ligado nas Configuracoes)."},
        "variacoes": {"tipo": "INTEGER", "obrig": False, "padrao": 1,
                      "desc": "Quantas imagens do mesmo prompt (1 a 4), cada uma com semente diferente. Vale a pena quando a primeira nao convence."},
        "projeto": {"tipo": "STRING", "obrig": False, "padrao": "",
                    "desc": "Gaveta de gerados/ (ex: 'unreal', 'tibia74'). Vazio usa o projeto aberto; preenchido fixa a sessao nessa gaveta."},
    },
)
def tool_gerar_imagem(prompt, destino="", largura=1024, altura=1024, seed=0, modelo="",
                      provedor="", variacoes=1, projeto=""):
    if (projeto or "").strip():
        definir_projeto_do_material(projeto)
    quantas = max(1, min(4, int(variacoes or 1)))
    emit_event("executing", function=f"Gerando imagem: {str(prompt)[:60]}")
    imagens = []
    textos = []
    for indice in range(quantas):
        semente = int(seed or 0) + indice if (seed or quantas > 1) else 0
        try:
            bruto, quem, avisos = imagens_geradas.gerar(
                prompt, largura, altura, semente, modelo, provedor)
        except (RuntimeError, ValueError) as falha:
            textos.append(f"ERRO: {falha}")
            continue
        extensao = imagens_geradas.extensao_dos_bytes(bruto)
        if destino and quantas == 1:
            alvo, erro = resolver_caminho(destino)
            if erro:
                return erro
        else:
            nome = imagens_geradas.nome_do_ficheiro(prompt, indice if quantas > 1 else 0)
            alvo = os.path.abspath(destino_de_material("imagens", f"{nome}.{extensao}"))
        os.makedirs(os.path.dirname(alvo) or ".", exist_ok=True)
        with open(alvo, "wb") as ficheiro:
            ficheiro.write(bruto)
        registar_imagem_olhada(alvo)
        base64_img, mime, entregue = codificar_para_envio(bruto)
        rotulo = rotulo_de_material(alvo)
        tamanho = dimensoes_da_imagem(bruto)
        imagens.append({"base64": base64_img, "mime": mime, "rotulo": f"[{rotulo}]"})
        textos.append(
            f"{rotulo} ({quem}; {tamanho[0]}x{tamanho[1]}; {entregue if isinstance(entregue, str) else 'entregue'})"
            + (f" | avisos: {'; '.join(avisos)}" if avisos else "")
        )
    if not imagens:
        return "\n".join(textos) or "ERRO: nada foi gerado"
    resultado = {
        "texto": (
            f"{len(imagens)} imagem(ns) gerada(s) e gravada(s):\n- " + "\n- ".join(textos)
            + "\nOlhe para cada uma e julgue: serve ao layout? o contexto bate? Se nao, "
            "gere outra variacao antes de a usar no projeto."
        )
    }
    if len(imagens) == 1:
        resultado["imagem"] = imagens[0]
    else:
        resultado["imagens"] = imagens
    return resultado


def _ficheiros_web(pasta="", limite=400):
    raiz = os.path.abspath(pasta) if pasta else (estado.get("pasta_raiz") or "")
    if not raiz or not os.path.isdir(raiz):
        return []
    achados = []
    for atual, subpastas, ficheiros in os.walk(raiz):
        subpastas[:] = [nome for nome in subpastas if nome not in PASTAS_FORA]
        for nome in ficheiros:
            if nome.lower().endswith(SUFIXOS_WEB):
                achados.append(os.path.join(atual, nome))
                if len(achados) >= limite:
                    return achados
    return achados


def _referencias_do_texto(texto):
    achados = []
    for padrao in PADROES_DE_IMAGEM:
        for achado in padrao.findall(texto):
            for pedaco in str(achado).split(","):
                limpo = pedaco.split()[0].strip().strip("'\"")
                if limpo:
                    achados.append(limpo)
    return achados


def _normalizar(referencia, ficheiro, raiz):
    """Endereco na forma que o conferir_imagens entende: url, ou caminho na raiz do projeto."""
    alvo = referencia.split("?")[0].split("#")[0].strip()
    if not alvo or alvo.startswith(("data:", "mailto:", "javascript:", "#")):
        return ""
    if alvo.startswith(("http://", "https://", "//")):
        return "https:" + alvo if alvo.startswith("//") else alvo
    if not alvo.lower().endswith(EXTENSOES_DE_IMAGEM):
        return ""
    caminho = alvo.lstrip("/") if alvo.startswith("/") else os.path.join(
        os.path.relpath(os.path.dirname(ficheiro), raiz), alvo)
    return os.path.normpath(caminho).replace("\\", "/")


@register(
    "tool_conferir_imagens_do_projeto",
    "Varre o HTML e o CSS do projeto, extrai todas as imagens referenciadas e diz quais NUNCA foram olhadas por voce, quais nao carregam e quais pesam demais. E a prova de que nenhuma imagem entrou no layout as cegas. LEIA O MANUAL: tool_manual('tool_conferir_imagens_do_projeto').",
    {
        "pasta": {
            "tipo": "STRING", "obrig": False, "padrao": "",
            "desc": "Subpasta do projeto a varrer. Vazio varre a raiz do projeto aberto.",
        },
        "limite": {
            "tipo": "INTEGER", "obrig": False, "padrao": 400,
            "desc": "Numero maximo de ficheiros web a ler. Um projeto grande raramente passa de 400.",
        },
    },
)
def tool_conferir_imagens_do_projeto(pasta="", limite=400):
    raiz = os.path.abspath(pasta) if pasta else (estado.get("pasta_raiz") or "")
    if not raiz or not os.path.isdir(raiz):
        return "ERRO: nao ha projeto aberto para varrer."
    ficheiros = _ficheiros_web(raiz, int(limite or 400))
    if not ficheiros:
        return f"Nao encontrei HTML nem CSS em {raiz}."
    emit_event("executing", function=f"Conferindo imagens de {len(ficheiros)} ficheiro(s)")
    de_onde = {}
    for ficheiro in ficheiros:
        try:
            with open(ficheiro, "r", encoding="utf-8", errors="replace") as leitura:
                texto = leitura.read()
        except OSError:
            continue
        for referencia in _referencias_do_texto(texto):
            alvo = _normalizar(referencia, ficheiro, raiz)
            if alvo:
                de_onde.setdefault(alvo, os.path.relpath(ficheiro, raiz).replace("\\", "/"))
    if not de_onde:
        return f"{len(ficheiros)} ficheiro(s) lidos: nenhuma imagem referenciada."
    problemas = conferir_imagens(list(de_onde))
    if not problemas:
        return (
            f"{len(de_onde)} imagem(ns) referenciada(s) em {len(ficheiros)} ficheiro(s): "
            "todas carregam e todas ja foram olhadas por voce."
        )
    linhas = [f"{len(de_onde)} imagem(ns) em {len(ficheiros)} ficheiro(s). "
              f"{len(problemas)} precisam de atencao:"]
    for endereco, motivo in problemas:
        linhas.append(f"- {endereco} ({motivo}) <- {de_onde.get(endereco, '?')}")
    linhas.append("Abra cada uma com tool_ver_imagem antes de a manter no layout; "
                  "a que nao servir, troque ou gere outra com tool_gerar_imagem.")
    return "\n".join(linhas)
