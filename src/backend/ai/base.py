import base64
import json
import threading
import time

from src.backend.ai.context import ErroContextoExcedido, eh_erro_contexto_limite, eh_erro_transitorio
from src.backend.ai.deepseek import get_deepseek_client
from src.backend.services import creditos
from src.backend.state import chave_do_workspace, emit_event, estado


class ErroCancelado(Exception):
    """O turno foi cancelado pelo utilizador (Stop) durante a espera ou a chamada a API."""


def _chamar_ou_cancelar(funcao, cancelavel):
    """Corre a chamada a API sem deixar o Stop pendurado.

    Com o turno cancelavel a chamada corre num fio proprio e o fio do turno olha
    a bandeira de cancelamento a cada 0,2 s: carregar no Stop aborta a rodada na
    hora - a chamada pendurada fica para tras e morre sozinha no timeout, em vez
    de prender o turno (e o interruptor da interface) ate a API responder.
    """
    if not cancelavel:
        return funcao()
    caixa = {}

    def _alvo():
        try:
            caixa["resposta"] = funcao()
        except Exception as erro:
            caixa["erro"] = erro

    fio = threading.Thread(target=_alvo, name="chamada-cancelavel", daemon=True)
    fio.start()
    while fio.is_alive():
        if estado.get("cancel_requested"):
            raise ErroCancelado("cancelado pelo utilizador")
        fio.join(0.2)
    if "erro" in caixa:
        raise caixa["erro"]
    return caixa.get("resposta")


def _dormir_ou_cancelar(segundos, cancelavel):
    """Espera do retry que acorda no Stop (em fatias de 0,2 s quando cancelavel)."""
    if not cancelavel:
        time.sleep(segundos)
        return
    prazo = time.time() + segundos
    while True:
        if estado.get("cancel_requested"):
            raise ErroCancelado("cancelado pelo utilizador")
        resto = prazo - time.time()
        if resto <= 0:
            return
        time.sleep(min(0.2, resto))


def gerar_texto(prompt, instrucao, temperatura=0.0, use_deepseek=False):
    """Uma resposta do modelo SEM ferramentas: um prompt, um texto de volta.

    E o caminho curto para as tarefas internas do programa que nao precisam de
    raciocinio com ferramentas - etiquetas da arvore, traducao das notas. Uma
    mensagem, uma resposta, o mesmo retry do chat.
    """
    from google.genai import types

    config = types.GenerateContentConfig(system_instruction=instrucao, temperature=temperatura)
    historico = [types.Content(role="user", parts=[types.Part.from_text(text=prompt)])]
    resposta = chamar_api_com_retry(historico, config, use_deepseek=use_deepseek)
    return getattr(resposta, "text", "") or ""


def json_da_resposta(texto):
    """Primeiro JSON (objeto ou lista) que a resposta do modelo traz, ou None.

    Os modelos devolvem o JSON com texto a volta - ou dentro de um bloco de codigo
    - com frequencia. O recorte vai do primeiro delimitador ao ULTIMO fecho, que e
    o que funciona nos dois formatos; o candidato mais a esquerda e tentado
    primeiro, senao `[{...}]` seria lido como o objeto de dentro.
    """
    if not texto:
        return None
    bruto = str(texto)
    candidatos = [par for par in ((bruto.find("{"), "}"), (bruto.find("["), "]")) if par[0] >= 0]
    for inicio, fecho in sorted(candidatos, key=lambda par: par[0]):
        fim = bruto.rfind(fecho)
        if fim <= inicio:
            continue
        try:
            return json.loads(bruto[inicio:fim + 1])
        except json.JSONDecodeError:
            continue
    return None


def converter_schema_google_para_openai(schema):
    if not schema:
        return {"type": "object", "properties": {}}
    res = {"type": getattr(schema, "type", "string").lower() if isinstance(getattr(schema, "type", ""), str) else "object"}
    if getattr(schema, "description", None):
        res["description"] = schema.description
    if hasattr(schema, 'properties') and schema.properties:
        res["properties"] = {k: converter_schema_google_para_openai(v) for k, v in schema.properties.items()}
    if hasattr(schema, 'required') and schema.required:
        res["required"] = schema.required
    if hasattr(schema, 'enum') and schema.enum:
        res["enum"] = schema.enum
    if getattr(schema, "items", None):
        res["items"] = converter_schema_google_para_openai(schema.items)
    return res

def _imagem_da_parte(parte):
    """(mime, base64) de uma parte com imagem embutida; None se a parte nao for imagem."""
    inline = getattr(parte, "inline_data", None)
    dados = getattr(inline, "data", None) if inline else None
    if not dados:
        return None
    mime = getattr(inline, "mime_type", None) or "image/png"
    if isinstance(dados, str):
        return mime, dados
    return mime, base64.b64encode(dados).decode("ascii")

def _conteudo_para_deepseek(texto, imagens):
    """Conteudo de uma mensagem: string simples, ou os blocos multimodais do guia.

    A API aceita imagens SO em mensagens do utilizador - nas outras responde 400 -
    e nesse caso o content deixa de ser texto e passa a ser uma LISTA de blocos
    (um de texto, um image_url por imagem, em data URL base64).
    """
    if not imagens:
        return texto
    blocos = []
    if texto:
        blocos.append({"type": "text", "text": texto})
    for mime, dados in imagens:
        blocos.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{dados}"}})
    return blocos

def _modelo_gemini(ai_model):
    """Nome do modelo Gemini para o identificador escolhido no frontend."""
    return {
        "gemini-flash": "gemini-3.8-flash",
        "gemini": "gemini-3.1-pro-preview-customtools",
    }.get(ai_model, ai_model if str(ai_model).startswith("gemini-") else "gemini-3.1-pro-preview-customtools")


_GEMINI_CADEIA = {
    "gemini": ("gemini-3.1-pro-preview-customtools", "gemini-3.8-flash", "gemini-3.5-flash-lite"),
    "gemini-flash": ("gemini-3.8-flash", "gemini-3.5-flash-lite"),
}


def _modelos_gemini_em_ordem(ai_model):
    """Cadeia de modelos Gemini: o pedido primeiro, depois os Flash que o nivel gratuito inclui.

    O nivel gratuito do AI Studio nao tem cota nos modelos Pro (RPD 0) e tem
    cota pequena no Flash. Quando um modelo responde 429 (cota), 503 (procura
    alta) ou 404, a chamada desce para o seguinte da cadeia em vez de morrer. O
    modelo que respondeu por ultimo passa a ser o primeiro das chamadas
    seguintes, para nao repetir a falha a cada pedido.
    """
    from src.backend.ai import gemini

    cadeia = []
    for nome in _GEMINI_CADEIA.get(ai_model, (_modelo_gemini(ai_model), "gemini-3.8-flash", "gemini-3.5-flash-lite")):
        if nome not in cadeia:
            cadeia.append(nome)
    preferido = gemini.modelo_preferido()
    if preferido in cadeia:
        cadeia.remove(preferido)
        cadeia.insert(0, preferido)
    return ([n for n in cadeia if not gemini.modelo_castigado(n)]
            + [n for n in cadeia if gemini.modelo_castigado(n)])


def _anotar_cache_do_prompt(response):
    """Diz em voz alta quanto do prompt veio da cache de disco da DeepSeek.

    A API cobra 0,1x pelos tokens reaproveitados e devolve o tempo ate ao
    primeiro token muito menor - mas SO se o prefixo for identico ao de um
    pedido anterior. Sem este numero ninguem sabe se a cache esta a bater.
    """
    uso = getattr(response, "usage", None)
    if uso is None:
        return None
    acertos = int(getattr(uso, "prompt_cache_hit_tokens", 0) or 0)
    falhas = int(getattr(uso, "prompt_cache_miss_tokens", 0) or 0)
    total = acertos + falhas
    if not total:
        return None
    percentagem = 100.0 * acertos / total
    estado["cache_do_prompt"] = {"acertos": acertos, "falhas": falhas, "percentagem": round(percentagem, 1)}
    return estado["cache_do_prompt"]


def _modelo_deepseek(ai_model):
    """Nome do modelo DeepSeek para o identificador escolhido no frontend."""
    return {
        "deepseek-v4-pro": "deepseek-v4-pro",
    }.get(ai_model, "deepseek-flash")


def _modelos_deepseek_em_ordem(ai_model):
    """O modelo pedido primeiro; se ele cair, a outra versao DeepSeek assume."""
    pedido = _modelo_deepseek(ai_model)
    alternativas = ["deepseek-flash", "deepseek-v4-pro"]
    if pedido not in alternativas:
        return [pedido]
    return [pedido] + [m for m in alternativas if m != pedido]


def _avisar_troca_de_modelo(de, para):
    """Aviso na barra de status quando uma rota de IA cai e outra assume."""
    try:
        from src.backend.state import emit_event
        emit_event("status", message=f"{de} caiu ou ficou indisponivel; mudei para {para} e continuo daqui.")
    except Exception:
        print(f"[API] {de} caiu; mudando para {para}.")


def mensagem_amigavel_de_erro(exc):
    """Frase curta para erros conhecidos da API; None quando nao ha traducao.

    O erro cru da OpenAI ('Error code: 402 - {...}') nao diz nada a quem le: a
    funcao troca-o por uma frase clara na barra de status. O que nao for
    reconhecido volta como None e o chamador usa o erro original.
    """
    texto = str(exc)
    status = getattr(exc, "status_code", None)
    if status == 402 or "insufficient balance" in texto.lower():
        return "Saldo insuficiente na conta da API. Recarregue o credito para eu continuar."
    if status == 401 or "invalid api key" in texto.lower():
        return "Chave da API invalida ou expirada. Verifique-a na configuracao."
    if status == 429 or "rate limit" in texto.lower():
        return "Limite de requisicoes atingido. Tente de novo em instantes."
    return None


def chamar_api_com_retry(historico, config, max_tentativas=5, use_deepseek=False, ai_model="gemini", pensar=None,
                          cancelavel=False):
    """Resposta do modelo, com retry e - no DeepSeek - troca automatica de versao.

    Se a versao pedida cair (modelo inexistente ou esgotamento das tentativas), a
    outra versao DeepSeek assume e o aviso sai na barra de status, para a rodada
    nao morrer calada nem ficar presa a espera de um servico caido.

    `pensar` liga ou desliga a cadeia de raciocinio do DeepSeek (que vem LIGADA
    por padrao na API). None deixa o padrao da API; False e para trabalho leve,
    onde o raciocinio so gasta tempo e tokens.

    `cancelavel` e do turno do chat: a espera do retry e a propria chamada
    passam a acordar no Stop na hora (ErroCancelado). As chamadas internas
    (subagentes, traducao, etiquetas) ficam com False e nao sao abortadas por ele.
    """
    modelos = _modelos_deepseek_em_ordem(ai_model) if use_deepseek else [ai_model]
    ultimo_erro = None
    for idx, modelo_atual in enumerate(modelos):
        try:
            return _chamar_com_retry_interno(historico, config, max_tentativas, use_deepseek, modelo_atual, pensar,
                                             cancelavel=cancelavel)
        except (ErroContextoExcedido, ErroCancelado):
            raise
        except Exception as e:
            ultimo_erro = e
            if idx + 1 < len(modelos):
                _avisar_troca_de_modelo(modelo_atual, modelos[idx + 1])
                continue
            raise
    raise ultimo_erro


def _avisar_chave(rodou, rotulo):
    aviso = f"Cota esgotada em {rodou}; troquei para '{rotulo}' e sigo."
    print(f"[API] {aviso}")
    try:
        emit_event("status", message=aviso, workspace=chave_do_workspace())
    except Exception:
        pass


_ESPERA_CURTA_GEMINI = 90.0
_MAX_ESPERAS_CURTAS = 6


def chamar_gemini_com_rotacao(historico, config, ai_model, cancelavel):
    """Chama o Gemini e, num 429, troca de chave (outro projeto do cofre) e de modelo.

    A conta do Google AI Studio tem cota POR PROJETO e POR MODELO, em tres
    eixos: pedidos por minuto, tokens de entrada por minuto (TPM) e pedidos
    por dia (RPD). Quando uma chave bate no limite, a chave do projeto
    seguinte assume na hora; quando todas as chaves do modelo batem no limite
    (ou o modelo da 503/timeout), desce-se para o modelo seguinte.

    O 429 pode ser do minuto (TPM: o pedido do chat chega perto dos 250 mil
    tokens de entrada por minuto do nivel gratuito) ou do dia. O proprio erro
    do Google diz quanto esperar ("Please retry in 32s" ou "in 11h33m"): a
    chave fica marcada ate la. Espera curta e aguardada e a volta e tentada de
    novo; espera longa (cota do dia) sobe na hora.
    """
    from src.backend.ai import gemini

    cadeia = _modelos_gemini_em_ordem(ai_model)

    def _pedido(modelo):
        return gemini.get_gemini_client().models.generate_content(
            model=modelo,
            contents=historico,
            config=config,
        )

    esperas = 0
    while True:
        ultimo_erro = None
        ultimo_429 = None
        for idx, modelo in enumerate(cadeia):
            tentadas = set()
            while True:
                atual = gemini.chave_gemini_atual()
                if atual in tentadas or gemini.chave_sem_cota(modelo, atual):
                    nova = gemini.proxima_chave_gemini(tentadas, modelo)
                    if not nova:
                        break
                    _avisar_chave(modelo, nova[0])
                    continue
                tentadas.add(atual)
                try:
                    resposta = _chamar_ou_cancelar(lambda m=modelo: _pedido(m), cancelavel)
                    gemini.anotar_modelo_preferido(modelo)
                    creditos.registar_google(resposta, modelo)
                    return resposta
                except ErroCancelado:
                    raise
                except Exception as e:
                    texto = str(e)
                    if "429" in texto or "RESOURCE_EXHAUSTED" in texto:
                        gemini.marcar_cota_esgotada(modelo, atual, gemini.segundos_ate_retry(texto) or 60.0)
                        ultimo_erro = e
                        ultimo_429 = e
                        nova = gemini.proxima_chave_gemini(tentadas, modelo)
                        if nova:
                            _avisar_chave(modelo, nova[0])
                            continue
                        break
                    if not any(x in texto for x in ("503", "UNAVAILABLE", "high demand", "404", "NOT_FOUND",
                                                    "timeout", "timed out", "DEADLINE", "ReadTimeout")):
                        raise
                    gemini.castigar_modelo(modelo)
                    ultimo_erro = e
                    break
            if idx + 1 < len(cadeia):
                _avisar_troca_de_modelo(modelo, cadeia[idx + 1])

        espera = gemini.menor_espera_de_cota()
        if 0 < espera <= _ESPERA_CURTA_GEMINI and esperas < _MAX_ESPERAS_CURTAS:
            esperas += 1
            aviso = f"Limite de tokens por minuto do Gemini atingido; aguardo {int(espera) + 1}s e continuo."
            print(f"[API] {aviso}")
            try:
                emit_event("status", message=aviso, workspace=chave_do_workspace())
            except Exception:
                pass
            _dormir_ou_cancelar(espera + 0.5, cancelavel)
            continue

        if ultimo_erro is None:
            if espera > 0:
                raise RuntimeError(_texto_cota_esgotada(cadeia, espera))
            raise RuntimeError("Gemini: nenhuma chave disponivel para os modelos pedidos.")
        if ultimo_erro is ultimo_429 and espera > 300:
            raise RuntimeError(_texto_cota_esgotada(cadeia, espera))
        raise ultimo_erro


def _texto_cota_esgotada(cadeia, espera):
    horas = max(1, int(round(espera / 3600.0))) if espera > 3600 else 0
    quando = f" em ~{horas}h" if horas else f" em ~{int(espera / 60) + 1} min"
    return ("Limite do Gemini atingido nos projetos (" + ", ".join(cadeia) + "). "
            "Troque para o DeepSeek no botao + ou aguarde o limite abrir" + quando + ".")


def _chamar_com_retry_interno(historico, config, max_tentativas=5, use_deepseek=False, ai_model="gemini", pensar=None,
                              cancelavel=False):
    for tentativa in range(max_tentativas):
        if cancelavel and estado.get("cancel_requested"):
            raise ErroCancelado("cancelado pelo utilizador")
        try:
            if use_deepseek:
                mensagens_ds = []
                if config.system_instruction:
                    sys_text = ""
                    if isinstance(config.system_instruction, str):
                        sys_text = config.system_instruction
                    elif hasattr(config.system_instruction, 'parts'):
                        sys_text = "".join([p.text for p in config.system_instruction.parts if hasattr(p, 'text')])
                    else:
                        sys_text = str(config.system_instruction)
                    mensagens_ds.append({"role": "system", "content": sys_text})

                for i, h in enumerate(historico):
                    role = "assistant" if h.role == "model" else h.role
                    
                    is_tool_response = any(hasattr(p, 'function_response') and p.function_response for p in h.parts)
                    
                    if is_tool_response:
                        func_resp_index = 0
                        for p in h.parts:
                            if hasattr(p, 'function_response') and p.function_response:
                                mensagens_ds.append({
                                    "role": "tool",
                                    "tool_call_id": f"call_{i-1}_{func_resp_index}",
                                    "name": p.function_response.name,
                                    "content": json.dumps(p.function_response.response)
                                })
                                func_resp_index += 1
                        continue

                    texto_bruto = ""
                    reasoning_bruto = ""
                    tool_calls = []
                    func_call_index = 0
                    imagens = []
                    for p in h.parts:
                        if hasattr(p, 'text') and p.text:
                            texto_bruto += p.text
                        imagem = _imagem_da_parte(p)
                        if imagem:
                            imagens.append(imagem)
                        if hasattr(p, 'reasoning_content') and p.reasoning_content:
                            reasoning_bruto += p.reasoning_content
                        if hasattr(p, 'function_call') and p.function_call:
                            tool_calls.append({
                                "id": f"call_{i}_{func_call_index}",
                                "type": "function",
                                "function": {
                                    "name": p.function_call.name,
                                    "arguments": json.dumps(p.function_call.args)
                                }
                            })
                            func_call_index += 1

                    pensamento = reasoning_bruto.strip()
                    if "<think>" in texto_bruto and "</think>" in texto_bruto:
                        partes = texto_bruto.split("</think>", 1)
                        pensamento_tag = partes[0].replace("<think>", "").strip()
                        if pensamento_tag:
                            pensamento = pensamento_tag
                        conteudo_limpo = partes[1].strip() if len(partes) > 1 else ""
                    else:
                        conteudo_limpo = texto_bruto.strip()

                    msg_dict = {"role": role}
                    
                    msg_dict["content"] = _conteudo_para_deepseek(
                        conteudo_limpo if (conteudo_limpo or not tool_calls) else "",
                        imagens,
                    )
                    
                    if role == "assistant" and (pensamento or tool_calls):
                        msg_dict["reasoning_content"] = pensamento
                    
                    if tool_calls:
                        msg_dict["tool_calls"] = tool_calls
                    
                    mensagens_ds.append(msg_dict)

                ds_tools = []
                if config.tools:
                    for tool in config.tools:
                        for f in tool.function_declarations:
                            ds_tools.append({
                                "type": "function",
                                "function": {
                                    "name": f.name,
                                    "description": f.description,
                                    "parameters": converter_schema_google_para_openai(getattr(f, 'parameters', None))
                                }
                            })

                pedido = {
                    "model": _modelo_deepseek(ai_model),
                    "messages": mensagens_ds,
                    "tools": ds_tools if ds_tools else None,
                }
                if pensar is not None:
                    pedido["extra_body"] = {"thinking": {"type": "enabled" if pensar else "disabled"}}
                    if pensar:
                        pedido["reasoning_effort"] = "high"
                response = _chamar_ou_cancelar(
                    lambda p=pedido: get_deepseek_client().chat.completions.create(**p), cancelavel)
                _anotar_cache_do_prompt(response)
                creditos.registar(response, pedido.get("model"))

                res_msg = response.choices[0].message
                
                class MockResponse:
                    def __init__(self, msg_obj):
                        self.text = msg_obj.content or ""
                        self.reasoning_content = getattr(msg_obj, 'reasoning_content', None)
                        self.function_calls = []
                        parts = []
                        
                        if self.reasoning_content:
                            parts.append(type('obj', (object,), {
                                'text': f"<think>\n{self.reasoning_content}\n</think>\n",
                                'reasoning_content': self.reasoning_content
                            }))
                        
                        parts.append(type('obj', (object,), {'text': self.text}))

                        if msg_obj.tool_calls:
                            for tc in msg_obj.tool_calls:
                                try:
                                    args = json.loads(tc.function.arguments)
                                except json.JSONDecodeError:
                                    args = {"error": "JSON inválido", "raw": tc.function.arguments}
                                self.function_calls.append(type('obj', (object,), {'name': tc.function.name, 'args': args}))
                                parts.append(type('obj', (object,), {
                                    'text': None,
                                    'function_call': type('obj', (object,), {'name': tc.function.name, 'args': args})
                                }))

                        self.candidates = [type('obj', (object,), {
                            'content': type('obj', (object,), {'role': 'model', 'parts': parts})
                        })]
                        self.usage_metadata = None

                return MockResponse(res_msg)

            else:
                from google.genai import types

                if config is None:
                    config = types.GenerateContentConfig()

                config.automatic_function_calling = types.AutomaticFunctionCallingConfig(disable=True)
                
                config.http_options = types.HttpOptions(timeout=30000)

                return chamar_gemini_com_rotacao(historico, config, ai_model, cancelavel)

        except ErroCancelado:
            raise
        except Exception as e:
            ultimo_erro = e
            msg = str(e)
            
            if eh_erro_contexto_limite(msg):
                raise ErroContextoExcedido(msg) from e
                
            if eh_erro_transitorio(msg):
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                    tempo_espera = 30 * (tentativa + 1)
                    log_msg = f"[API] Cota limite excedida (429). Tentativa {tentativa + 1}/{max_tentativas}. Aguardando {tempo_espera}s..."
                else:
                    tempo_espera = 2 ** (tentativa + 1)
                    log_msg = f"[API] Erro de Serviço Interno. ({type(e).__name__}). Tentativa {tentativa + 1}/{max_tentativas}. Aguardando {tempo_espera}s..."

                print(log_msg)
                try:
                    emit_event("status", message=log_msg.replace("[API] ", ""), workspace=chave_do_workspace())
                except Exception:
                    pass
                _dormir_ou_cancelar(tempo_espera, cancelavel)
                continue
                
            raise e

    provedor = "DeepSeek" if use_deepseek else "Gemini"
    if "429" in str(ultimo_erro) or "RESOURCE_EXHAUSTED" in str(ultimo_erro):
        raise RuntimeError("Atingiu o limite de cota RPD/RPM. Tente mais tarde.") from ultimo_erro

    raise RuntimeError(f"Falha ao conectar com o {provedor} após {max_tentativas} tentativas. Erro: {ultimo_erro}") from ultimo_erro
