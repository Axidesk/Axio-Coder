"""Geracao de imagens por APIs externas gratuitas, em cadeia.

O agente nao desenha: pede. Cada provedor devolve bytes de imagem ou um erro que
fica registado, e a cadeia so para quando um deles entrega. A ordem e a do custo:
Pollinations nao pede chave nenhuma, os outros dois so entram quando ha
credencial no cofre.
"""
import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from src.backend.services import cofre

POLLINATIONS = "https://image.pollinations.ai/prompt/{prompt}"
CLOUDFLARE = "https://api.cloudflare.com/client/v4/accounts/{conta}/ai/run/{modelo}"
MODELO_CLOUDFLARE = "@cf/black-forest-labs/flux-1-schnell"
HUGGINGFACE = (
    "https://router.huggingface.co/hf-inference/models/"
    "black-forest-labs/FLUX.1-schnell"
)
TEMPO_LIMITE = 120
LIMITE_BYTES = 16 * 1024 * 1024
ASSINATURAS = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"RIFF", "webp"),
)


def _da_conta(chave, *campos):
    """Valor de um cartao do cofre, tentando os campos pela ordem dada."""
    for campo in campos:
        valor = cofre.obter(chave, revelar=True, campo=campo)
        if valor:
            return valor
    return ""


def _pedir(endereco, corpo=None, cabecalhos=None, tentativas=3):
    """GET/POST que insiste quando o provedor esta so a travar o ritmo.

    MEDIDO a 2026-12-01: duas imagens seguidas dao 402 'Payment Required' no tier
    anonimo do Pollinations, e o mesmo pedido passa segundos depois. O 402 ali nao
    e cobranca: e o limite de ritmo a falar. Insistir uma vez resolve, e insistir
    numa cobranca a serio custa uma espera curta e nada mais.
    """
    for tentativa in range(1, tentativas + 1):
        pedido = urllib.request.Request(endereco, data=corpo, headers=cabecalhos or {})
        try:
            with urllib.request.urlopen(pedido, timeout=TEMPO_LIMITE) as resposta:
                return resposta.read(LIMITE_BYTES)
        except urllib.error.HTTPError as falha:
            if falha.code in (402, 429) and tentativa < tentativas:
                time.sleep(12 * tentativa)
                continue
            raise


def _pollinations(prompt, largura, altura, seed, modelo):
    parametros = {"width": largura, "height": altura, "nologo": "true"}
    if seed:
        parametros["seed"] = seed
    if modelo:
        parametros["model"] = modelo
    endereco = POLLINATIONS.format(prompt=urllib.parse.quote(prompt, safe=""))
    cabecalhos = {"User-Agent": "axio"}
    chave = _da_conta("pollinations", "chave", "token")
    if chave:
        cabecalhos["Authorization"] = f"Bearer {chave}"
    return _pedir(f"{endereco}?{urllib.parse.urlencode(parametros)}", cabecalhos=cabecalhos)


def _cloudflare(prompt, largura, altura, seed, modelo):
    conta = _da_conta("cloudflare", "conta", "account", "account_id")
    chave = _da_conta("cloudflare", "chave", "token", "api_key")
    if not conta or not chave:
        raise RuntimeError("cofre 'cloudflare' sem 'conta' e 'chave'")
    escolhido = str(modelo or "").strip() or MODELO_CLOUDFLARE
    if not escolhido.startswith("@cf/"):
        escolhido = f"@cf/black-forest-labs/{escolhido}"
    pedido = {"prompt": prompt, "width": largura, "height": altura}
    if escolhido.endswith("flux-1-schnell"):
        pedido["steps"] = 4
    if seed:
        pedido["seed"] = seed
    bruto = _pedir(
        CLOUDFLARE.format(conta=conta, modelo=escolhido),
        corpo=json.dumps(pedido).encode("utf-8"),
        cabecalhos={"Authorization": f"Bearer {chave}", "Content-Type": "application/json"},
    )
    dados = json.loads(bruto.decode("utf-8", "replace"))
    codificado = (dados.get("result") or {}).get("image")
    if not codificado:
        raise RuntimeError("resposta sem imagem")
    return base64.b64decode(codificado)


def _huggingface(prompt, largura, altura, seed, modelo):
    chave = _da_conta("huggingface", "chave", "token", "api_key")
    if not chave:
        raise RuntimeError("cofre 'huggingface' sem 'chave'")
    pedido = {"inputs": prompt, "parameters": {"width": largura, "height": altura}}
    bruto = _pedir(
        HUGGINGFACE,
        corpo=json.dumps(pedido).encode("utf-8"),
        cabecalhos={"Authorization": f"Bearer {chave}", "Content-Type": "application/json"},
    )
    if bruto[:1] == b"{":
        raise RuntimeError(str(json.loads(bruto.decode("utf-8", "replace")))[:160])
    return bruto


PROVEDORES = {
    "pollinations": _pollinations,
    "cloudflare": _cloudflare,
    "huggingface": _huggingface,
}


def extensao_dos_bytes(bruto):
    for assinatura, extensao in ASSINATURAS:
        if bruto.startswith(assinatura):
            return extensao
    return ""


def gerar(prompt, largura=1024, altura=1024, seed=0, modelo="", provedor=""):
    """Bytes da imagem e o nome do provedor que a entregou.

    Devolve (bytes, provedor, avisos). Levanta RuntimeError quando todos falham,
    com a razao de cada um - o erro tem de dizer o que tentou, nao so que falhou.
    """
    texto = str(prompt or "").strip()
    if not texto:
        raise ValueError("o prompt esta vazio")
    pedidos = [provedor] if provedor else list(PROVEDORES)
    avisos = []
    for nome in pedidos:
        funcao = PROVEDORES.get(str(nome).strip().lower())
        if funcao is None:
            avisos.append(f"{nome}: provedor desconhecido")
            continue
        try:
            bruto = funcao(texto, int(largura), int(altura), int(seed or 0), str(modelo or ""))
        except Exception as falha:
            avisos.append(f"{nome}: {str(falha)[:140]}")
            continue
        if not extensao_dos_bytes(bruto):
            avisos.append(f"{nome}: resposta nao e uma imagem ({len(bruto)} bytes)")
            continue
        return bruto, str(nome).strip().lower(), avisos
    raise RuntimeError(
        "nenhum provedor entregou a imagem -> " + " | ".join(avisos)
        + "\nPara uma imagem por minuto sem falhas, qualquer um destes resolve, e os "
          "dois primeiros sao gratuitos: (a) conta gratis em auth.pollinations.ai e a "
          "chave no cartao 'pollinations' do cofre; (b) Cloudflare Workers AI, cartao "
          "'cloudflare' com 'conta' e 'chave'; (c) HuggingFace, cartao 'huggingface' "
          "com 'chave'."
    )


def nome_do_ficheiro(prompt, indice=0):
    """Nome curto e estavel, tirado do prompt, para a imagem se reconhecer no disco."""
    palavras = [
        letra
        for letra in str(prompt or "").lower().replace("-", " ")
        if letra.isalnum() or letra == " "
    ]
    apelido = "_".join("".join(palavras).split()[:6]) or "imagem"
    carimbo = time.strftime("%Y-%m-%d_%H%M%S")
    sufixo = f"_{indice}" if indice else ""
    return f"{carimbo}_{apelido}{sufixo}"
