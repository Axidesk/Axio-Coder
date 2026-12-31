import os
import time
import threading
import re
import base64
import hashlib
import logging

logging.getLogger("google.genai").setLevel(logging.ERROR)

from src.backend.state import (estado, emit_event, set_turn_id, turn_id_atual, caminho_estado_projeto,
                               consumir_pedido_de_reinicio, chave_do_workspace, ha_pedido_de_reinicio,
                               reinicio_pendente_para_fechar_rodada, trabalho_que_impede_reinicio)
from src.backend.services.historico_chat import guardar_da_area as guardar_conversa_da_area
from src.backend.tools.registry import register
from src.backend.memory.vector import wing_da_pasta, espelhar_notas_existentes, minerar_em_segundo_plano
from src.backend.services.session import (carregar_checkpoint, emitir_diffs_dos_scripts,
                                          formatar_checkpoint, salvar_checkpoint,
                                          registar_rodada_de_fundo)
from src.backend.ai.context import ErroContextoExcedido, eh_erro_transitorio, compactar_historico, contar_tokens, texto_de_ferramentas, medir_contexto, historico_para_o_modelo, truncar_mensagem_historico, poupar_budget_gemini, tokens_historico, registrar_consumo
from src.backend.ai.coleta import coletar_contexto
from src.backend.ai.atrito import (
    registrar_uso_ferramenta,
    fechar_rodada,
    aviso_de_pendentes_no_texto,
    iniciar_rodada_viva,
    registar_pensamentos,
)
from src.backend.ai import paralelo, subagentes
from src.backend.ai.base import ErroCancelado, chamar_api_com_retry, mensagem_amigavel_de_erro
from src.backend.ai.turno import (config_do_turno, extrair_pensamentos_e_textos,
                                  partes_das_imagens, separar_imagem_do_resultado)
from src.backend.services.imagem import partes_da_imagem
from src.backend.ai.instructions import build_system_instructions
from src.backend.services import persistente as servico_persistente
from src.backend.tools.bootstrap import tool_gerenciar_bootstrap
from src.backend.tools.web import busca_configurada
from src.backend.tools.code_index import disparar_indexacao_background
from src.backend.tools import (
    agentes,
    binarios,
    browse,
    builds,
    cofre,
    combate,
    comments,
    computador,
    correio,
    cpp,
    cpp_auditoria,
    depurador_auditoria,
    despertador,
    edit,
    environment,
    esferico,
    espera,
    execucao,
    fluidez,
    git,
    graph,
    gravacoes,
    harness,
    html_ligacoes,
    imagens,
    iqbroker,
    janelas,
    js_auditoria,
    js_esm,
    js_imports,
    lint,
    malha,
    manual,
    mcp_tools,
    memory_tools,
    midia,
    modelagem,
    modelos3d,
    modo_persistente,
    ocr,
    orcamento,
    otbm,
    paint,
    pedidos,
    plan,
    preferencias,
    preview,
    process,
    projeto,
    publicacao,
    publicador,
    py_imports,
    read,
    recentes,
    rede,
    refactor,
    referencia,
    rotas,
    selfcheck,
    similarity,
    video,
    video_visao,
    structure,
    syntax,
    syntax_estrutural,
    telemetria_unreal,
    transfer,
    trash,
    undo,
    unreal_cena,
    unreal_editor,
    vision,
    visao_modelo,
)
from src.backend.tools import bootstrap, code_index, pacotes, web
from src.backend.tools.registry import build_function_declarations, dispatch, register

from google.genai import types

_LIMITE_DO_RESUMO = 4000

@register(
    "tool_aprovar_plano",
    "Destrava as ferramentas de edição no modo semi-automático. Chame apenas quando perceber que o usuário aprovou/confirmou o plano (qualquer forma de 'sim', 'pode', 'aplica', etc.).",
    disponivel="semi",
)
def tool_aprovar_plano():
    """Destrava a edição no modo semi-automático após a IA perceber a aprovação do usuário."""
    emit_event("executing", function="Aprovação registrada: liberando edição")
    estado["bloquear_edicao"] = False
    return "APROVAÇÃO REGISTRADA: você está autorizado a editar os arquivos agora. Execute exatamente o plano aprovado."

def _formatar_edicoes_recentes():
    """Formata e limpa a lista de edições recentes (arquivo + linha) para injeção."""
    edicoes = estado.get("edicoes_rodada", [])
    if not edicoes:
        return ""
    linhas = []
    for e in edicoes:
        arquivo = e.get("arquivo", "")
        linha = e.get("linha")
        linhas.append(f"{arquivo}" + (f":{linha}" if linha else ""))
    estado["edicoes_rodada"] = []
    return "\n".join(linhas)

def _formatar_plano_pendente():
    plano = estado.get("plano_atual")
    if not plano:
        return ""
    linhas = []
    ha_pendente = False
    for etapa in plano:
        tarefas = etapa.get("tarefas", [])
        concluidas = set(etapa.get("tarefas_concluidas", []))
        pendentes = [t for t in tarefas if t not in concluidas]
        if pendentes:
            ha_pendente = True
        status = "pendente" if pendentes else "CONCLUIDA"
        linhas.append(f"Etapa '{etapa.get('id')}' - {etapa.get('titulo', '')} [{status}]")
        for t in tarefas:
            marcador = "[x]" if t in concluidas else "[ ]"
            linhas.append(f"  {marcador} {t}")
    if not ha_pendente:
        return ""
    return (
        "=== PLANO DE EXECUCAO EM ANDAMENTO (NAO PULE NENHUMA TAREFA) ===\n"
        + "\n".join(linhas)
        + "\n\nComplete TODAS as tarefas listadas, na ordem, e chame 'tool_atualizar_plano' IMEDIATAMENTE "
        "apos concluir CADA tarefa individual (com etapa_concluida=false nas intermediarias e true somente na ultima). "
        "NAO avance para a proxima etapa sem concluir todas as tarefas da etapa atual. "
        "NAO de a resposta final enquanto houver tarefa [ ] pendente. "
        "Se o pedido atual do usuario nao tiver relacao com este plano, ignore-o e atenda o pedido atual.\n"
    )

_DIAS_DA_SEMANA = (
    "segunda-feira", "terca-feira", "quarta-feira", "quinta-feira",
    "sexta-feira", "sabado", "domingo",
)

def _relogio_do_prompt():
    agora = time.localtime()
    return "%s %s (%s)" % (
        time.strftime("%Y-%m-%d", agora),
        time.strftime("%H:%M:%S", agora),
        _DIAS_DA_SEMANA[agora.tm_wday],
    )

def _drenar_instrucoes_ao_vivo():
    """Tira da fila o que o utilizador escreveu enquanto a rodada corria.

    Devolve (texto_a_injetar, imagens). O texto vazio com imagens nao e fila
    vazia: quem cola um print sem escrever nada tambem quer ser lido. E o canal
    de correcao a meio do trabalho: o agente le entre duas chamadas ao modelo,
    na mesma rodada, sem esperar a resposta acabar.
    """
    fila = estado.get("instrucoes_ao_vivo") or []
    if not fila:
        return "", []
    textos = []
    dos_agentes = []
    imagens = []
    lidas = []
    for item in list(fila):
        if isinstance(item, dict):
            texto = item.get("texto") or ""
            if item.get("origem") == "agentes":
                if texto.strip():
                    dos_agentes.append(texto.strip())
                continue
            if item.get("id"):
                lidas.append(str(item["id"]))
            for img in (item.get("imagens") or []):
                if isinstance(img, dict) and img.get("base64"):
                    imagens.append(img)
        else:
            texto = str(item)
        texto = (texto or "").strip()
        if texto:
            textos.append(texto)
    estado["instrucoes_ao_vivo"] = []
    if not textos and not imagens and not dos_agentes:
        return "", []
    if textos or imagens:
        emit_event("instrucao_lida", textos=textos, ids=lidas, imagens=len(imagens))
    partes = []
    if dos_agentes:
        partes.append(
            "[RESULTADO DOS SUBAGENTES] A leva que lancaste em segundo plano terminou. "
            "Isto NAO e uma instrucao do utilizador: e o relatorio deles.\n"
            + "\n\n".join(dos_agentes)
        )
    if textos:
        bloco = (
            "[INSTRUCAO AO VIVO DO UTILIZADOR] Ele escreveu isto no campo do chat ENQUANTO voce "
            "trabalhava e pediu que fosse lido e obedecido de imediato:\n"
            + "\n".join(f"- {t}" for t in textos)
        )
        if imagens:
            bloco += (f"\nEle anexou tambem {len(imagens)} imagem(ns) nesta instrucao: sao as partes "
                      "seguintes desta mensagem - OLHE para elas antes de continuar.")
        vivas = subagentes.levas_vivas()
        if vivas:
            bloco += (f"\nHa {vivas} leva(s) de subagentes a trabalhar com o pedido ANTERIOR. Esta "
                      "instrucao e do utilizador e manda mais do que eles: se a contradiz, NAO "
                      "reconvoques os agentes com o pedido antigo - diz ao utilizador o que fica "
                      "sem efeito e segue o pedido novo tu mesmo.")
        partes.append(bloco)
    elif imagens:
        partes.append(
            "[IMAGEM AO VIVO DO UTILIZADOR] Ele anexou a imagem abaixo no campo do chat ENQUANTO voce "
            "trabalhava e nao escreveu texto: olhe para ela e tire dai a correcao que ele esta a pedir."
        )
    if textos or imagens:
        partes.append(
            "Ajuste o rumo AGORA, na mesma rodada, e siga trabalhando: nao pare para perguntar "
            "nem recomece a rodada do zero."
        )
    elif dos_agentes:
        partes.append(
            "Confere o que eles entregaram contra o disco (um resumo sem prova e palpite) e aplica "
            "o que faltar. Depois retoma o trabalho onde estavas."
        )
    return "\n\n".join(partes), imagens

def _podar_instrucoes_vencidas():
    """Mantem a fila para a rodada seguinte, sem herdar recados de horas atras.

    Uma instrucao escrita fora de turno espera aqui em vez de ser recusada: o
    utilizador escreveu quando a rodada ja tinha acabado (o reinicio da janela
    deixa o front a achar que ainda corre) e perder o texto dele e pior do que
    entrega-lo no arranque seguinte. Passados 30 minutos ja nao e correcao a
    meio do trabalho, e lixo.
    """
    fila = estado.get("instrucoes_ao_vivo")
    if not isinstance(fila, list):
        estado["instrucoes_ao_vivo"] = []
        return
    agora = time.time()
    estado["instrucoes_ao_vivo"] = [
        item for item in fila
        if isinstance(item, dict) and (agora - float(item.get("ts") or agora)) < 1800
    ]


def _linha_do_aviso(a):
    titulo = a.get("titulo") or "(sem titulo)"
    hwnd = a.get("hwnd")
    processo = a.get("processo") or ""
    if a.get("dialogo"):
        partes = [f'- [DIALOGO A ESPERA DE RESPOSTA] hwnd={hwnd} "{titulo}"']
        if processo:
            partes.append(f"({processo})")
        if a.get("texto"):
            partes.append(f'- diz: "{a["texto"]}"')
        if a.get("botoes"):
            partes.append("- botoes: " + ", ".join(f"'{str(b).replace('&', '')}'" for b in a["botoes"]))
        if a.get("ainda_aberta"):
            partes.append("(continua aberta desde o aviso anterior)")
        partes.append(
            f"RESPONDA: tool_operar_janela(acao='clicar', janela='{hwnd}', alvo='<nome do botao,"
            f" ou o #id entre parenteses>') - se disser que o nome casa com 2 elementos, use"
            f" acao='mapa' janela='{hwnd}' e o n:<indice>; uma caixa destas BLOQUEIA o programa"
            " que esta por baixo - nao a deixe aberta."
        )
        return " ".join(partes)
    extra = []
    if processo:
        extra.append(processo)
    if hwnd:
        extra.append(f"hwnd={hwnd}")
    if a.get("hora"):
        extra.append(f"as {a['hora']}")
    sufixo = f" ({', '.join(extra)})" if extra else ""
    return f'- "{titulo}"{sufixo}'


def _drenar_avisos_de_janela():
    """Janelas que apareceram sozinhas na maquina enquanto eu trabalhava.

    Um crash, um dialogo de erro ou um "Deseja salvar?" nascem por cima do trabalho
    e podem parar o programa que estou a conduzir: este bloco poe o aviso dentro do
    prompt, ao lado das instrucoes ao vivo, para ser tratado na mesma rodada. Uma
    caixa de dialogo continua a ser lembrada enquanto estiver aberta.
    """
    fila = estado.get("avisos_de_janela") or []
    if isinstance(fila, list) and fila:
        estado["avisos_de_janela"] = []
    else:
        fila = []
    linhas = [_linha_do_aviso(a) for a in fila if isinstance(a, dict)]

    try:
        from src.backend.services import vigia_janelas
        abertos = vigia_janelas.dialogos_abertos()
    except Exception:
        abertos = {}
    avisados = estado.get("dialogos_avisados")
    if not isinstance(avisados, dict):
        avisados = {}
    novos = set()
    for a in fila:
        if isinstance(a, dict) and a.get("dialogo") and a.get("chave") is not None:
            chave = a["chave"]
            avisados[chave] = True
            novos.add(chave)
    for chave in list(avisados):
        if chave not in abertos:
            avisados.pop(chave, None)
    estado["dialogos_avisados"] = avisados
    for chave, info in abertos.items():
        if chave in avisados and chave not in novos:
            linhas.append(_linha_do_aviso(dict(info, dialogo=True, ainda_aberta=True)))
    if not linhas:
        return ""
    return ("[JANELAS NOVAS NA MAQUINA DO UTILIZADOR] Apareceram enquanto voce trabalhava - olhe "
            "para elas antes de continuar:\n" + "\n".join(linhas)
            + "\nSe for aviso de crash ou erro, trate-o (leia, feche, corrija a causa) antes de seguir.")


def _rotulo_do_mcp(args):
    """'mcp: <servidor>' - QUAL servidor foi acionado.

    tool_mcp e UMA ferramenta para todos os MCPs (o servidor viaja no argumento), entao
    o status util nao e 'mcp', e o nome do servidor: Blender, Unreal, Gmail.
    """
    servidor = str(args.get("servidor") or "").strip()
    return f"mcp: {servidor}" if servidor else "mcp"


def _rotulo_da_skill(args):
    """'skill: <nome>' quando a chamada cai dentro de data/skills/<nome>/, senao ''.

    Uma skill nao se regista como ferramenta: acionar uma e abrir a receita dela
    (SKILL.md) ou um script ao lado, e o caminho e o unico sinal que a chamada traz.
    """
    alvo = str(args.get("caminho_relativo") or "").replace("\\", "/")
    partes = [p for p in alvo.split("/") if p not in ("", ".")]
    for indice, parte in enumerate(partes[:-1]):
        if parte.lower() == "skills":
            return f"skill: {partes[indice + 1]}"
    return ""


def _mensagem_do_acionamento(nome_func, args):
    """Frase do status da ferramenta generica: MCP, skill ou o nome da propria tool.

    A raiz do projeto NAO se anuncia: 'em "raiz do projeto"' entrava em toda a chamada
    que nao mexe em ficheiro nenhum e nao dizia nada a quem le a barra.
    """
    if nome_func == "tool_mcp":
        return f"Axio acionou {_rotulo_do_mcp(args)}..."
    rotulo = _rotulo_da_skill(args)
    if rotulo:
        return f"Axio acionou {rotulo}..."
    nome_limpo = nome_func.replace("tool_", "")
    alvo = str(args.get("caminho_relativo") or "").strip()
    if not alvo or alvo in (".", "./", "raiz do projeto"):
        return f"Axio acionou {nome_limpo}..."
    return f"Axio acionou {nome_limpo} em '{alvo}'..."


def _emitir_status_da_ferramenta(nome_func, args):
    """Emite no status o que a ferramenta despachada esta a fazer."""
    if nome_func == "tool_executar_comando":
        emit_event("status", message=" ")
    elif nome_func == "tool_executar_processo":
        emit_event("status", message=f"Executando processo: {args.get('comando', '')[:80]}")
    elif nome_func == "tool_buscar_web":
        url_esp = args.get("url_especifica", "") or ""
        query = args.get("query", "") or ""
        if url_esp:
            emit_event("status", message=f"Navegando: {url_esp}")
        elif query:
            emit_event("status", message=f"Navegando: pesquisando '{query[:60]}'...")
        else:
            emit_event("status", message="Navegando: ...")
    elif nome_func in ("tool_ler_trecho_arquivo", "tool_ler_arquivo") and args.get("caminho_relativo", "") in ("busca.txt", ".axio/busca.txt", "debug_tavily.txt"):
        alvo = args.get("caminho_relativo", "")
        emit_event("status", message=f"Extraindo informação: {alvo}")
    elif nome_func == "tool_info_ambiente":
        emit_event("status", message="Coletando informações do ambiente...")
    elif nome_func == "tool_capturar_print":
        emit_event("status", message="Capturando o ecrã...")
    elif nome_func == "tool_ver_imagem":
        emit_event("status", message=f"Abrindo a imagem: {args.get('caminho_relativo', '')}")
    elif nome_func == "tool_gerenciar_bootstrap":
        emit_event("status", message=f"Gerenciando estado de bootstrap ({args.get('acao', 'ler')})...")
    elif nome_func in ("tool_desfazer", "tool_refazer"):
        emit_event("status", message=f"{'Desfazendo' if nome_func == 'tool_desfazer' else 'Refazendo'}: {args.get('caminho_relativo', '')}")
    elif nome_func == "tool_status_desfazer":
        emit_event("status", message="Consultando histórico de desfazer/refazer...")
    elif nome_func in ("tool_planejar_arquitetura", "tool_iniciar_plano", "tool_atualizar_plano", "tool_adicionar_etapa_plano"):
        emit_event("status", message="Organizando plano de execução...")
    elif nome_func == "tool_observar_preview":
        emit_event("status", message=f"Olhando para o preview ({args.get('acao', 'estado')})...")
    elif nome_func == "tool_operar_preview":
        emit_event("status", message=f"Agindo no preview ({args.get('acao', '')})...")
    elif nome_func == "tool_computador":
        emit_event("status", message="Uso do computador: controlando o navegador...")
    else:
        emit_event("status", message=_mensagem_do_acionamento(nome_func, args))

def _registar_resumo_da_ferramenta(nome_func, args_dict, ferramentas_usadas_rodada):
    """Acrescenta ao resumo da rodada a ferramenta usada (e o trecho, se houver)."""
    resumo_acao = f"Usou {nome_func}"
    if "caminho_relativo" in args_dict:
        resumo_acao += f" em {args_dict['caminho_relativo']}"
    if "texto_novo" in args_dict:
        texto_novo = args_dict['texto_novo']
        if len(texto_novo) > 200:
            texto_novo = texto_novo[:200] + " [...]"
        resumo_acao += f". Trecho: '{texto_novo}'"
    ferramentas_usadas_rodada.append(resumo_acao)

def _extrair_citacoes_grounding(response, textos_finais):
    """Citacoes inline (trecho -> URL) devolvidas pelo grounding do Gemini.

    O grounding marca trechos do texto bruto com start/end_index. Alinhamos os
    offsets com o texto final (que passa por strip) para marcar os trechos na
    resposta exibida.
    """
    if not (response.candidates and response.candidates[0].content.parts):
        return []
    metadata = getattr(response.candidates[0], 'grounding_metadata', None)
    if not metadata:
        return []
    supports = getattr(metadata, 'grounding_supports', None) or []
    chunks = getattr(metadata, 'grounding_chunks', None) or []
    if not supports:
        return []
    bruto = "\n".join(textos_finais)
    desvio = len(bruto) - len(bruto.lstrip())
    citacoes = []
    for sup in supports:
        segmento = getattr(sup, 'segment', None)
        if not segmento:
            continue
        inicio = getattr(segmento, 'start_index', None)
        fim = getattr(segmento, 'end_index', None)
        if inicio is None or fim is None or fim <= inicio:
            continue
        url = titulo = None
        for idx in (getattr(sup, 'grounding_chunk_indices', None) or []):
            if 0 <= idx < len(chunks):
                web = getattr(chunks[idx], 'web', None)
                if web and getattr(web, 'uri', None):
                    url = web.uri
                    titulo = getattr(web, 'title', None) or url
                    break
        if not url:
            continue
        citacoes.append({
            "inicio": inicio - desvio,
            "fim": fim - desvio,
            "url": url,
            "titulo": titulo,
        })
    return citacoes


def _injetar_citacoes_inline(texto, citacoes):
    """Marca os trechos citados com [^n](url) e monta o bloco Fontes."""
    if not citacoes:
        return texto, ""
    validas = [c for c in citacoes if 0 <= c["inicio"] < c["fim"] <= len(texto)]
    if not validas:
        return texto, ""
    validas.sort(key=lambda c: (c["inicio"], c["fim"]))
    numeradas = [(i + 1, c) for i, c in enumerate(validas)]
    for num, c in reversed(numeradas):
        marcador = f" [^{num}]({c['url']})"
        texto = texto[:c["fim"]] + marcador + texto[c["fim"]:]
    linhas = ["**Fontes:**"]
    for num, c in numeradas:
        linhas.append(f"[^{num}] [{c['titulo']}]({c['url']})")
    return texto, "\n\n" + "\n".join(linhas)

def _extrair_resumo(texto):
    """Tira a linha do resumo da rodada do texto que fica a vista: devolve (texto, resumo).

    A marca e escrita de varias maneiras ("[RESUMO_RODADA]", "RESUMO_RODADA:" sem colchetes,
    com negrito ou cabecalho a frente), por isso a procura e tolerante: o que nao casar fica
    no chat a poluir e o resumo perde-se. O teto existe para um resumo gigante nao entrar
    inteiro no contexto da rodada seguinte - e o que ficar cortado di-lo.
    """
    marca = re.compile(r"(?m)^[ \t>*_#]*\[?\s*resumo(?:[ _]da)?[ _]rodada\s*\]?[ \t>*_:#]*",
                       re.IGNORECASE)
    achado = marca.search(texto or "")
    if not achado:
        return texto, ""
    resumo = texto[achado.end():].strip()
    if len(resumo) > _LIMITE_DO_RESUMO:
        resumo = resumo[:_LIMITE_DO_RESUMO].rstrip() + " [...resumo cortado]"
    return texto[:achado.start()].strip(), resumo

def montar_bloco_continuidade():
    """Bloco de continuidade: checkpoint pendente + bootstrap em andamento."""
    contexto_continuidade = ""
    bloco_continuidade = ""
    checkpoint = carregar_checkpoint()
    if checkpoint:
        contexto_continuidade = formatar_checkpoint(checkpoint)
        bloco_continuidade = (
            "=== ESTADO DE CONTINUIDADE PENDENTE ===\n"
            f"{contexto_continuidade}\n"
            "Use este contexto SOMENTE se o pedido atual do usuário indicar que ele quer retomar a tarefa interrompida. "
            "Caso contrário, ignore este bloco e atenda o pedido atual.\n"
        )
    bootstrap = tool_gerenciar_bootstrap(acao="ler", silencioso=True)
    if bootstrap and not bootstrap.startswith("Nenhum estado") and not bootstrap.startswith("ERRO"):
        bloco_continuidade += (
            "=== ESTADO DE BOOTSTRAP EM ANDAMENTO ===\n"
            f"{bootstrap}\n"
            "Retome o bootstrap de onde parou se o pedido atual estiver relacionado a ele. Se o campo 'aguardando' "
            "estiver preenchido, verifique se o usuário já forneceu a credencial/valor nesta mensagem antes de continuar. "
            "Se o pedido não tiver relação com o bootstrap, ignore este bloco.\n"
        )
    return contexto_continuidade, bloco_continuidade


_FERRAMENTAS_DE_PROGRESSO = {
    "tool_salvar_arquivo", "tool_substituir_texto", "tool_substituir_tudo",
    "tool_substituir_lote", "tool_substituir_regex", "tool_deletar_arquivo",
    "tool_mover_funcao_verbatim", "tool_mover_bloco_verbatim", "tool_remover_funcao",
    "tool_executar_comando", "tool_gerir_projeto", "tool_publicar_git",
    "tool_atualizar_plano", "tool_iniciar_plano", "tool_gerar_modelo",
    "tool_gerar_imagem", "tool_baixar_arquivo", "tool_editor_do_unreal",
    "tool_publicar_artigo", "tool_publicar_release", "tool_executar_processo",
}


def _pausar_persistente_pelo_stop():
    """O botao de parar do utilizador pausa a missao - nao a da por concluida."""
    try:
        if servico_persistente.ativo():
            servico_persistente.pausar("parado pelo utilizador (botao de parar)")
    except Exception:
        pass


def _decidir_continuacao_persistente(nomes_das_ferramentas, ultimo_texto):
    """O que fazer quando o modelo tenta fechar com a missao persistente aberta.

    Devolve ("continuar", texto_para_injetar) ou ("finalizar", motivo).
    """
    resultado_saldo = servico_persistente.ler_saldo()
    nivel, _valor = servico_persistente.avaliar_saldo(resultado_saldo)
    if nivel == "piso":
        if not servico_persistente.aviso_de_piso_ja_dado():
            servico_persistente.marcar_aviso_de_piso()
            emit_event("status", message=(
                f"Modo persistente: saldo da API no piso ({servico_persistente.texto_do_saldo(resultado_saldo)}). "
                "Vou consolidar e entregar o estado final."
            ))
            texto_do_piso = (
                "[MODO PERSISTENTE - SALDO DA API NO PISO]\n"
                f"O credito da API chegou ao piso ({servico_persistente.texto_do_saldo(resultado_saldo)}). "
                "Esta e a ultima volta: consolide TUDO o que esta feito, grave o estado da missao em nota de memoria "
                "(tool_gerenciar_memoria), atualize o plano (tool_atualizar_plano) e entregue no texto final o estado "
                "atual honesto: o que esta pronto, o que falta e como retomar. Depois pare."
            )
            servico_persistente.proxima_volta(ultimo_texto=ultimo_texto)
            return ("continuar", texto_do_piso)
        servico_persistente.pausar("saldo da API no piso")
        emit_event("status", message="Modo persistente pausado: saldo da API esgotado. Recarregue o credito para retomar.")
        return ("finalizar", "saldo")
    if nivel == "aviso":
        ultimo_aviso = float(servico_persistente.estado_atual().get("aviso_saldo_em") or 0)
        if time.time() - ultimo_aviso > 1800:
            servico_persistente.marcar_aviso_de_saldo()
            emit_event("status", message=f"Modo persistente: saldo da API baixo ({servico_persistente.texto_do_saldo(resultado_saldo)}).")
    houve_progresso = any(nome in _FERRAMENTAS_DE_PROGRESSO for nome in nomes_das_ferramentas)
    serie, _aviso_estagnacao, deve_pausar = servico_persistente.registar_progresso(houve_progresso)
    if deve_pausar:
        servico_persistente.pausar(f"estagnado: {serie} voltas sem progresso")
        emit_event("status", message=(
            f"Modo persistente pausado: {serie} voltas seguidas sem alteracao no projeto. "
            "Retome com tool_modo_persistente(acao='retomar') depois de rever o plano."
        ))
        return ("finalizar", "estagnado")
    servico_persistente.proxima_volta(ultimo_texto=ultimo_texto)
    return ("continuar", servico_persistente.mensagem_de_continuacao(ultimo_texto))

def _bruto_da_imagem_anexada(img_data):
    """(bytes, nome) de um anexo do frontend: o dict {base64, name, mime} ou a propria string base64."""
    if isinstance(img_data, dict):
        codificado = img_data.get("base64")
        nome = img_data.get("name") or "imagem"
    else:
        codificado, nome = img_data, "imagem"
    if not codificado:
        return None, nome
    try:
        return base64.b64decode(codificado), nome
    except Exception:
        return None, nome

def _guardar_imagem_anexada(bruto, nome):
    """Grava o anexo do chat em .axio/anexos/ e devolve o caminho dentro do projeto."""
    raiz = estado.get("pasta_raiz")
    if not bruto or not raiz:
        return ""
    limpo = re.sub(r"[^\w.\- ]", "_", os.path.basename(nome or "")).strip() or "imagem"
    if not os.path.splitext(limpo)[1]:
        limpo = f"{limpo}.png"
    pasta = os.path.join(raiz, ".axio", "anexos")
    try:
        os.makedirs(pasta, exist_ok=True)
        destino = os.path.join(pasta, limpo)
        if os.path.exists(destino) and open(destino, "rb").read() != bruto:
            nome_base, ext = os.path.splitext(limpo)
            destino = os.path.join(pasta, f"{nome_base}_{hashlib.sha1(bruto).hexdigest()[:8]}{ext}")
        if not os.path.exists(destino):
            with open(destino, "wb") as f:
                f.write(bruto)
        return os.path.relpath(destino, raiz).replace("\\", "/")
    except OSError:
        return ""

def _rotulo_da_imagem(nome, indice):
    """Nome curto e estavel do anexo ('imagem 2'), para o modelo e o utilizador falarem da mesma imagem."""
    base = os.path.basename(str(nome or "")).strip()
    generico = re.fullmatch(
        r"(?:image|imagem|blob|screenshot|captura|clipboard|anexo)[\s_.-]*[\d\s:.,-]*(?:\.\w{2,5})?",
        base,
        re.IGNORECASE,
    )
    if not base or generico:
        return f"imagem {indice}"
    return f"imagem {indice} ({base})"

def _duracao_do_turno(turno, inicio):
    """Duracao em ms contada do id do turno, que e um epoch em ms.

    O `inicio` que chega aqui pode ser de um turno anterior: quando um turno fica
    pendurado e outro arranca por cima, a interface restaura o `inicio` antigo e a
    duracao sai com horas a mais (medido: 437min para um turno de 97s).
    """
    agora_ms = int(time.time() * 1000)
    achado = re.search(r"(?<!\d)(\d{13})(?!\d)", str(turno or ""))
    inicio_ms = int(achado.group(1)) if achado else 0
    decorrido = agora_ms - inicio_ms
    if inicio_ms and 0 < decorrido < 24 * 3600 * 1000:
        return decorrido
    return int(max(0.0, time.time() - (inicio or time.time())) * 1000)


def gravar_rodada_de_fundo(prompt_usuario, texto_final, ferramentas, pensamentos, inicio):
    """Deixa o turno no log da sessao mesmo que o frontend da area nao o veja.

    Uma rodada que corre numa area que nao esta a vista (o despertador a acordar
    noutro projeto) tem os eventos em fila no frontend e o cartao so nasce quando
    o utilizador abre aquela area. Sem isto o historico ficava vazio para um
    trabalho que existiu. Se o frontend acabar por gravar o mesmo turno, a versao
    dele substitui esta (o turnId e a chave da fusao).
    """
    try:
        turno = str(turn_id_atual() or "")
        titulo = ""
        for linha in str(prompt_usuario or "").splitlines():
            if linha.strip():
                titulo = linha.strip()
                break
        grupo = {
            "id": "turno-" + (turno or str(int(time.time() * 1000))),
            "turnId": turno,
            "timestamp": time.strftime("%H:%M"),
            "title": titulo[:70],
            "name": "",
            "aiResponse": texto_final or "",
            "salvo": False,
            "commit": "",
            "duration": _duracao_do_turno(turno, inicio),
            "tools": [{"name": str(nome), "args": {}} for nome in (ferramentas or [])],
            "thoughts": [str(t) for t in (pensamentos or [])],
            "questions": [],
            "files": [],
        }
        return registar_rodada_de_fundo(grupo)
    except Exception as erro:
        print(f"[sessao] rodada de fundo nao gravada: {erro}")
        return False


def _executar_chamada(call):
    """Uma chamada de ferramenta: (parte da resposta, imagens, linhas de resumo).

    Modulo-level e sem estado proprio para poder correr em varias threads ao
    mesmo tempo (paralelo.correr). O que ela devolve e juntado pela thread do
    turno, na ordem em que o modelo pediu - e assim que eventos e resumos nao se
    cruzam entre chamadas.
    """
    nome_func = call.name
    args = call.args if call.args else {}
    args_dict = {k: v for k, v in args.items()} if hasattr(args, 'items') else args

    _emitir_status_da_ferramenta(nome_func, args)
    emit_event("tool_used", name=nome_func, args=args_dict)
    registrar_uso_ferramenta(nome_func, args_dict)

    resumos = []
    _registar_resumo_da_ferramenta(nome_func, args_dict, resumos)

    resultado, conhecida = dispatch(nome_func, args)
    if not conhecida:
        resultado = "Ferramenta desconhecida."
    texto_resultado, imagens_resultado = separar_imagem_do_resultado(resultado)

    parte = types.Part(
        function_response=types.FunctionResponse(
            name=nome_func,
            response={"result": texto_resultado},
            id=getattr(call, 'id', None),
        )
    )
    return parte, imagens_resultado, resumos


def loop_raciocinio_ia(prompt_usuario, modo="auto", imagens_b64=None, use_deepseek=False, turn_id=None, ai_model="gemini", multi_agentes=False, persistente=False):
    set_turn_id(turn_id)
    # Uma rodada pedida pelo UTILIZADOR recomeca a cadeia de entregas automaticas; uma
    # rodada que nos proprios abrimos para ler o resumo dos subagentes nao (senao a
    # cadeia nunca acabava e um agente podia abrir rodadas sem fim).
    try:
        subagentes.registar_inicio_de_rodada()
    except Exception:
        pass
    texto_da_rodada = ""
    estado["bloquear_edicao"] = (modo == "semi")
    estado["consumo_da_rodada"] = 0
    estado["chamadas_da_rodada"] = 0
    estado["urls_navegadas_turno"] = set()
    estado["indice_antes_do_script"] = None
    estado["multi_agentes"] = bool(multi_agentes)
    estado["modo_persistente"] = bool(persistente)
    estado["modelo_do_turno"] = {"modo": modo, "use_deepseek": bool(use_deepseek), "ai_model": ai_model}
    _podar_instrucoes_vencidas()

    emit_event("status", message="Coletando memória...")

    disparar_indexacao_background()
    espelhar_notas_existentes()
    wing_atual = wing_da_pasta(estado["pasta_raiz"])
    palace_path = os.path.expanduser("~/.mempalace/palace")


    contexto = coletar_contexto(prompt_usuario, wing_atual, palace_path)

    contexto_projeto = contexto.get("projeto", "")
    contexto_memoria = contexto.get("memoria", "")
    contexto_ai_memory = contexto.get("ai_memory", "")
    contexto_skills = contexto.get("skills", "")
    contexto_codigo = contexto.get("codigo", "")

    contexto_edicoes = _formatar_edicoes_recentes()

    if estado.get("cancel_requested"):
        estado["cancel_requested"] = False
        _pausar_persistente_pelo_stop()
        emit_event("status", message=" ")
        emit_event("cancel")
        return

    contexto_continuidade, bloco_continuidade = montar_bloco_continuidade()

    instrucao = build_system_instructions(modo, contexto_memoria, contexto_ai_memory, bloco_continuidade, contexto_projeto, contexto_codigo, contexto_edicoes, tem_web_search=busca_configurada(), use_deepseek=use_deepseek, mensagem_usuario=prompt_usuario, ai_model=ai_model, contexto_skills=contexto_skills)

    ferramentas_base, config = config_do_turno(instrucao, modo, use_deepseek, ai_model)
    
    partes_usuario = [types.Part.from_text(text=prompt_usuario)]
    for indice_img, img_data in enumerate(imagens_b64 or [], 1):
        bruto, nome = _bruto_da_imagem_anexada(img_data)
        rotulo = _rotulo_da_imagem(nome, indice_img)
        try:
            partes_imagem = partes_da_imagem(bruto) if bruto else []
        except Exception:
            partes_imagem = []
        if not partes_imagem:
            emit_event("status", message=f"Aviso: a imagem '{nome}' nao pode ser lida e foi ignorada.")
            continue
        caminho_anexo = _guardar_imagem_anexada(bruto, nome)
        etiqueta = f"[Imagem anexada: {rotulo}]"
        if caminho_anexo:
            etiqueta = (f"[Imagem anexada: {rotulo} | gravada em {caminho_anexo} -"
                        " use este caminho nas ferramentas de visao e de medida]")
        partes_usuario.append(types.Part.from_text(text=etiqueta))
        if len(partes_imagem) > 1:
            emit_event("status", message=(
                f"A imagem '{rotulo}' e grande: segue em {len(partes_imagem)} pedacos, cada um em"
                " tamanho original, para o texto fino chegar legivel."
            ))
        for indice, (bytes_envio, mime_anexo) in enumerate(partes_imagem, 1):
            if len(partes_imagem) > 1:
                partes_usuario.append(types.Part.from_text(
                    text=f"[Parte {indice}/{len(partes_imagem)} da imagem '{rotulo}': em tamanho original,"
                         " olhe para TODAS antes de concluir]"
                ))
            partes_usuario.append(types.Part.from_bytes(data=bytes_envio, mime_type=mime_anexo))
        
    from src.backend.services.uso_dados import opcoes as _opcoes_do_prompt
    lista_historico = (historico_para_o_modelo(use_deepseek=use_deepseek)
                       if _opcoes_do_prompt().get("usar_historico", True) else [])
    historico_sessao = list(lista_historico) + [types.Content(role="user", parts=partes_usuario)]
    _tokens_fixos = contar_tokens(instrucao) + contar_tokens(texto_de_ferramentas(ferramentas_base))
    medir_contexto(historico=historico_sessao, tokens_base=_tokens_fixos, fase="execucao", use_deepseek=use_deepseek)
    
    ferramentas_usadas_rodada = []
    pensamentos_da_rodada = []
    iniciar_rodada_viva(prompt_usuario)
    ferramentas_desde_a_volta = []
    tentativas_transitorias = 0
    contador_chamadas_api = 0
    tempo_inicio_rodada = time.time()
    
    while True:
        if estado.get("cancel_requested"):
            estado["cancel_requested"] = False
            _pausar_persistente_pelo_stop()
            emit_event("status", message=" ")
            emit_event("cancel")
            return
            
        try:
            contador_chamadas_api += 1
            decorrido_s = int(time.time() - tempo_inicio_rodada)
            if servico_persistente.ativo():
                _dados_p = servico_persistente.estado_atual()
                _total_s = int(time.time() - float(_dados_p.get("inicio") or time.time()))
                aviso_relogio = (
                    f"[SISTEMA-RELÓGIO] Chamada de API nº {contador_chamadas_api} | Data e hora: {_relogio_do_prompt()} | "
                    f"Modo persistente: volta {int(_dados_p.get('voltas') or 0) + 1} | missão com "
                    f"{_total_s // 3600}h{(_total_s % 3600) // 60:02d}min | saldo da API: {servico_persistente.texto_do_saldo()}. "
                    "Com o modo persistente ativo, tempo e gasto NÃO são a tua preocupação enquanto houver saldo: foco na "
                    "entrega final fiel ao pedido. Só encerra de verdade com tool_modo_persistente(acao='concluir', prova=...). "
                    "Mas a regra anti-loop continua: 2 tentativas falhas na MESMA estratégia = pare, troque de abordagem ou "
                    "use tool_buscar_web em fonte oficial; nunca repita a mesma chamada à espera de outro resultado; releia "
                    "o plano e as notas antes de decidir o próximo passo (o disco é a verdade, não a lembrança)."
                )
            else:
                aviso_relogio = (
                    f"[SISTEMA-RELÓGIO] Chamada de API nº {contador_chamadas_api} desta rodada | "
                    f"Data e hora: {_relogio_do_prompt()} | Tempo decorrido desde o início da tarefa: "
                    f"{decorrido_s // 60}min {decorrido_s % 60}s. "
                    "Se já tentou a MESMA estratégia 2+ vezes sem progresso, PARE de insistir: "
                    "troque de abordagem, use tool_buscar_web ou seja honesto com o usuário. "
                    "15 minutos é tempo mais que suficiente para resolver algo simples."
                )
            texto_aviso = aviso_relogio
            plano_pendente = _formatar_plano_pendente()
            if plano_pendente:
                texto_aviso += "\n\n" + plano_pendente
            avisos_de_janela = _drenar_avisos_de_janela()
            if avisos_de_janela:
                texto_aviso += "\n\n" + avisos_de_janela
            instrucao_viva, imagens_vivas = _drenar_instrucoes_ao_vivo()
            if instrucao_viva:
                partes_vivas = [types.Part.from_text(text=instrucao_viva)]
                for img in imagens_vivas:
                    try:
                        partes_vivas.append(types.Part.from_bytes(
                            data=base64.b64decode(img["base64"]),
                            mime_type=img.get("mime") or "image/png"))
                    except Exception as erro_img:
                        print(f"[INSTRUCAO AO VIVO] imagem ignorada: {erro_img}")
                historico_sessao.append(types.Content(role="user", parts=partes_vivas))
                if instrucao_viva.startswith("[RESULTADO DOS SUBAGENTES]"):
                    emit_event("status", message="Resultado dos agentes recebido - a conferir.")
                else:
                    emit_event("status", message="Instrucao ao vivo recebida - a ajustar o rumo.")
            historico_sessao.append(types.Content(role="user", parts=[types.Part.from_text(text=texto_aviso)]))
            if contador_chamadas_api == 1:
                emit_event("status", message="Enviando...")
            else:
                emit_event("status")
            usado_da_chamada = 0
            if use_deepseek is False and poupar_budget_gemini(historico_sessao):
                usado_da_chamada = medir_contexto(historico=historico_sessao, tokens_base=_tokens_fixos, fase="execucao",
                                                  use_deepseek=use_deepseek)
            if not usado_da_chamada:
                usado_da_chamada = _tokens_fixos + tokens_historico(historico_sessao)
            registrar_consumo(usado_da_chamada)
            response = chamar_api_com_retry(historico_sessao, config, use_deepseek=use_deepseek, ai_model=ai_model,
                                            cancelavel=True)
            tentativas_transitorias = 0
            
            if response is None:
                emit_event("error", message="Erro: A API não retornou uma resposta válida.")
                break
                
            if estado.get("cancel_requested"):
                estado["cancel_requested"] = False
                _pausar_persistente_pelo_stop()
                emit_event("status", message=" ")
                emit_event("cancel")
                return
                
            if response.candidates and hasattr(response.candidates[0], 'grounding_metadata') and response.candidates[0].grounding_metadata:
                metadata = response.candidates[0].grounding_metadata
                if hasattr(metadata, 'grounding_chunks') and metadata.grounding_chunks:
                    urls = []
                    for chunk in metadata.grounding_chunks:
                        if hasattr(chunk, 'web') and chunk.web and hasattr(chunk.web, 'uri'):
                            urls.append(chunk.web.uri)
                    if urls:
                        urls_formatadas = ", ".join(urls)
                        emit_event("status", message=f"Grounding: {urls_formatadas}")
                        emit_event("tool_used", name="Google Grounding", args={"urls_visitadas": urls})
                        ferramentas_usadas_rodada.append(f"Usou Google Grounding. Links: {urls_formatadas}")
                
            pensamentos = []
            textos_finais = []
            citacoes_grounding = []
            
            if response.candidates and response.candidates[0].content.parts:
                partes = response.candidates[0].content.parts
                pensamentos, textos_finais = extrair_pensamentos_e_textos(partes, bool(response.function_calls))
                citacoes_grounding = _extrair_citacoes_grounding(response, textos_finais)
                            
            if pensamentos:
                emit_event("ai_thought", text="\n\n".join(pensamentos))
                pensamentos_da_rodada.extend(pensamentos)
                registar_pensamentos(pensamentos)

            if response.function_calls:
                historico_sessao.append(response.candidates[0].content)
                partes_resposta = []
                imagens_das_ferramentas = []
                medir_contexto(historico=historico_sessao, tokens_base=_tokens_fixos, fase="execucao", use_deepseek=use_deepseek)
                
                if estado.get("cancel_requested"):
                    estado["cancel_requested"] = False
                    _pausar_persistente_pelo_stop()
                    emit_event("status", message=" ")
                    emit_event("cancel")
                    return

                for parte, imagens_resultado, resumos in paralelo.correr(response.function_calls, _executar_chamada):
                    partes_resposta.append(parte)
                    imagens_das_ferramentas.extend(imagens_resultado)
                    ferramentas_usadas_rodada.extend(resumos)
                ferramentas_desde_a_volta.extend(getattr(chamada, "name", "") for chamada in response.function_calls)
                
                historico_sessao.append(types.Content(role="user", parts=partes_resposta))
                if imagens_das_ferramentas:
                    partes_visao = partes_das_imagens(imagens_das_ferramentas)
                    if partes_visao:
                        historico_sessao.append(types.Content(role="user", parts=partes_visao))
                emit_event("status")
                medir_contexto(historico=historico_sessao, tokens_base=_tokens_fixos, fase="execucao", use_deepseek=use_deepseek)
                
            else:
                # O modelo decidiu fechar a rodada. Antes de aceitar, olha para a fila: se
                # o utilizador escreveu enquanto eu trabalhava, a instrucao dele manda mais
                # do que a minha decisao de terminar e a rodada continua.
                instrucao_pendente, imagens_pendentes = _drenar_instrucoes_ao_vivo()
                if instrucao_pendente or imagens_pendentes:
                    try:
                        if response.candidates and response.candidates[0].content:
                            historico_sessao.append(response.candidates[0].content)
                    except Exception:
                        pass
                    texto_pendente = instrucao_pendente or (
                        "[IMAGEM AO VIVO DO UTILIZADOR] Ele anexou a imagem abaixo sem escrever: "
                        "olhe para ela e tire dai a correcao que ele esta a pedir."
                    )
                    partes_pendentes = [types.Part.from_text(text=texto_pendente)]
                    for img in imagens_pendentes:
                        try:
                            partes_pendentes.append(types.Part.from_bytes(
                                data=base64.b64decode(img["base64"]),
                                mime_type=img.get("mime") or "image/png"))
                        except Exception as erro_img:
                            print(f"[INSTRUCAO AO VIVO] imagem ignorada: {erro_img}")
                    historico_sessao.append(types.Content(role="user", parts=partes_pendentes))
                    emit_event("status", message="A instrucao chegou antes de eu fechar - a continuar a rodada.")
                    continue

                if servico_persistente.ativo():
                    acao_persistente, detalhe_persistente = _decidir_continuacao_persistente(
                        ferramentas_desde_a_volta, "\n".join(textos_finais).strip())
                    if acao_persistente == "continuar":
                        try:
                            if response.candidates and response.candidates[0].content:
                                historico_sessao.append(response.candidates[0].content)
                        except Exception:
                            pass
                        historico_sessao.append(types.Content(
                            role="user", parts=[types.Part.from_text(text=detalhe_persistente)]))
                        ferramentas_desde_a_volta = []
                        emit_event("status", message=servico_persistente.resumo_curto() or "Modo persistente: a continuar.")
                        continue

                texto_final = "\n".join(textos_finais).strip()
                
                texto_final = re.sub(r"The following is an ephemeral message.*?</EPHEMERAL_MESSAGE>", "", texto_final, flags=re.DOTALL).strip()
                
                texto_final = re.sub(r'^\s*\[Axio (Coder|Counselor)\]:\s*', '', texto_final)
                texto_final = re.sub(r'^\s*Axio (Coder|Counselor)\s*:?\s*', '', texto_final)
                
                if not texto_final:
                    texto_final = "⚠️ [Aviso do Sistema] O processamento foi concluído, mas o agente esqueceu de escrever a mensagem final."

                texto_final, resumo_semantico = _extrair_resumo(texto_final)
                if resumo_semantico and not texto_final:
                    texto_final = "Processamento concluído."
                texto_da_rodada = texto_final

                texto_usuario_final = prompt_usuario
                linhas_sistema = []
                if ferramentas_usadas_rodada:
                    linhas_sistema.append("[SISTEMA] Ferramentas usadas na rodada anterior: " + " | ".join(ferramentas_usadas_rodada))
                if resumo_semantico:
                    linhas_sistema.append(
                        "===== [SISTEMA - CONTEXTO DE FUNDO, NAO E PEDIDO] ===== "
                        "Resumo da rodada anterior, gravado em " + _relogio_do_prompt() + ": "
                        + resumo_semantico +
                        " || Isto e memoria do que ja foi feito e respondido numa rodada passada: NAO retome "
                        "este assunto, NAO repita o que ele diz e NAO o trate como pedido - responda so ao que "
                        "o pedido acima tocar. ====="
                    )
                elif any(f in (" | ".join(ferramentas_usadas_rodada)) for f in ("tool_salvar_arquivo", "tool_substituir_texto", "tool_substituir_tudo", "tool_deletar_arquivo", "tool_mover_funcao_verbatim", "tool_mover_bloco_verbatim")):
                    linhas_sistema.append("[SISTEMA] ⚠️ Resumo obrigatório ausente nesta rodada (houve edição).")
                if linhas_sistema:
                    texto_usuario_final = f"{prompt_usuario}\n\n" + "\n".join(linhas_sistema)

                estado["historico_chat"].append(types.Content(role="user", parts=[types.Part.from_text(text=texto_usuario_final)]))
                
                nome_agente_atual = "Axio Coder"
                texto_historico = f"[{nome_agente_atual}]: {texto_final}"
                estado["historico_chat"].append(types.Content(role="model", parts=[types.Part.from_text(text=texto_historico)]))
                medir_contexto(tokens_base=_tokens_fixos, use_deepseek=use_deepseek)
                
                timestamp = str(int(time.time()))
                pasta_chats = caminho_estado_projeto("chats")
                if pasta_chats:
                    os.makedirs(pasta_chats, exist_ok=True)
                    caminho_memo = os.path.join(pasta_chats, f"sessao_{timestamp}.txt")
                    memo_humano = truncar_mensagem_historico(texto_usuario_final)
                    memo_ia = truncar_mensagem_historico(texto_final)
                    with open(caminho_memo, "w", encoding="utf-8") as f:
                        f.write(f"Humano: {memo_humano}\nIA: [{nome_agente_atual}]: {memo_ia}\n")
                
                texto_exibicao = texto_final
                if citacoes_grounding:
                    texto_exibicao, bloco_fontes = _injetar_citacoes_inline(texto_final, citacoes_grounding)
                    if bloco_fontes:
                        texto_exibicao += bloco_fontes
                rodape_caderno = aviso_de_pendentes_no_texto(texto_exibicao)
                if rodape_caderno:
                    texto_exibicao += rodape_caderno
                emit_event("ai_response", message=texto_exibicao)
                emit_event("ai_question", text=prompt_usuario)
                emitir_diffs_dos_scripts()
                gravar_rodada_de_fundo(prompt_usuario, texto_exibicao,
                                        ferramentas_usadas_rodada,
                                        pensamentos_da_rodada, tempo_inicio_rodada)
                havia_pedido = ha_pedido_de_reinicio()
                reiniciar_agora = reinicio_pendente_para_fechar_rodada(chave_do_workspace())
                aviso_de_reinicio = ""
                if havia_pedido and not reiniciar_agora:
                    impede = trabalho_que_impede_reinicio(chave_do_workspace())
                    aviso_de_reinicio = "Reinício pendente - " + "; ".join(impede) + "."
                    emit_event("status", message=aviso_de_reinicio)
                emit_event("done", reiniciar=reiniciar_agora, reinicio_pendente=aviso_de_reinicio)
                if reiniciar_agora:
                    emit_event("reinicio_da_interface", motivo="fim da rodada", workspace="", turn_id=None)

                if pasta_chats:
                    threading.Thread(
                        target=minerar_em_segundo_plano,
                        args=(pasta_chats, wing_atual),
                        daemon=True,
                    ).start()
                break
                
        except ErroCancelado:
            estado["cancel_requested"] = False
            _pausar_persistente_pelo_stop()
            emit_event("status", message=" ")
            emit_event("cancel")
            return
        except ErroContextoExcedido as e:
            if compactar_historico(historico_sessao):
                emit_event("status", message="Limite de contexto atingido. Compactando histórico e continuando...")
                continue
            salvar_checkpoint(prompt_usuario, use_deepseek, e, ferramentas_usadas_rodada, historico_sessao)
            emit_event("status", message=f"Erro (contexto excedido): {str(e)}")
            consumir_pedido_de_reinicio()
            emit_event("done")
            break
        except Exception as e:
            if servico_persistente.ativo() and eh_erro_transitorio(str(e)) and tentativas_transitorias < 6:
                tentativas_transitorias += 1
                espera_retry = min(120, 15 * tentativas_transitorias)
                emit_event("status", message=(
                    f"Modo persistente: erro transitorio da API ({mensagem_amigavel_de_erro(e) or type(e).__name__}). "
                    f"Tento de novo em {espera_retry}s."))
                time.sleep(espera_retry)
                continue
            salvar_checkpoint(prompt_usuario, use_deepseek, e, ferramentas_usadas_rodada, historico_sessao)
            amigavel = mensagem_amigavel_de_erro(e)
            emit_event("status", message=f"Erro: {amigavel or str(e)}")
            consumir_pedido_de_reinicio()
            emit_event("done")
            break

    _turno_da_conversa = str(turn_id_atual() or "")
    _commit_da_conversa = estado.get("commit_do_agente") or {}
    try:
        from src.backend.services.session import epoch_de_id_grupo
        _epoca_da_conversa = epoch_de_id_grupo(_turno_da_conversa)
        if _epoca_da_conversa and int(_commit_da_conversa.get("quando") or 0) < _epoca_da_conversa:
            _commit_da_conversa = {}
    except Exception:
        _commit_da_conversa = {}
    guardar_conversa_da_area(chave_do_workspace(), estado.get("pasta_raiz", ""),
                             estado.get("historico_chat") or [],
                             turno_id=_turno_da_conversa,
                             titulo=prompt_usuario,
                             commit=str(_commit_da_conversa.get("hash") or ""),
                             commit_nome=str(_commit_da_conversa.get("mensagem") or ""))
    fechar_rodada(texto_da_rodada)
    # O turno NAO fecha por cima de quem ainda trabalha: com levas de subagentes vivas o
    # resumo delas chega depois desta rodada, e o aviso prepara o utilizador para a
    # rodada que se abre sozinha quando acabarem (subagentes.fechar_turno tambem garante
    # que uma entrega ja na fila e lida por alguem, em vez de morrer com o turno).
    try:
        aviso_das_levas = subagentes.fechar_turno()
    except Exception:
        aviso_das_levas = ""
    if aviso_das_levas:
        emit_event("status", message=aviso_das_levas)
