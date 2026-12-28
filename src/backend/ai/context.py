import hashlib
import json
import os

from src.backend.state import estado, emit_event
from src.backend.ai.gemini import get_gemini_client
from src.backend.ai.deepseek import get_deepseek_client

RESERVA_DO_RESUMO = 2000
OCUPACAO_DAS_RECENTES = 0.8

token_encoder = None
class ErroContextoExcedido(Exception):
    pass

def eh_erro_contexto_limite(msg):
    m = (msg or "").lower()
    return any(x in m for x in [
        "context length",
        "maximum context",
        "max context",
        "context window",
        "too many tokens",
        "maximum token",
        "max tokens",
        "input is too long",
        "prompt is too long",
        "exceeds the maximum",
        "token limit",
    ])

def eh_erro_transitorio(msg):
    return any(x in str(msg) for x in [
        "503",
        "504",
        "429",
        "500",
        "Quota",
        "timeout",
        "timed out",
        "connection error",
        "Connection",
        "rate limit",
        "RateLimit",
        "DEADLINE_EXCEEDED",
        "Deadline expired",
    ])

def modelo_do_contexto(use_deepseek=None):
    if use_deepseek is None:
        ultimo = estado.get("ultimo_modelo") or {}
        use_deepseek = bool(ultimo.get("use_deepseek", True))
    return "deepseek" if use_deepseek else "gemini"


def limite_tokens(use_deepseek=None):
    """Teto do historico em tokens, do modelo em uso (ajustavel em Uso de dados)."""
    from src.backend.services import uso_dados
    try:
        return int(uso_dados.teto_do_modelo(modelo_do_contexto(use_deepseek)))
    except Exception:
        return 74000 if modelo_do_contexto(use_deepseek) == "deepseek" else 30000


def janela_do_modelo(use_deepseek=None):
    """Quanto cabe numa chamada do modelo em uso - nao depende do slide."""
    from src.backend.services import uso_dados
    try:
        return int(uso_dados.MODELOS[modelo_do_contexto(use_deepseek)]["max"])
    except Exception:
        return 600000 if modelo_do_contexto(use_deepseek) == "deepseek" else 900000


def consumo_da_rodada():
    try:
        return int(estado.get("consumo_da_rodada") or 0)
    except (TypeError, ValueError):
        return 0


def chamadas_da_rodada():
    try:
        return int(estado.get("chamadas_da_rodada") or 0)
    except (TypeError, ValueError):
        return 0


def registrar_consumo(tokens):
    """Soma o tamanho da chamada ao consumo da rodada."""
    try:
        tokens = int(tokens or 0)
    except (TypeError, ValueError):
        return 0
    if tokens <= 0:
        return 0
    estado["consumo_da_rodada"] = consumo_da_rodada() + tokens
    estado["chamadas_da_rodada"] = chamadas_da_rodada() + 1
    return estado["consumo_da_rodada"]


def truncar_cabeca_cauda(texto, max_chars=3000, aviso=None):
    if len(texto) <= max_chars:
        return texto
    head = int(max_chars * 0.6)
    tail = int(max_chars * 0.4)
    removidos = len(texto) - max_chars
    if aviso is None:
        aviso = (
            f"[...TRUNCADO: {removidos} caracteres no meio. "
            "Releia o trecho com tool_ler_trecho_arquivo se precisar.]"
        )
    else:
        aviso = aviso.replace("{removidos}", str(removidos))
    return texto[:head] + f"\n{aviso}\n" + texto[-tail:]

def truncar_mensagem_historico(texto, max_linhas=200, max_chars=25000):
    if not texto:
        return ""
    if len(texto) <= max_chars and texto.count("\n") + 1 <= max_linhas:
        return texto
    linhas = texto.split("\n")
    total = len(linhas)
    head_n = max(1, max_linhas // 2)
    tail_n = max(1, max_linhas - head_n)
    head = "\n".join(linhas[:head_n])
    tail = "\n".join(linhas[-tail_n:]) if total > head_n else ""
    removidas = max(0, total - head_n - tail_n)
    removidos = max(0, len(texto) - len(head) - len(tail))
    marcador = (
        f"\n[...TRUNCADO: {removidas} linhas / {removidos} caracteres removidos do histórico "
        f"para não estourar o contexto. O texto completo segue salvo em disco; peça ao usuário "
        f"para reenviar o trecho específico se precisar.]\n"
    )
    return head + marcador + tail

def compactar_historico(historico, max_chars=3000):
    compactou = False
    for content in historico:
        for part in getattr(content, "parts", []) or []:
            fr = getattr(part, "function_response", None)
            if not fr:
                continue
            try:
                resp = fr.response
                if isinstance(resp, dict) and isinstance(resp.get("result"), str):
                    resultado = resp["result"]
                    if len(resultado) > max_chars:
                        resp["result"] = truncar_cabeca_cauda(resultado, max_chars)
                        compactou = True
                elif isinstance(resp, str) and len(resp) > max_chars:
                    fr.response = truncar_cabeca_cauda(resp, max_chars)
                    compactou = True
            except Exception:
                continue
    return compactou

def texto_de_content(content):
    textos = []
    for part in getattr(content, "parts", []) or []:
        t = getattr(part, "text", None)
        if t:
            textos.append(t)
    return "\n".join(textos)

def texto_completo_de_content(content):
    partes = []
    for part in getattr(content, "parts", []) or []:
        t = getattr(part, "text", None)
        if t:
            partes.append(t)
            continue
        fc = getattr(part, "function_call", None)
        if fc is not None:
            try:
                partes.append(json.dumps({"name": getattr(fc, "name", ""), "args": getattr(fc, "args", {})}, ensure_ascii=False))
            except Exception:
                partes.append(str(fc))
            continue
        fr = getattr(part, "function_response", None)
        if fr is not None:
            try:
                partes.append(json.dumps({"name": getattr(fr, "name", ""), "response": getattr(fr, "response", {})}, ensure_ascii=False))
            except Exception:
                partes.append(str(fr))
    return "\n".join(partes)

def tokens_historico(historico):
    return sum(contar_tokens(texto_completo_de_content(c)) for c in historico)

def obter_encoder_tokens():
    global token_encoder
    if token_encoder is None:
        try:
            import tiktoken
            token_encoder = tiktoken.get_encoding("cl100k_base")
        except Exception:
            token_encoder = False
    return token_encoder if token_encoder is not False else None

def contar_tokens(texto):
    if not texto:
        return 0
    enc = obter_encoder_tokens()
    if enc is not None:
        try:
            return len(enc.encode(texto))
        except Exception:
            pass
    return max(1, len(texto) // 4)

RESUMO_GEMINI_MAX_CHARS = 120000
TRUNCAR_RESULTADO_GEMINI = (4000, 1500, 500)


def resumir_com_llm(texto, use_deepseek=False):
    from google.genai import types
    if not use_deepseek and len(texto) > RESUMO_GEMINI_MAX_CHARS:
        texto = truncar_cabeca_cauda(texto, RESUMO_GEMINI_MAX_CHARS,
                                     aviso="[...{removidos} caracteres antigos fora do resumo...]")
    prompt = (
        "Resuma a conversa abaixo em um único parágrafo técnico e conciso, preservando TODAS as "
        "decisões, fatos, números, nomes de arquivos, caminhos, funções e conclusões importantes. "
        "Não omita detalhes técnicos relevantes. Responda apenas com o resumo, sem introdução.\n\n"
        f"{texto}"
    )
    try:
        if use_deepseek:
            resp = get_deepseek_client().chat.completions.create(
                model="deepseek-flash",
                messages=[
                    {"role": "system", "content": "Você é um resumidor de conversas técnicas de desenvolvimento."},
                    {"role": "user", "content": prompt},
                ],
            )
            return (resp.choices[0].message.content or "").strip() or None
        try:
            from src.backend.ai.base import chamar_gemini_com_rotacao
            resp = chamar_gemini_com_rotacao(
                [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])],
                types.GenerateContentConfig(
                    temperature=0.2,
                    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                ),
                "gemini-flash",
                False,
            )
            texto = (resp.text or "").strip()
            if texto:
                return texto
        except Exception:
            pass
        for modelo in ("gemini-3.5-flash-lite", "gemini-3.8-flash"):
            try:
                resp = get_gemini_client().models.generate_content(
                    model=modelo,
                    contents=[types.Content(role="user", parts=[types.Part.from_text(text=prompt)])],
                    config=types.GenerateContentConfig(
                        temperature=0.2,
                        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                    ),
                )
                texto = (resp.text or "").strip()
                if texto:
                    return texto
            except Exception:
                continue
        return None
    except Exception:
        return None

def _caminho_dos_resumos():
    from src.backend.config import DATA_DIR
    from src.backend.state import chave_do_workspace
    chave = "".join(c for c in (chave_do_workspace() or "principal") if c.isalnum() or c in "-_") or "principal"
    return os.path.join(DATA_DIR, "resumos_do_historico", f"{chave}.json")


def _assinatura_do_prefixo(hist, ate):
    h = hashlib.sha1()
    for c in hist[:ate]:
        h.update(texto_completo_de_content(c).encode("utf-8", "replace"))
        h.update(b"\x1e")
    return h.hexdigest()


def _guardar_resumos_no_disco():
    try:
        caminho = _caminho_dos_resumos()
        os.makedirs(os.path.dirname(caminho), exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(estado.get("resumos_do_historico") or {}, f, ensure_ascii=False)
    except Exception:
        pass


def _carregar_resumos_do_disco(hist):
    cache = {}
    try:
        with open(_caminho_dos_resumos(), "r", encoding="utf-8") as f:
            dados = json.load(f)
    except Exception:
        return cache
    if not isinstance(dados, dict):
        return cache
    for modelo, guardado in dados.items():
        if not isinstance(guardado, dict):
            continue
        ate = int(guardado.get("ate") or 0)
        resumo = guardado.get("resumo")
        assinatura = guardado.get("assinatura")
        if not resumo or not (0 < ate <= len(hist)):
            continue
        if not assinatura or assinatura != _assinatura_do_prefixo(hist, ate):
            continue
        cache[modelo] = {"ate": ate, "resumo": resumo, "assinatura": assinatura}
    return cache


def apagar_resumos_do_disco():
    try:
        os.remove(_caminho_dos_resumos())
    except OSError:
        pass


def _vista_do_cache(modelo, hist):
    if not hist:
        return None
    cache = estado.get("resumos_do_historico")
    if not isinstance(cache, dict):
        cache = {}
        estado["resumos_do_historico"] = cache
    if not cache:
        carregado = _carregar_resumos_do_disco(hist)
        if carregado:
            estado["resumos_do_historico"] = carregado
            cache = carregado
    guardado = cache.get(modelo) or {}
    ate = int(guardado.get("ate") or 0)
    if not guardado.get("resumo") or not (0 < ate <= len(hist)):
        return None
    assinatura = guardado.get("assinatura")
    if assinatura and assinatura != _assinatura_do_prefixo(hist, ate):
        return None
    from google.genai import types
    cabeca = [types.Content(role="model", parts=[types.Part.from_text(text=guardado["resumo"])])]
    return cabeca + hist[ate:]


def alvo_do_historico(teto):
    return max(1000, int(teto * 0.7))


def espaco_das_recentes(teto):
    alvo = alvo_do_historico(teto)
    return max(500, int((alvo - RESERVA_DO_RESUMO) * OCUPACAO_DAS_RECENTES))


def reserva_do_teto(teto):
    alvo = alvo_do_historico(teto)
    recentes = espaco_das_recentes(teto)
    total = max(0, teto - recentes)
    rodada = max(0, teto - alvo)
    folga = max(0, alvo - recentes - RESERVA_DO_RESUMO)
    resumo = max(0, total - rodada - folga)
    return {"total": total, "rodada": rodada, "folga": folga, "resumo": resumo}


def recentes_que_cabem(tokens_por_mensagem, espaco):
    soma = 0
    contadas = 0
    for tokens in reversed(tokens_por_mensagem):
        if contadas and soma + tokens > espaco:
            break
        soma += tokens
        contadas += 1
    return contadas


def historico_para_o_modelo(use_deepseek=False):
    """O historico da chamada, ja no teto DESTE modelo, sem apagar a conversa guardada.

    O que esta em estado["historico_chat"] e a conversa da area, uma so. Quando
    ela nao cabe no teto do modelo em uso, aqui se monta uma vista (antigas
    resumidas por IA + recentes) so para a chamada; o historico guardado fica
    inteiro, para o outro modelo - que tem o proprio teto - continuar a ver tudo.
    """
    from google.genai import types

    hist = estado.get("historico_chat", [])
    if not hist:
        return hist
    teto = limite_tokens(use_deepseek=use_deepseek)
    if tokens_historico(hist) <= teto:
        return hist
    alvo = alvo_do_historico(teto)
    modelo = modelo_do_contexto(use_deepseek)
    vista = _vista_do_cache(modelo, hist)
    if vista is not None and tokens_historico(vista) <= alvo:
        return vista
    n_recentes = recentes_que_cabem(
        [contar_tokens(texto_completo_de_content(c)) for c in hist],
        espaco_das_recentes(teto),
    )
    recentes = hist[-n_recentes:] if n_recentes else hist
    antigas = hist[:-n_recentes] if n_recentes else hist
    texto_antigas = "\n".join(
        f"[{getattr(c, 'role', '?')}]: {texto_de_content(c).strip()}"
        for c in antigas
        if texto_de_content(c).strip()
    )
    resumo_texto = resumir_com_llm(texto_antigas, use_deepseek) if texto_antigas else None
    cabeca = []
    if resumo_texto:
        bloco_resumo = (
            "=== RESUMO DA CONVERSA ANTERIOR (gerado por IA para liberar contexto) ===\n"
            f"{resumo_texto}"
        )
        cabeca = [types.Content(role="model", parts=[types.Part.from_text(text=bloco_resumo)])]
        cache = estado.get("resumos_do_historico")
        if not isinstance(cache, dict):
            cache = {}
            estado["resumos_do_historico"] = cache
        cache[modelo] = {"ate": len(antigas), "resumo": bloco_resumo,
                         "assinatura": _assinatura_do_prefixo(hist, len(antigas))}
        _guardar_resumos_no_disco()
    while len(recentes) > 1 and tokens_historico(cabeca + recentes) > alvo:
        recentes = recentes[1:]
    if tokens_historico(cabeca + recentes) > alvo:
        for i, c in enumerate(recentes):
            texto = texto_de_content(c)
            reduzido = truncar_cabeca_cauda(texto, 12000)
            if reduzido != texto:
                recentes[i] = types.Content(role=getattr(c, "role", "user") or "user",
                                            parts=[types.Part.from_text(text=reduzido)])
            if tokens_historico(cabeca + recentes) <= alvo:
                break
    estado["compactacoes_contexto"] = estado.get("compactacoes_contexto", 0) + 1
    return cabeca + recentes


def _indices_com_resposta(historico):
    return [i for i, c in enumerate(historico)
            if any(getattr(p, "function_response", None) for p in (getattr(c, "parts", None) or []))]


def _pares_de_ferramenta(historico):
    pares = []
    for i, c in enumerate(historico):
        partes = getattr(c, "parts", None) or []
        if not any(getattr(p, "function_call", None) for p in partes) or i + 1 >= len(historico):
            continue
        seguintes = getattr(historico[i + 1], "parts", None) or []
        if any(getattr(p, "function_response", None) for p in seguintes):
            pares.append(i)
    return pares


def poupar_budget_gemini(historico):
    """Mantem o historico da rodada dentro do teto do Gemini: corta trocas de ferramenta antigas.

    Sem isto o historico de uma rodada longa crescia com cada resultado de
    ferramenta e cada chamada levava dezenas de milhares de tokens, estourando o
    limite de tokens por minuto do nivel gratuito.
    """
    teto = limite_tokens(use_deepseek=False)
    if tokens_historico(historico) <= teto:
        return False
    reduziu = False
    for max_chars in TRUNCAR_RESULTADO_GEMINI:
        indices = _indices_com_resposta(historico)
        if len(indices) < 2:
            break
        if compactar_historico(historico[:indices[-1]], max_chars=max_chars):
            reduziu = True
        if tokens_historico(historico) <= teto:
            return True
    while tokens_historico(historico) > teto:
        pares = _pares_de_ferramenta(historico)
        if len(pares) <= 1:
            break
        del historico[pares[0]:pares[0] + 2]
        reduziu = True
    for max_chars in TRUNCAR_RESULTADO_GEMINI:
        if tokens_historico(historico) <= teto:
            break
        if compactar_historico(historico, max_chars=max_chars):
            reduziu = True
    return reduziu

def texto_de_ferramentas(ferramentas):
    if not ferramentas:
        return ""
    partes = []
    for f in ferramentas:
        dados = None
        for metodo in ("model_dump", "to_json_dict"):
            m = getattr(f, metodo, None)
            if not callable(m):
                continue
            try:
                dados = m(exclude_none=True)
            except TypeError:
                try:
                    dados = m()
                except Exception:
                    continue
            except Exception:
                continue
            if dados is not None:
                break
        if dados is None:
            dados = {
                "name": getattr(f, "name", ""),
                "description": getattr(f, "description", ""),
            }
        try:
            partes.append(json.dumps(dados, ensure_ascii=False))
        except Exception:
            partes.append(str(dados))
    return "\n".join(partes)

def medir_contexto(extra_texto="", system_text="", ferramentas=None, historico=None, tokens_base=0, fase="acumulado", use_deepseek=None):
    modelo = modelo_do_contexto(use_deepseek)
    if historico is None:
        historico = _vista_do_cache(modelo, estado.get("historico_chat", [])) or estado.get("historico_chat", [])
    usado = tokens_base + tokens_historico(historico)
    if system_text:
        usado += contar_tokens(system_text)
    if ferramentas:
        usado += contar_tokens(texto_de_ferramentas(ferramentas))
    if extra_texto:
        usado += contar_tokens(extra_texto)
    limite = janela_do_modelo(use_deepseek=use_deepseek)
    percent = (usado / limite) * 100 if limite else 0.0
    emit_event(
        "context_usage",
        usado=usado,
        limite=limite,
        percent=round(min(100.0, percent), 1),
        compactacoes=estado.get("compactacoes_contexto", 0),
        fase=fase,
        usado_rodada=consumo_da_rodada(),
        chamadas_rodada=chamadas_da_rodada(),
    )
    return usado
