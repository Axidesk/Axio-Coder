"""Subagentes: varios raciocinios em paralelo, cada um com o seu contexto.

O que vem dos grandes (Claude Code, Codex, CrewAI): um subagente tem janela de
contexto propria, ferramentas restritas ao papel dele e devolve ao pai SO o
resumo - nunca a conversa inteira. O que entupiria a conversa principal (varrer
dezenas de arquivos, ler logs enormes) fica do lado de la.

O que acrescentamos: a divisa de escrita e imposta pelo codigo (territorio.py),
nao pedida ao modelo; e os recursos unicos do programa (terminal, preview,
janelas, git, MCP) nunca entram no conjunto de um subagente.
"""

import re
import time
from concurrent.futures import ThreadPoolExecutor

from google.genai import types

from src.backend.ai import modelos, territorio
from src.backend.memory import skills
from src.backend.ai.base import chamar_api_com_retry
from src.backend.ai.paralelo import disponivel_para_subagente
from src.backend.ai.turno import (config_do_turno, extrair_pensamentos_e_textos,
                                  partes_das_imagens, separar_imagem_do_resultado)
from src.backend.services import cena
from src.backend.state import (desligar_workspace, emit_event, ligar_workspace,
                               chave_do_workspace, set_turn_id, turn_id_atual)
from src.backend.tools.registry import dispatch, tool_names

TETO_DE_AGENTES = 4
LIMITE_DE_PASSOS = 12
TETO_DO_RESUMO = 3500
TETO_DA_RECEITA = 1400

_NUCLEO = (
    "tool_ler_arquivo", "tool_ler_trecho_arquivo", "tool_pesquisar_no_projeto",
    "tool_listar_pasta", "tool_localizar_arquivos", "tool_listar_arvore",
    "tool_mapear_codigo", "tool_executar_python", "tool_executar_js", "tool_manual",
)

_AMBITOS = (
    ("programa", ("unreal", "blender", "godot", "unity", "maya", "photoshop", "figma",
                  "archicad", "revit", "excel", "gmail", "mcp", "viewport", "atores"),
     ("tool_mcp", "tool_listar_mcps", "tool_buscar_mcp", "tool_cena_do_unreal")),
    ("codigo", ("codigo", "arquivo", "ficheiro", "funcao", "classe", "modulo", "refator",
                "import", "sintaxe", "bug", "python", "javascript", "typescript", "pasta"),
     ("tool_ler_assinaturas", "tool_analisar_simbolo", "tool_validar_sintaxe",
      "tool_auditar_comentarios", "tool_auditar_cpp", "tool_auditar_ligacoes",
      "tool_auditar_imports_js", "tool_auditar_imports_py", "tool_auditar_codigo",
      "tool_auditar_estrutura", "tool_auditar_rotas", "tool_analisar_similaridade",
      "tool_analisar_dependencias_globais_js", "tool_corrigir_imports_js",
      "tool_migrar_para_esm", "tool_verificar_integridade_refatoracao",
      "tool_mapa_dependencias", "tool_buscar_codigo", "tool_indexar_codigo",
      "tool_status_desfazer", "tool_listar_lixeira", "tool_ler_lixeira",
      "tool_consultar_api_dependencia", "tool_verificar_dependencias")),
    ("execucao", ("comando", "compilar", "build", "processo", "porta", "dependencia",
                  "ambiente", "maquina", "fps", "vram", "gpu", "instalar", "servidor"),
     ("tool_executar_comando", "tool_dependencias_do_programa", "tool_diagnosticar_execucao",
      "tool_info_ambiente", "tool_arquivos_recentes", "tool_verificar_porta_externa",
      "tool_verificar_ferramentas", "tool_computador")),
    ("git", ("git", "commit", "repositorio", "push", "branch", "publicar"),
     ("tool_estado_git", "tool_conferir_publicacao")),
    ("imagem", ("imagem", "print", "foto", "ocr", "captura", "referencia", "video"),
     ("tool_ver_imagem", "tool_ler_texto_imagem", "tool_medir_referencia",
      "tool_comparar_com_referencia", "tool_info_video")),
    ("modelo", ("malha", "modelo", "ifc", "stl", "obj", "glb", "3d", "dxf"),
     ("tool_medir_malha", "tool_gerar_modelo", "tool_equirectangular_para_faces")),
    ("tibia", ("tibia", "otbm", "otb", "monstro", "loot", "npc", "combate", "tibiacam"),
     ("tool_medir_mapa_otbm", "tool_ler_items_otb", "tool_comparar_items_xml",
      "tool_validar_monstro", "tool_mapear_loot_mon", "tool_analisar_combate", "tool_ler_rec")),
    ("plano", ("plano", "etapas", "arquitetura"),
     ("tool_planejar_arquitetura", "tool_iniciar_plano", "tool_atualizar_plano",
      "tool_adicionar_etapa_plano", "tool_aprovar_plano")),
)

_PALAVRAS_VAZIAS = frozenset((
    "the", "and", "para", "com", "que", "dos", "das", "uma", "por", "nos", "nas",
    "aos", "seu", "sua", "este", "esta", "como", "mais", "pelo", "pela", "ser",
))

_RECEITAS = {"quando": 0.0, "lista": []}


def executar(tarefas, modo="auto", use_deepseek=False, ai_model="gemini"):
    """Corre as tarefas em paralelo e devolve o resumo de cada uma, na ordem pedida."""
    validas = [t for t in (tarefas or []) if isinstance(t, dict) and str(t.get("instrucao") or "").strip()]
    if not validas:
        return {"ok": False, "erro": "Nenhuma tarefa valida: cada item precisa de 'instrucao'.", "resultados": []}

    cortadas = max(0, len(validas) - TETO_DE_AGENTES)
    validas = validas[:TETO_DE_AGENTES]

    chave = chave_do_workspace()
    turno = turn_id_atual()
    leva = f"{time.time():.0f}"

    with ThreadPoolExecutor(max_workers=len(validas)) as pool:
        futuros = [pool.submit(_correr_um, t, modo, use_deepseek, ai_model, chave, turno, leva) for t in validas]
        resultados = []
        for tarefa, futuro in zip(validas, futuros):
            try:
                resultados.append(futuro.result())
            except Exception as erro:
                resultados.append({
                    "nome": _nome(tarefa),
                    "ok": False,
                    "resumo": f"falhou: {type(erro).__name__}: {erro}",
                })
    return {"ok": True, "resultados": resultados, "cortadas": cortadas}


def descrever(resultado):
    """Texto que o agente principal recebe de volta: um bloco por subagente."""
    if not resultado.get("ok"):
        return resultado.get("erro", "Falha ao executar os subagentes.")

    linhas = []
    for item in resultado.get("resultados", []):
        estado_txt = "concluiu" if item.get("ok") else "falhou"
        modelo_txt = f" ({item['modelo']})" if item.get("modelo") else ""
        linhas.append(f"### {item.get('nome', 'agente')} - {estado_txt}{modelo_txt}")
        linhas.append(item.get("resumo") or "(sem resumo)")
        marcas = []
        if item.get("passos"):
            marcas.append(f"{item['passos']} passo(s)")
        if item.get("arranque") is not None:
            marcas.append(f"arrancou em {item['arranque']}s")
        if item.get("leva") is not None:
            marcas.append(f"{item['leva']}s no total")
        if marcas:
            linhas.append("_(" + ", ".join(marcas) + ")_")
        linhas.append("")
    if resultado.get("cortadas"):
        linhas.append(
            f"({resultado['cortadas']} tarefa(s) ficaram de fora: o teto e {TETO_DE_AGENTES} agentes por chamada.)"
        )
    return "\n".join(linhas).strip()


def _nome(tarefa):
    return str(tarefa.get("nome") or "agente").strip()[:40] or "agente"


def _avisar(nome, estado, acao, etiqueta, leva=None):
    """Publica o estado no chat e no marcador do agente na cena, quando existe."""
    emit_event("agente", nome=nome, estado=estado, acao=acao, modelo=etiqueta, leva=leva)
    try:
        cena.espelhar(nome, estado, acao)
    except Exception:
        return


def _instrucao_do_agente(tarefa, permitidas):
    papel = str(tarefa.get("papel") or "engenheiro de software senior").strip()
    divisa = ", ".join(tarefa.get("territorio") or []) or "(nenhum arquivo)"
    return (
        f"Voce e o subagente '{_nome(tarefa)}' do Axio, no papel de {papel}.\n"
        "Trabalha sozinho: nao fala com o usuario, nao pede aprovacao e nao espera resposta.\n"
        f"Os arquivos em que podes escrever sao apenas: {divisa}. "
        "Qualquer escrita fora disso e bloqueada pelo programa - se precisares de mexer "
        "fora, descreve no resumo o que era preciso e deixa para quem e dono.\n"
        f"Ferramentas disponiveis: {', '.join(permitidas) or '(nenhuma)'}.\n"
        "Nao explores antes de agir: a tua PRIMEIRA chamada de ferramenta deve ser a acao pedida, "
        "e nao uma leitura para confirmar o que ja sabes.\n"
        "Num programa de fora cada chamada bloqueia a janela dele enquanto corre. Manda um passo "
        "por chamada: um script que encadeia N escritas corre dentro do programa e prende a "
        "janela durante o lote inteiro, e a mais pequena alteracao trava tudo.\n"
        "O teu resultado e um RESUMO curto e factual para o agente principal: o que fizeste, "
        "o que encontraste (com caminho e linha quando for codigo) e o que ficou pendente. "
        "Sem narrar o processo, sem repetir a instrucao, sem pedir desculpa."
    ) + _bloco_da_receita(tarefa.get("instrucao"))


def _bloco_da_receita(texto):
    """A skill que ensina a API do programa citado, para o agente nao a descobrir a chamada.

    Descoberta de API custa passos do teto de 12 - foi assim que um dos quatro agentes
    ficou a meio da tarefa enquanto os outros acabavam. A receita entra no prompt dele.
    """
    alvo = str(texto or "").lower()
    if not alvo:
        return ""
    for skill in _skills_vivas():
        pistas = [p for p in re.split(r"[^a-z0-9]+", str(skill.get("nome") or "").lower())
                  if len(p) >= 3 and p not in _PALAVRAS_VAZIAS]
        if not pistas or not any(p in alvo for p in pistas):
            continue
        corpo = str(skill.get("corpo") or "").strip()
        if not corpo:
            continue
        if len(corpo) > TETO_DA_RECEITA:
            corte = corpo.rfind("\n\n", 0, TETO_DA_RECEITA)
            corpo = corpo[:corte if corte > 400 else TETO_DA_RECEITA]
        return f"\nReceita medida para esta ferramenta ({skill.get('titulo') or skill.get('nome')}):\n{corpo}\n"
    return ""


def _skills_vivas():
    """As skills ligadas, lidas uma vez por leva em vez de uma vez por agente."""
    agora = time.monotonic()
    if _RECEITAS["lista"] and agora - _RECEITAS["quando"] < 10.0:
        return _RECEITAS["lista"]
    lista = [s for s in skills.listar_skills() if s.get("ligada")]
    _RECEITAS["quando"] = agora
    _RECEITAS["lista"] = lista
    return lista


def _ambito_da_tarefa(texto):
    """Familias de ferramentas que o texto pede; vazio quando nao se reconhece nada.

    Vazio devolve o conjunto INTEIRO: cortar ferramentas a uma tarefa que nao se
    entendeu custa mais (o agente falha) do que o peso de as declarar.
    """
    alvo = str(texto or "").lower()
    achados = []
    for chave, palavras, _ferramentas in _AMBITOS:
        if any(palavra in alvo for palavra in palavras):
            achados.append(chave)
    return achados


def _ferramentas_do_agente(tarefa):
    """As ferramentas de um subagente, cortadas ao que a tarefa dele precisa.

    As 71 declaracoes de todas as ferramentas custam ~12 mil tokens EM CADA chamada
    de cada agente: medido, uma chamada com elas levava 2,2s contra 1,0s com o
    conjunto cortado. Com 7 passos por agente, e metade do tempo da leva.
    """
    disponiveis = [n for n in tool_names() if disponivel_para_subagente(n)]
    pedidas = [str(p).strip() for p in (tarefa.get("ferramentas") or []) if str(p).strip()]
    if pedidas:
        return [n for n in disponiveis if n in set(pedidas)]
    ambitos = _ambito_da_tarefa(tarefa.get("instrucao"))
    if not ambitos:
        return disponiveis
    escolhidas = set(_NUCLEO)
    for chave, _palavras, ferramentas in _AMBITOS:
        if chave in ambitos:
            escolhidas.update(ferramentas)
    return [n for n in disponiveis if n in escolhidas]


def _correr_um(tarefa, modo, use_deepseek, ai_model, chave, turno, leva=None):
    nome = _nome(tarefa)
    permitidas = _ferramentas_do_agente(tarefa)
    proprio_ds, proprio_modelo, pensar = modelos.escolher(tarefa, use_deepseek, ai_model, permitidas)
    etiqueta = modelos.rotulo(proprio_ds, proprio_modelo)
    ligar_workspace(chave)
    set_turn_id(turno)
    territorio.definir(tarefa.get("territorio") or [])
    cena.definir_agente(nome)
    try:
        _avisar(nome, "a comecar", "", etiqueta, leva)
        return _raciocinar(tarefa, modo, proprio_ds, proprio_modelo, pensar, etiqueta, leva, permitidas)
    except Exception as erro:
        _avisar(nome, "falhou", str(erro)[:160], etiqueta, leva)
        return {"nome": nome, "ok": False, "resumo": f"falhou: {type(erro).__name__}: {erro}", "modelo": etiqueta}
    finally:
        cena.definir_agente(None)
        territorio.limpar()
        desligar_workspace()


def _raciocinar(tarefa, modo, use_deepseek, ai_model, pensar, etiqueta, leva=None, permitidas=None):
    nome = _nome(tarefa)
    if permitidas is None:
        permitidas = _ferramentas_do_agente(tarefa)
    instrucao = _instrucao_do_agente(tarefa, permitidas)
    _declaracoes, config = config_do_turno(instrucao, modo, use_deepseek, ai_model, apenas=permitidas)

    historico = [types.Content(role="user", parts=[types.Part.from_text(text=str(tarefa["instrucao"]))])]
    resumo = ""
    passos = 0
    inicio = time.perf_counter()
    arranque = None

    for _passo in range(LIMITE_DE_PASSOS):
        resposta = chamar_api_com_retry(historico, config, use_deepseek=use_deepseek, ai_model=ai_model, pensar=pensar)
        if resposta is None:
            resumo = "A API nao devolveu resposta."
            break

        chamadas = list(getattr(resposta, "function_calls", None) or [])
        conteudo = resposta.candidates[0].content if resposta.candidates else None

        if chamadas and conteudo is not None:
            historico.append(conteudo)
            partes_resposta = []
            imagens = []
            for chamada in chamadas:
                passos += 1
                nome_func = chamada.name
                args = chamada.args if chamada.args else {}
                args_dict = {k: v for k, v in args.items()} if hasattr(args, "items") else args
                if arranque is None:
                    arranque = time.perf_counter() - inicio
                _avisar(nome, "a trabalhar", nome_func, etiqueta, leva)
                resultado, conhecida = dispatch(nome_func, args_dict)
                if not conhecida:
                    resultado = "Ferramenta indisponivel para este subagente."
                texto_resultado, imagens_resultado = separar_imagem_do_resultado(resultado)
                imagens.extend(imagens_resultado)
                partes_resposta.append(types.Part(
                    function_response=types.FunctionResponse(
                        name=nome_func,
                        response={"result": texto_resultado},
                        id=getattr(chamada, "id", None),
                    )
                ))
            historico.append(types.Content(role="user", parts=partes_resposta))
            if imagens:
                partes_visao = partes_das_imagens(imagens)
                if partes_visao:
                    historico.append(types.Content(role="user", parts=partes_visao))
            continue

        _pensamentos, textos = extrair_pensamentos_e_textos(conteudo.parts if conteudo else [], False)
        resumo = "\n".join(textos).strip()
        break
    else:
        resumo = f"Parou no limite de {LIMITE_DE_PASSOS} passos sem fechar a tarefa."

    if not resumo:
        resumo = "Terminou sem escrever resumo."

    _avisar(nome, "concluiu", "", etiqueta, leva)
    return {"nome": nome, "ok": True, "resumo": resumo[:TETO_DO_RESUMO], "passos": passos,
            "modelo": etiqueta, "arranque": round(arranque, 1) if arranque is not None else None,
            "leva": round(time.perf_counter() - inicio, 1)}
