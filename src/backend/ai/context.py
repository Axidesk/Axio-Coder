import os
import json

from src.backend.state import estado, emit_event
from src.backend.ai.gemini import get_gemini_client
from src.backend.ai.deepseek import get_deepseek_client

LIMITE_TOKENS_HISTORICO_GLOBAL = int(os.getenv("LIMITE_TOKENS_HISTORICO", "200000"))
LIMITE_TOKENS_HISTORICO_MAX = int(os.getenv("LIMITE_TOKENS_HISTORICO_MAX", "1000000"))
LIMITE_TOKENS_HISTORICO_GEMINI = int(os.getenv("LIMITE_TOKENS_HISTORICO_GEMINI", "30000"))
MANTER_RECENTES_GLOBAL = 12
TETO_AUTOMATICO_LIMIAR = float(os.getenv("TETO_AUTOMATICO_LIMIAR", "85"))
TETO_AUTOMATICO_PASSOS = int(os.getenv("TETO_AUTOMATICO_PASSOS", "2"))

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

def limite_tokens(use_deepseek=None):
    """Teto do historico em tokens.

    No Gemini o teto e mais baixo e ajustavel na aba Uso de dados: o nivel
    gratuito limita os tokens de entrada por minuto (250 mil por projeto) e cada
    chamada leva tambem a instrucao e as ferramentas - com o historico inteiro
    um pedido sozinho estourava o minuto.
    """
    ajustado = estado.get("limite_tokens_contexto")
    base = int(ajustado) if ajustado else LIMITE_TOKENS_HISTORICO_GLOBAL
    base = max(1000, min(base, LIMITE_TOKENS_HISTORICO_MAX))
    if use_deepseek is False:
        teto_gemini = LIMITE_TOKENS_HISTORICO_GEMINI
        try:
            from src.backend.services import uso_dados
            teto_gemini = int(uso_dados.opcoes().get("teto_gemini") or teto_gemini)
        except Exception:
            pass
        base = min(base, teto_gemini)
    return base


def ajustar_teto_automatico(percent):
    """Sobe o teto quando a memoria da rodada se aproxima do limite, e diz por que.

    Sem isto o teto era 100% manual: a rodada chegava aos 200 mil tokens e a
    compactacao comecava a substituir conversa por resumo, mesmo com o modelo a
    aceitar um milhao. A subida e deliberada e escassa - limiar alto, dois passos
    por sessao no maximo, nunca abaixo do padrao do .env e cada passo anunciado
    com o motivo -, porque teto maior significa pedido maior em TODA chamada, ou
    seja custo real. Devolve True quando subiu.
    """
    teto = limite_tokens()
    if percent < TETO_AUTOMATICO_LIMIAR or teto >= LIMITE_TOKENS_HISTORICO_MAX:
        return False
    if teto < LIMITE_TOKENS_HISTORICO_GLOBAL:
        return False
    if estado.get("tetos_automaticos", 0) >= TETO_AUTOMATICO_PASSOS:
        return False
    novo = min(LIMITE_TOKENS_HISTORICO_MAX, teto * 2)
    estado["limite_tokens_contexto"] = novo
    estado["tetos_automaticos"] = estado.get("tetos_automaticos", 0) + 1
    motivo = f"a memoria da rodada chegou a {percent:.0f}% do teto"
    emit_event("context_limit", anterior=teto, limite=novo,
               maximo=LIMITE_TOKENS_HISTORICO_MAX, motivo=motivo)
    emit_event("status", message="Memória da rodada reajustada.")
    return True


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
            from src.backend.ai.base import _chamar_gemini_com_rotacao
            resp = _chamar_gemini_com_rotacao(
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

def podar_historico_global(use_deepseek=False):
    from google.genai import types
    hist = estado.get("historico_chat", [])
    if not hist:
        return
    teto = limite_tokens(use_deepseek=use_deepseek)
    if tokens_historico(hist) <= teto:
        return
    antigas = hist[:-MANTER_RECENTES_GLOBAL]
    recentes = hist[-MANTER_RECENTES_GLOBAL:]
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
    while len(recentes) > 1 and tokens_historico(cabeca + recentes) > teto:
        recentes = recentes[1:]
    if tokens_historico(cabeca + recentes) > teto:
        for c in recentes:
            texto = texto_de_content(c)
            reduzido = truncar_cabeca_cauda(texto, 12000)
            if reduzido != texto:
                c.parts = [types.Part.from_text(text=reduzido)]
            if tokens_historico(cabeca + recentes) <= teto:
                break
    estado["historico_chat"] = cabeca + recentes
    estado["compactacoes_contexto"] = estado.get("compactacoes_contexto", 0) + 1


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
            if callable(m):
                try:
                    dados = m()
                    if dados is not None:
                        break
                except Exception:
                    continue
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
    if historico is None:
        historico = estado.get("historico_chat", [])
    usado = tokens_base + tokens_historico(historico)
    if system_text:
        usado += contar_tokens(system_text)
    if ferramentas:
        usado += contar_tokens(texto_de_ferramentas(ferramentas))
    if extra_texto:
        usado += contar_tokens(extra_texto)
    limite = limite_tokens(use_deepseek=use_deepseek)
    if use_deepseek is False and tokens_base:
        limite = limite + tokens_base
    percent = (usado / limite) * 100 if limite else 0.0
    acumulado = estado.get("contexto_absorvido", 0)
    estado["ultimo_uso_contexto"] = usado
    percent_acumulado = (acumulado / limite) * 100 if limite else 0.0
    if use_deepseek is not False and ajustar_teto_automatico(percent):
        limite = limite_tokens()
        percent = (usado / limite) * 100 if limite else 0.0
        percent_acumulado = (acumulado / limite) * 100 if limite else 0.0
    emit_event(
        "context_usage",
        usado=usado,
        limite=limite,
        percent=round(min(100.0, percent), 1),
        compactacoes=estado.get("compactacoes_contexto", 0),
        fase=fase,
        usado_sessao=usado,
        percent_sessao=round(min(100.0, percent), 1),
        usado_acumulado=acumulado,
        percent_acumulado=round(min(100.0, percent_acumulado), 1),
    )
