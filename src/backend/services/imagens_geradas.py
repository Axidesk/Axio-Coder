"""Geracao de imagens por APIs externas gratuitas, em cadeia.

O agente nao desenha: pede. Cada provedor devolve bytes de imagem ou um erro que
fica registado, e a cadeia so para quando um deles entrega. A ordem e a do custo:
Pollinations nao pede chave nenhuma, os outros dois so entram quando ha
credencial no cofre.
"""
import base64
import json
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request

from src.backend.services import cofre, settings

POLLINATIONS = "https://image.pollinations.ai/prompt/{prompt}"
GOOGLE = "https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
MODELO_GOOGLE = "gemini-2.5-flash-image"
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


def _multipart(campos):
    """Corpo multipart/form-data com campos de texto."""
    fronteira = "----axio" + uuid.uuid4().hex
    partes = [
        f'--{fronteira}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{valor}\r\n'.encode("utf-8")
        for nome, valor in campos.items()
    ]
    partes.append(f"--{fronteira}--\r\n".encode("utf-8"))
    return b"".join(partes), f"multipart/form-data; boundary={fronteira}"


def _cloudflare(prompt, largura, altura, seed, modelo):
    """Um pedido ao Workers AI, com o protocolo que o modelo escolhido exige.

    MEDIDO a 2026-12-01 contra a API a correr: o flux-1-schnell aceita JSON e
    IGNORA/recusa width e height (devolve sempre 1024x1024, e mandar as duas
    dimensoes da 400 'Additional or unevaluated properties'); o flux-2-klein so
    aceita multipart e respeita as dimensoes (1024x576 saiu 1024x576). O nome do
    modelo decide o protocolo, e nao uma tentativa as cegas.
    """
    conta = _da_conta("cloudflare", "conta", "account", "account_id")
    chave = _da_conta("cloudflare", "chave", "token", "api_key")
    if not conta or not chave:
        raise RuntimeError("cofre 'cloudflare' sem 'conta' e 'chave'")
    escolhido = str(modelo or "").strip() or MODELO_CLOUDFLARE
    if not escolhido.startswith("@cf/"):
        escolhido = f"@cf/black-forest-labs/{escolhido}"
    endereco = CLOUDFLARE.format(conta=conta, modelo=escolhido)
    cabecalhos = {"Authorization": f"Bearer {chave}"}
    if "flux-1-schnell" in escolhido:
        pedido = {"prompt": prompt, "steps": 4}
        if seed:
            pedido["seed"] = seed
        corpo = json.dumps(pedido).encode("utf-8")
        cabecalhos["Content-Type"] = "application/json"
    else:
        campos = {"prompt": prompt, "width": str(int(largura)), "height": str(int(altura))}
        if seed:
            campos["seed"] = str(int(seed))
        corpo, tipo = _multipart(campos)
        cabecalhos["Content-Type"] = tipo
    bruto = _pedir(endereco, corpo=corpo, cabecalhos=cabecalhos)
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


def _proporcao(largura, altura):
    """Aspect ratio do pedido, arredondado a um dos que o Gemini aceita.

    A API nao recebe pixels: recebe uma proporcao e devolve o tamanho que lhe
    pertence (16:9 -> 1344x768 no 2.5-flash-image). Pedir 1024x576 e pedir a
    mesma proporcao, logo o resultado cobre o mesmo layout.
    """
    validas = ((1, 1), (2, 3), (3, 2), (3, 4), (4, 3), (4, 5), (5, 4), (9, 16), (16, 9), (21, 9))
    alvo = (int(largura) or 1) / (int(altura) or 1)
    return min(validas, key=lambda par: abs(par[0] / par[1] - alvo))


def _chave_google():
    gemini = settings.load_settings().get("gemini") or {}
    return str(gemini.get("studio_api_key") or "").strip()


def _google(prompt, largura, altura, seed, modelo):
    chave = _chave_google()
    if not chave:
        raise RuntimeError("Configuracoes > APIs sem chave do Google AI Studio")
    razao = _proporcao(largura, altura)
    pedido = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"imageConfig": {"aspectRatio": f"{razao[0]}:{razao[1]}"}},
    }
    bruto = _pedir(
        GOOGLE.format(modelo=str(modelo or "").strip() or MODELO_GOOGLE),
        corpo=json.dumps(pedido).encode("utf-8"),
        cabecalhos={"x-goog-api-key": chave, "Content-Type": "application/json"},
    )
    dados = json.loads(bruto.decode("utf-8", "replace"))
    for candidato in dados.get("candidates") or []:
        for parte in (candidato.get("content") or {}).get("parts") or []:
            codificado = (parte.get("inlineData") or {}).get("data")
            if codificado:
                return base64.b64decode(codificado)
    raise RuntimeError("resposta sem imagem")


def premium():
    """Se o utilizador pediu o Google como primeira escolha (Configuracoes > APIs)."""
    return bool((settings.load_settings().get("imagens") or {}).get("premium"))


PROVEDORES = {
    "pollinations": _pollinations,
    "cloudflare": _cloudflare,
    "huggingface": _huggingface,
    "google": _google,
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
    if not provedor and premium() and _chave_google():
        pedidos = ["google"] + [nome for nome in pedidos if nome != "google"]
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
