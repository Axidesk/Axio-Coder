import copy
import datetime
import json
import math
import re
import time

from src.backend.services import cena
from src.backend.services import mcp
from src.backend.services import mcp_cliente
from src.backend.services import unreal_log
from src.backend.tools.registry import register

RECUSA_DO_CADEADO = (
    "Cadeado dos MCPs FECHADO: instalar e remover e decisao do utilizador. "
    "Diz o que precisas e ele abre em Configuracoes -> MCP."
)


def _travar_se_fechado():
    return mcp.esta_travada()


def _resumo(servidor):
    estados = []
    if servidor.get("transporte"):
        estados.append(servidor["transporte"])
    if servidor.get("runtime"):
        estados.append(servidor["runtime"])
    if servidor.get("instalavel"):
        estados.append("instalavel")
    return ", ".join(estados) or "sem forma de instalacao"


def _achar_instalado(referencia):
    alvo = (referencia or "").strip().lower()
    if not alvo:
        return None
    instalados = mcp.listar_instalados()
    for servidor in instalados:
        if (servidor.get("nome") or "").lower() == alvo:
            return servidor
    candidatos = [
        servidor for servidor in instalados
        if alvo in (servidor.get("nome") or "").lower() or alvo in (servidor.get("titulo") or "").lower()
    ]
    if len(candidatos) == 1:
        return candidatos[0]
    return None


def _texto_do_resultado(resultado):
    partes = []
    for bloco in (resultado or {}).get("content") or []:
        if bloco.get("type") == "text":
            partes.append(bloco.get("text") or "")
        else:
            partes.append(json.dumps(bloco, ensure_ascii=False))
    if (resultado or {}).get("isError"):
        partes.insert(0, "[o servidor MCP assinalou erro]")
    return "\n".join(p for p in partes if p) or "(sem conteudo na resposta)"


NOME_DO_LOTE = "execute_tool_script"
PASSOS_MAXIMOS = 200
TEMPO_DO_DESLIZE = 0.72
DEPOIS_DA_CHAMADA = 0.08
FALHAS_IGUAIS_SEGUIDAS = 3
LINHAS_DO_LOG_NO_PASSO = 8
PROFUNDIDADE_DO_LOTE = 2
TETO_DA_LINHA = 1400
TETO_DA_LINHA_QUE_FALHOU = 1800
RESULTADO_DO_SCRIPT = 1600

_SINAL_DE_ERRO = re.compile(
    r"(?i)(assinalou erro|unknown tool|not found|traceback|exception|\berror\b|\bfalhou\b|failed)"
)


def _argumentos_da_chamada(argumentos):
    if isinstance(argumentos, str):
        try:
            argumentos = json.loads(argumentos or "{}")
        except ValueError:
            return None
    if argumentos is None:
        return {}
    return argumentos if isinstance(argumentos, dict) else None


def _envelope(dados):
    """Desembrulha o 'call_tool' ate a ferramenta real: devolve (nome, argumentos).

    O agente chama a ferramenta de tres formas - direta, com o conjunto a frente
    no nome, ou dentro do envelope 'call_tool'. Sem isto o script de lote ia
    inteiro para o editor numa chamada so, e o cursor nao tinha passo nenhum
    para acompanhar: ficava parado a leva toda.
    """
    corpo = _argumentos_da_chamada(dados) or {}
    nome = ""
    atual = corpo
    for _ in range(3):
        nome = nome or str(atual.get("tool_name") or atual.get("ferramenta") or "")
        dentro = atual.get("arguments")
        if dentro is None:
            dentro = atual.get("argumentos")
        seguinte = _argumentos_da_chamada(dentro) if dentro is not None else None
        if seguinte is None:
            break
        atual = seguinte
        if any(chave in atual for chave in ("script", "actor", "xform", "transform", "location")):
            break
    return nome, atual


def _chamar_passo(registro, ferramenta, dados):
    """Chama uma ferramenta do servidor aceitando o nome com o conjunto a frente.

    O 'execute_tool' de um script do editor leva o caminho completo
    ('editor_toolset.toolsets.scene.SceneTools.add_to_scene_from_asset'), mas a
    ponte MCP so conhece 'call_tool' com 'toolset_name' e 'tool_name' separados.
    Sem esta divisao o passo morria em "Tool ... not found" e o script inteiro
    nao criava nada.
    """
    nome = str(ferramenta or "")
    if nome != "call_tool" and "." in nome:
        conjunto, _, curto = nome.rpartition(".")
        return mcp_cliente.chamar(
            registro, "call_tool",
            {"toolset_name": conjunto, "tool_name": curto, "arguments": dados},
        )
    try:
        resposta = mcp_cliente.chamar(registro, nome, dados)
    except Exception as e:
        if "Unknown tool" not in str(e):
            raise
        return mcp_cliente.chamar(registro, "call_tool", {"tool_name": nome, "arguments": dados})
    texto = _texto_do_resultado(resposta)
    if ("Unknown tool" in texto) and nome != "call_tool":
        return mcp_cliente.chamar(registro, "call_tool", {"tool_name": nome, "arguments": dados})
    return resposta


def _ator_criado(resposta):
    """O ator que a chamada devolveu, quando devolveu um - e por onde o cursor se agarra.

    Um agente que construa por lote, ou que mande a peca sem 'xform' nenhum, nao
    deixa posicao na chamada: o ponteiro ficava parado enquanto as pecas nasciam.
    A resposta traz o 'refPath' do ator criado, e com ele o ponteiro volta a ter
    onde apontar sem gastar uma leitura a mais ao editor.
    """
    texto = resposta if isinstance(resposta, str) else _texto_do_resultado(resposta)
    achado = re.search(r'"refPath"\s*:\s*"([^"]+)"', texto or "")
    return achado.group(1) if achado else ""


def _valor_devolvido(resposta):
    """O que o script espera receber do 'execute_tool' - o mesmo dict do editor.

    O script do agente faz resultado['returnValue']['refPath']; um texto de log
    rebentava ali com 'string indices must be integers' e o lote caia calado no
    envio inteiro ao editor, sem cursor nenhum.
    """
    texto = _texto_do_resultado(resposta or {})
    try:
        dado = json.loads(texto)
    except ValueError:
        dado = None
    if isinstance(dado, dict):
        return dado
    referencia = _ator_criado(texto)
    return {"returnValue": {"refPath": referencia}} if referencia else {}


def _passo_pelo_mcp(registro, ferramenta, dados, indice, caixa=None, fundo=0):
    """Desenha o cursor onde a peca vai nascer, espera o deslize e so entao chama.

    A ordem e o que faz o movimento existir: publicado depois da chamada, o
    ponteiro so aparece quando a peca ja esta na cena - que e o que se lia como
    'os cursores nao acompanham'.
    """
    curto = str(dados.get("tool_name") or ferramenta.split(".")[-1])
    dentro = _script_de_dentro(ferramenta, dados) if fundo < PROFUNDIDADE_DO_LOTE else ""
    if dentro:
        feito = _executar_script_local(registro, dentro, fundo + 1)
        linha = f"[{indice}] lote dentro do lote correu aqui, passo a passo:\n{feito}"
        if caixa is not None:
            caixa["falhou"] = "FALHOU" in feito
        return linha
    nome_real, args_reais = _envelope(dados)
    desenho = {}
    try:
        cena.notar_alvo_de_mcp({"tool_name": nome_real or curto, "arguments": args_reais})
        desenho = cena.publicar() or {}
    except Exception as e:
        desenho = {"motivo": f"falhou: {e}"[:90]}
    time.sleep(TEMPO_DO_DESLIZE)
    try:
        resposta = _chamar_passo(registro, ferramenta, dados)
    except Exception as e:
        if caixa is not None:
            caixa["falhou"] = True
        return f"[{indice}] {curto}: FALHOU - {e}" + _rasto_do_log(espera=True)
    if caixa is not None:
        caixa["resposta"] = resposta
    try:
        if not desenho.get("visivel"):
            referencia = _ator_criado(resposta)
            if referencia:
                cena.notar_alvo_de_mcp({"actor": {"refPath": referencia}})
        cena.publicar()
    except Exception:
        pass
    time.sleep(DEPOIS_DA_CHAMADA)
    texto = _texto_do_resultado(resposta).replace(chr(10), " ").strip()
    falhou = bool(_SINAL_DE_ERRO.search(texto))
    if caixa is not None:
        caixa["falhou"] = falhou
    teto = TETO_DA_LINHA_QUE_FALHOU if falhou else TETO_DA_LINHA
    linha = f"[{indice}] {curto}: " + ("FALHOU - " if falhou else "") + texto[:teto]
    if len(texto) > teto:
        linha += f" ... (+{len(texto) - teto} chars; pedir so este passo para ver tudo)"
    if desenho and not desenho.get("visivel"):
        linha += f"  [cursor NAO desenhou: {desenho.get('motivo') or 'sem motivo'}]"
    return linha + _rasto_do_log(espera=falhou)


_MODULOS_DO_SCRIPT = {
    "json": json, "math": math, "time": time, "copy": copy, "re": re, "datetime": datetime,
}


def _importar_no_script(nome, globais=None, locais=None, de=None, nivel=0):
    """O script do lote precisa de 'import json'; o ambiente tem de o deixar importar.

    Medido a 2026-12-01: sem isto, TODOS os scripts dos agentes rebentavam na
    primeira linha ('ImportError: __import__ not found') antes de criarem uma
    unica peca. O lote caia calado no envio inteiro ao editor, as pecas nasciam
    todas no mesmo instante e o cursor ficava parado a leva toda.
    """
    raiz = str(nome or "").split(".")[0]
    modulo = _MODULOS_DO_SCRIPT.get(raiz)
    if modulo is None:
        raise ImportError(f"o script do lote nao pode importar '{nome}'")
    return modulo


def _ambiente_do_script(execute_tool, saidas=None):
    def _imprimir(*args, **kwargs):
        if saidas is not None:
            saidas.append(" ".join(str(a) for a in args))

    return {
        "execute_tool": execute_tool,
        "json": json,
        "math": math,
        "time": time,
        "__builtins__": {
            "__import__": _importar_no_script,
            "print": _imprimir, "str": str, "int": int, "float": float, "bool": bool,
            "len": len, "range": range, "list": list, "dict": dict, "tuple": tuple,
            "enumerate": enumerate, "zip": zip, "sorted": sorted, "round": round,
            "abs": abs, "min": min, "max": max, "sum": sum, "isinstance": isinstance,
            "Exception": Exception, "ValueError": ValueError, "TypeError": TypeError,
            "KeyError": KeyError, "IndexError": IndexError,
        },
    }


def _script_do_lote(ferramenta, dados):
    script = _script_de_dentro(ferramenta, dados)
    if not script:
        return ""
    try:
        if not cena.a_ver():
            return ""
    except Exception:
        return ""
    return script


def _script_de_dentro(ferramenta, dados):
    """O 'execute_tool_script' que um agente chamou DENTRO do script dele.

    Medido a 2026-12-01: 16 chamadas tinham 'script' nos argumentos e iam
    inteiras ao editor, que as resolvia numa so vez - o cursor nao tinha passo
    nenhum para acompanhar e o agente ficava com um ponto unico a leva toda.
    """
    nome, args = _envelope(dados)
    if (ferramenta or "").split(".")[-1] != NOME_DO_LOTE and (nome or "").split(".")[-1] != NOME_DO_LOTE:
        return ""
    return str((args or {}).get("script") or "").strip()


def _contar_falha_repetida(linha, repetida, indice):
    """Trava a leva quando o mesmo erro se repete: insistir so gasta chamadas.

    Medido a 2026-12-01: 40 passos seguidos morreram em "Toolset 'SceneTools'
    not found" e cada um pagou o deslize do cursor para nao criar nada.
    """
    if "FALHOU" not in linha:
        repetida["assinatura"], repetida["vezes"] = "", 0
        return
    assinatura = re.sub(r"^\[\d+\]\s*", "", linha.split("  [log do Unreal")[0])[:120]
    if assinatura == repetida["assinatura"]:
        repetida["vezes"] += 1
    else:
        repetida["assinatura"], repetida["vezes"] = assinatura, 1
    if repetida["vezes"] >= FALHAS_IGUAIS_SEGUIDAS:
        raise RuntimeError(
            f"parei no passo {indice}: {repetida['vezes']} seguidos com o mesmo erro - {assinatura}"
        )


def _executar_script_local(registro, script, fundo=0):
    """Corre o script aqui, com o 'execute_tool' a falar com o MCP a serio.

    O editor resolve o lote inteiro dentro de uma chamada so e as pecas nascem
    todas no mesmo instante: la dentro nao existe pausa nenhuma onde o ponteiro
    possa desenhar. Interpretado aqui, cada execute_tool atravessa a ponte
    sozinha, com o cursor publicado e o deslize esperado antes de cada peca.
    """
    linhas = []
    contagem = [0]
    repetida = {"assinatura": "", "vezes": 0}

    def execute_tool(ferramenta, argumentos=None):
        dados = _argumentos_da_chamada(argumentos)
        if dados is None:
            raise ValueError(f"'argumentos' de {ferramenta} nao e um objeto JSON")
        contagem[0] += 1
        if contagem[0] > PASSOS_MAXIMOS:
            raise RuntimeError(f"script com mais de {PASSOS_MAXIMOS} chamadas")
        caixa = {}
        linha = _passo_pelo_mcp(registro, str(ferramenta), dados, contagem[0], caixa, fundo)
        linhas.append(linha)
        _contar_falha_repetida(linha, repetida, contagem[0])
        if caixa.get("falhou"):
            raise RuntimeError(f"{str(ferramenta).split('.')[-1]} falhou: {linha[:160]}")
        return _valor_devolvido(caixa.get("resposta"))

    try:
        codigo = compile(script, "<execute_tool_script>", "exec")
    except SyntaxError as e:
        return f"o script do lote nao compila ({e}); foi enviado inteiro ao servidor."
    saidas = []
    ambiente = _ambiente_do_script(execute_tool, saidas)
    devolvido = None
    try:
        exec(codigo, ambiente)
    except Exception as e:
        if not linhas:
            return ""
        linhas.append(f"PAROU depois da chamada {contagem[0]}: {e}")
    else:
        arranque = ambiente.get("run")
        if callable(arranque):
            try:
                devolvido = arranque()
            except Exception as e:
                if not linhas:
                    return ""
                linhas.append(f"PAROU depois da chamada {contagem[0]}: {e}")
    if devolvido not in (None, {}):
        try:
            linhas.append("RESULTADO: " + json.dumps(devolvido, ensure_ascii=False)[:RESULTADO_DO_SCRIPT])
        except Exception:
            linhas.append("RESULTADO: " + str(devolvido)[:RESULTADO_DO_SCRIPT])
    if saidas:
        linhas.extend("SAIDA: " + s for s in saidas)
    if not linhas:
        return ""
    falhas = sum(1 for linha in linhas if linha.startswith("[") and "FALHOU" in linha)
    cabeca = f"{contagem[0]} chamada(s), uma a uma, com o cursor a acompanhar."
    if falhas:
        cabeca = f"ATENCAO: {falhas} de {contagem[0]} chamada(s) FALHARAM. " + cabeca
    return "\n".join([cabeca] + linhas)


def _rasto_do_log(espera=False):
    """O que o editor escreveu no log AGORA, colado ao passo que acabou de falhar.

    Sem isto o motivo real so chegava no fim da leva (quando chegava), e o passo
    ficava com uma resposta seca que nao dizia nada.
    """
    try:
        if espera:
            linhas = unreal_log.novos_com_espera(limite=LINHAS_DO_LOG_NO_PASSO)
        else:
            linhas = unreal_log.novos(LINHAS_DO_LOG_NO_PASSO)
    except Exception:
        return ""
    if not linhas:
        return ""
    return f"  [log do Unreal: {unreal_log.resumo(linhas)}]"


def _eh_o_unreal(registro):
    """Reconhece o editor pelo nome, pelo titulo ou pelo que ele corre.

    Este MCP chama-se 'url:127.0.0.1:8000/mcp' e so o TITULO diz 'Unreal Editor':
    olhar apenas o nome deixava TODAS as chamadas ao editor sem o log colado -
    era por isso que os erros apareciam na tela dele e nunca aqui.
    """
    alvo = " ".join(str(registro.get(campo) or "") for campo in ("nome", "titulo", "url", "comando"))
    return "unreal" in alvo.lower()


def _com_o_log(registro, texto):
    if not _eh_o_unreal(registro):
        return texto
    falhou = "FALHOU" in texto or "falhou" in texto
    try:
        bloco = unreal_log.bloco_novo(espera=0.3 if falhou else 0.0)
    except Exception:
        return texto
    return f"{texto}\n\n{bloco}" if bloco else texto


@register(
    "tool_buscar_mcp",
    "Busca MCPs no registry oficial (registry.modelcontextprotocol.io) e devolve nome, descricao, transporte e se e instalavel aqui. Use so quando nao souberes o nome de um MCP; com o nome ou um termo, instale direto com tool_instalar_mcp.",
    {
        "termo": {"tipo": "STRING", "desc": "O que procurar ('unreal', 'blender', 'gmail', 'postgres').", "padrao": ""},
        "limite": {"tipo": "INTEGER", "desc": "Quantos devolver (1-100, padrao 20).", "padrao": 20},
    },
)
def tool_buscar_mcp(termo="", limite=20):
    try:
        resultado = mcp.buscar(termo, limite=int(limite or 20))
    except Exception as e:
        return f"Nao consegui consultar o registry: {e}"
    servidores = resultado.get("servidores") or []
    if not servidores:
        return f"Nenhum MCP encontrado para '{termo}'."
    linhas = [f"{len(servidores)} MCP(s) para '{termo or 'todos'}':"]
    for servidor in servidores:
        linhas.append(f"- {servidor['nome']} | {servidor['titulo']} | {_resumo(servidor)}")
        if servidor.get("descricao"):
            linhas.append(f"    {servidor['descricao'][:180]}")
    return "\n".join(linhas)


@register(
    "tool_instalar_mcp",
    "Instala um MCP no Axio a partir do registry: grava o comando/URL no mcp.json do projeto aberto e testa a ligacao listando as ferramentas dele. Aceita o nome exato do registry ou um termo que o encontre ('blender' acha o MCP do Blender). Ja com o nome ou um termo, use esta direto, sem tool_buscar_mcp antes. Com o cadeado FECHADO recusa. LEIA O MANUAL: tool_manual('tool_instalar_mcp').",
    {
        "nome": {"tipo": "STRING", "desc": "Nome do registry ('com.blenderbridge/blender-bridge') ou termo que o encontre ('blender bridge').", "obrig": True},
        "testar": {"tipo": "BOOLEAN", "desc": "Se True (padrao) arranca o servidor e lista as ferramentas.", "padrao": True},
    },
)
def tool_instalar_mcp(nome, testar=True):
    if _travar_se_fechado():
        return RECUSA_DO_CADEADO
    try:
        servidor = mcp.procurar(nome)
    except Exception as e:
        return f"Nao consegui consultar o registry: {e}"
    if not servidor:
        return f"Nao encontrei '{nome}' no registry. Usa tool_buscar_mcp com outro termo."
    if not servidor.get("instalavel"):
        return f"{servidor['nome']} nao declara comando nem URL - nao da para instalar daqui."
    try:
        guardado = mcp.instalar(servidor)
    except Exception as e:
        return f"Falhou a gravar: {e}"
    linhas = [
        f"Instalado: {guardado['titulo']} [{guardado['nome']}] ({guardado['transporte']}).",
    ]
    if guardado.get("comando"):
        linhas.append("Comando: " + " ".join(guardado["comando"]))
    if guardado.get("url"):
        linhas.append("URL: " + guardado["url"])
    faltam = [v["nome"] for v in guardado.get("ambiente") or [] if v.get("obrigatoria") and not v.get("valor")]
    if faltam:
        linhas.append("Variaveis obrigatorias ainda vazias: " + ", ".join(faltam))
    if testar:
        try:
            prova = mcp_cliente.testar(guardado)
            nomes = [f["nome"] for f in prova.get("ferramentas") or []]
            linhas.append(f"Ligacao testada: {len(nomes)} ferramenta(s) - " + ", ".join(nomes[:15]))
        except Exception as e:
            linhas.append(f"Instalado, mas a ligacao falhou: {e}")
    return "\n".join(linhas)


@register(
    "tool_remover_mcp",
    "Desinstala um MCP do Axio (tira do mcp.json do projeto aberto). Com o cadeado FECHADO recusa.",
    {
        "nome": {"tipo": "STRING", "desc": "Nome ou parte do titulo do MCP instalado.", "obrig": True},
    },
)
def tool_remover_mcp(nome):
    if _travar_se_fechado():
        return RECUSA_DO_CADEADO
    servidor = _achar_instalado(nome)
    if not servidor:
        return f"Nao ha MCP instalado que corresponda a '{nome}'. Usa tool_listar_mcps."
    mcp.remover(servidor["nome"])
    return f"Removido: {servidor.get('titulo') or servidor['nome']} [{servidor['nome']}]."


@register(
    "tool_listar_mcps",
    "Lista os MCPs instalados no Axio (nome, transporte, estado) e diz se o cadeado esta aberto. Use antes de tool_mcp para saber o que existe.",
    {
        "testar": {"tipo": "BOOLEAN", "desc": "Se True arranca cada um e conta as ferramentas (lento).", "padrao": False},
    },
)
def tool_listar_mcps(testar=False):
    instalados = mcp.listar_instalados()
    cadeado = "FECHADO" if mcp.esta_travada() else "ABERTO"
    if not instalados:
        return f"Nenhum MCP instalado. Cadeado {cadeado}. Usa tool_buscar_mcp para encontrar um."
    linhas = [f"{len(instalados)} MCP(s) instalado(s). Cadeado {cadeado}."]
    for servidor in instalados:
        estado = "ligado" if servidor.get("ligado", True) else "desligado"
        linhas.append(f"- {servidor.get('titulo')} [{servidor['nome']}] {estado}, {servidor.get('transporte') or '?'}")
        if testar and servidor.get("ligado", True):
            try:
                ferramentas = mcp_cliente.listar_ferramentas(servidor)
                linhas.append("    " + ", ".join(f.get("name") or "" for f in ferramentas[:20]))
            except Exception as e:
                linhas.append(f"    falhou: {e}")
    return "\n".join(linhas)


@register(
    "tool_mcp",
    "Usa um MCP instalado: sem 'ferramenta' lista o que ele oferece; com 'ferramenta' chama-a e devolve o resultado. Uma ferramenta no prompt em vez de N - e o caminho para Blender, Unreal, Gmail, banco de dados. LEIA O MANUAL: tool_manual('tool_mcp').",
    {
        "servidor": {"tipo": "STRING", "desc": "Nome ou parte do titulo do MCP instalado.", "obrig": True},
        "ferramenta": {"tipo": "STRING", "desc": "Nome exato da ferramenta do MCP. Vazio = lista as ferramentas.", "padrao": ""},
        "argumentos": {"tipo": "STRING", "desc": "JSON com os argumentos da ferramenta.", "padrao": ""},
    },
)
def tool_mcp(servidor, ferramenta="", argumentos=""):
    registro = _achar_instalado(servidor)
    if not registro:
        return f"Nao ha MCP instalado que corresponda a '{servidor}'. Usa tool_listar_mcps."
    if ferramenta:
        try:
            dados = json.loads(argumentos) if argumentos.strip() else {}
        except ValueError as e:
            return f"'argumentos' nao e JSON valido: {e}"
        if not isinstance(dados, dict):
            return "'argumentos' tem de ser um objeto JSON."
        nome_real, args_reais = _envelope(dados)
        try:
            cena.notar_alvo_de_mcp({"tool_name": nome_real or ferramenta, "arguments": args_reais})
        except Exception:
            pass
        script = _script_do_lote(ferramenta, dados)
        if script:
            feito = _executar_script_local(registro, script)
            if feito:
                return _com_o_log(registro, feito)
        try:
            if cena.a_ver():
                cena.publicar()
                time.sleep(TEMPO_DO_DESLIZE * 0.6)
        except Exception:
            pass
        try:
            resposta = _texto_do_resultado(mcp_cliente.chamar(registro, ferramenta, dados))
        except Exception as e:
            return _com_o_log(registro, f"A chamada de '{ferramenta}' em {registro['nome']} falhou: {e}")
        try:
            if not (cena.estado_da_publicacao() or {}).get("visivel"):
                referencia = _ator_criado(resposta)
                if referencia:
                    cena.notar_alvo_de_mcp({"actor": {"refPath": referencia}})
            cena.publicar()
        except Exception:
            pass
        return _com_o_log(registro, resposta)
    try:
        ferramentas = mcp_cliente.listar_ferramentas(registro)
    except Exception as e:
        return f"Nao consegui falar com {registro['nome']}: {e}"
    if not ferramentas:
        return f"{registro['nome']} nao declarou ferramentas."
    linhas = [f"{len(ferramentas)} ferramenta(s) em {registro['nome']}:"]
    for item in ferramentas:
        linhas.append(f"- {item.get('name')}: {(item.get('description') or '').strip()[:160]}")
    return "\n".join(linhas)
