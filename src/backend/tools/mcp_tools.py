import ast
import json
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
PASSOS_MAXIMOS = 60
PAUSA_ENTRE_PASSOS = 0.6
ANTES_DA_CHAMADA = 0.34
DEPOIS_DA_CHAMADA = 0.26


def _nome_da_chamada(no):
    alvo = no.func if isinstance(no, ast.Call) else None
    if isinstance(alvo, ast.Name):
        return alvo.id
    if isinstance(alvo, ast.Attribute):
        return alvo.attr
    return ""


def _chamadas_do_corpo(corpo):
    passos = []
    for no in corpo:
        if isinstance(no, ast.Return):
            continue
        if isinstance(no, ast.Expr) and isinstance(no.value, ast.Constant):
            continue
        if not (isinstance(no, ast.Expr) and isinstance(no.value, ast.Call)):
            return None
        if _nome_da_chamada(no.value) != "execute_tool":
            return None
        if len(no.value.args) < 2:
            return None
        try:
            ferramenta = ast.literal_eval(no.value.args[0])
            argumentos = ast.literal_eval(no.value.args[1])
        except (ValueError, SyntaxError):
            return None
        if not isinstance(ferramenta, str) or not isinstance(argumentos, dict):
            return None
        passos.append((ferramenta, argumentos))
    return passos or None


def _passos_do_script(script):
    """Le um execute_tool_script como uma fila de chamadas, ou None se nao der.

    So desembrulha o que e uma lista simples de execute_tool(...) com nome e JSON
    literais, fora de loops e de variaveis: um script com contas pelo meio corre
    inteiro como foi escrito, porque adivinhar a ordem dele seria inventar.
    """
    try:
        arvore = ast.parse(script)
    except SyntaxError:
        return None
    for no in arvore.body:
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and no.name == "run":
            return _chamadas_do_corpo(no.body)
    return _chamadas_do_corpo(arvore.body)


def _passos_a_mostrar(ferramenta, dados):
    if (ferramenta or "").split(".")[-1] != NOME_DO_LOTE:
        return None
    passos = _passos_do_script(str(dados.get("script") or ""))
    if not passos or len(passos) > PASSOS_MAXIMOS:
        return None
    try:
        if not cena.a_ver():
            return None
    except Exception:
        return None
    return passos


def _executar_em_passos(registro, passos):
    """Corre cada passo e publica o cursor entre eles.

    Um lote corre inteiro dentro do editor em menos de um segundo e as pecas
    teleportam: o ponteiro nao tem caminho para deslizar e so aparece no fim.
    Desembrulhado aqui, cada passo e uma chamada com o desenho pelo meio - e o
    unico jeito de o movimento existir fora do editor.
    """
    total = len(passos)
    linhas = [f"Lote de {total} passo(s), executado um a um com o cursor a acompanhar."]
    for indice, (ferramenta, argumentos) in enumerate(passos, 1):
        curto = str(argumentos.get("tool_name") or ferramenta.split(".")[-1])
        try:
            cena.notar_alvo_de_mcp(argumentos)
        except Exception:
            pass
        try:
            cena.publicar()
        except Exception:
            pass
        time.sleep(ANTES_DA_CHAMADA)
        try:
            resposta = mcp_cliente.chamar(registro, ferramenta, argumentos)
        except Exception as e:
            linhas.append(f"[{indice}/{total}] {curto}: falhou - {e}")
            continue
        texto = _texto_do_resultado(resposta).replace("\n", " ")
        linhas.append(f"[{indice}/{total}] {curto}: {texto[:150]}")
        try:
            cena.publicar()
        except Exception:
            pass
        if indice < total:
            time.sleep(DEPOIS_DA_CHAMADA)
    return "\n".join(linhas)


def _com_o_log(registro, texto):
    if "unreal" not in str(registro.get("nome") or "").lower():
        return texto
    try:
        bloco = unreal_log.bloco_novo()
    except Exception:
        return texto
    return f"{texto}\n\n{bloco}" if bloco else texto


@register(
    "tool_buscar_mcp",
    "Busca MCPs no registry oficial (registry.modelcontextprotocol.io) e devolve nome, descricao, transporte e se e instalavel aqui. Serve para Blender, Unreal, Gmail, banco de dados, Figma e o resto. Use antes de tool_instalar_mcp.",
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
    "Instala um MCP no Axio a partir do registry: grava o comando/URL em data/mcp.json e testa a ligacao listando as ferramentas dele. Aceita o nome exato do registry ou um termo que o encontre. Com o cadeado FECHADO recusa. LEIA O MANUAL: tool_manual('tool_instalar_mcp').",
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
    "Desinstala um MCP do Axio (tira de data/mcp.json). Com o cadeado FECHADO recusa.",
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
        try:
            cena.notar_alvo_de_mcp(dados)
        except Exception:
            pass
        passos = _passos_a_mostrar(ferramenta, dados)
        if passos:
            return _com_o_log(registro, _executar_em_passos(registro, passos))
        try:
            return _com_o_log(registro, _texto_do_resultado(mcp_cliente.chamar(registro, ferramenta, dados)))
        except Exception as e:
            return _com_o_log(registro, f"A chamada de '{ferramenta}' em {registro['nome']} falhou: {e}")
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
