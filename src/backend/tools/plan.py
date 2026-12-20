"""Plano de execucao e arquitetura: planejar, iniciar, atualizar e adicionar etapa.

Verbatim de tools/filesystem.py; importa-lo e o que regista as suas 4 tools de
plano. Acoplamento a saber: `tool_planejar_arquitetura` valida as URLs contra as
navegacoes do turno em `estado['urls_navegadas_turno']` (preenchido em tools/web.py),
por isso inventar URL ali continua a ser recusado.
"""
import json
import re
from datetime import datetime

from src.backend.services.materiais import (
    definir_projeto_do_material,
    destino_de_material,
    rotulo_de_material,
    slug,
)
from src.backend.state import estado, emit_event
from src.backend.tools.registry import register


@register(
    "tool_planejar_arquitetura",
    "Obrigatorio antes de criar projetos novos: valida a stack e libera a trava de seguranca para salvar arquivos. Fluxo PESQUISA-PRIMEIRO: pesquise na documentacao OFICIAL antes e decida pelo que leu - o backend valida que as URLs citadas foram mesmo navegadas neste turno. Uma linha por categoria (Linguagem, Runtime, Framework, Dependencias, API externa, Build, CI/CD, Banco de dados, Estilo), so a versao ESTAVEL mais recente confirmada, sem adjetivos vagos e sem escrever o que nao existe. Formato exato dos quatro campos: tool_manual('tool_planejar_arquitetura').",
    {
        'stack': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'urls_pesquisadas': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'estrutura_pastas': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'etapas_planejamento': {"tipo": "STRING", "obrig": True, "padrao": ""},
    },
    disponivel="edicao",
)
def tool_planejar_arquitetura(stack: str, urls_pesquisadas: str, estrutura_pastas: str, etapas_planejamento: str):
    urls_declaradas = [u.rstrip('/').rstrip('.,;') for u in re.findall(r'https?://[^\s,;]+', urls_pesquisadas or "")]
    navegadas = {u.rstrip('/') for u in estado.get("urls_navegadas_turno", set())}

    if not navegadas:
        return (
            "⚠️ VALIDAÇÃO DE FONTES FALHOU: você ainda não pesquisou na web neste turno.\n"
            "Antes de planejar a arquitetura, PESQUISE (tool_buscar_web) a stack e as melhores práticas "
            "na documentação OFICIAL (docs.*, developer.mozilla.org, site oficial ou GitHub oficial).\n"
            "Só então liste no campo 'urls_pesquisadas' APENAS as URLs que realmente abriu."
        )

    if not urls_declaradas:
        return (
            "⚠️ VALIDAÇÃO DE FONTES FALHOU: o campo 'urls_pesquisadas' está vazio ou sem URLs.\n"
            "Liste UMA por linha as URLs que você REALMENTE abriu neste turno (as que apareceram no status 'Navegando:')."
        )

    inventadas = [u for u in urls_declaradas if u not in navegadas]
    if inventadas:
        return (
            "⚠️ VALIDAÇÃO DE FONTES FALHOU: as URLs abaixo NÃO correspondem a nenhuma navegação real deste turno "
            "(não as invente nem troque blog por MDN):\n" +
            "\n".join(f"  - {u}" for u in inventadas) +
            "\n\nURLs realmente navegadas neste turno:\n" +
            "\n".join(f"  - {u}" for u in sorted(navegadas)) +
            "\n\nRefaça a pesquisa em documentação oficial e cite apenas o que abriu de verdade."
        )

    estado["projeto_planejado"] = True
    estado["plano_stack"] = {
        "stack": stack,
        "urls_pesquisadas": urls_pesquisadas,
        "estrutura_pastas": estrutura_pastas,
    }
    emit_event("executing", function="Planejamento de Arquitetura Concluído")
    return f"SUCESSO: Arquitetura planejada e validada. Trava de segurança liberada. Você pode começar a criar os arquivos.\nStack: {stack}\nEtapas: {etapas_planejamento}"


@register(
    "tool_iniciar_plano",
    "Exibe o plano na coluna 3 E grava em gerados/<projeto>/planos/<ficheiro>.md, reescrevendo sempre o mesmo ficheiro (nunca acumula). plano_json: [{'id','titulo','tarefas':[...],'corpo':'texto da fase'}]. 'objetivo' e o paragrafo do topo; 'ficheiro' fixa o nome - repetir o mesmo nome continua o MESMO plano, com as caixas ja marcadas lidas do ficheiro. Para ajustar uma fase, chame de novo com o JSON completo. 'projeto' escolhe a gaveta de gerados (ex: 'unreal' com o Axio aberto) e fixa-a na sessao.",
    {
        'plano_json': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'objetivo': {"tipo": "STRING", "obrig": False, "padrao": ""},
        'ficheiro': {"tipo": "STRING", "obrig": False, "padrao": ""},
        'projeto': {"tipo": "STRING", "obrig": False, "padrao": "",
                    "desc": "Gaveta de gerados/ onde o plano vive (ex: 'unreal', 'tibia74'). Vazio usa o projeto aberto; preenchido fixa a sessao nessa gaveta."},
    },
    disponivel="edicao",
)
def tool_iniciar_plano(plano_json: str, objetivo: str = "", ficheiro: str = "", projeto: str = ""):
    try:
        plano = json.loads(plano_json)
        if (projeto or "").strip():
            definir_projeto_do_material(projeto)
            estado["plano_arquivo"] = ""
        nome = slug(ficheiro) or slug(objetivo)
        if nome:
            estado["plano_nome"] = nome
            estado["plano_arquivo"] = ""
        if (objetivo or "").strip():
            estado["plano_objetivo"] = objetivo.strip()
        caminho = _caminho_do_plano(plano)
        estado["plano_arquivo"] = caminho
        do_disco = _concluidas_do_ficheiro(caminho)
        anterior = {e.get("id"): e for e in (estado.get("plano_atual") or []) if isinstance(e, dict)}
        for i, etapa in enumerate(plano):
            tarefas, marcadas = _normalizar_tarefas(etapa.get("tarefas", []))
            etapa["tarefas"] = tarefas
            ja_feitas = set(anterior.get(etapa.get("id"), {}).get("tarefas_concluidas", [])) | do_disco | marcadas
            etapa["tarefas_concluidas"] = [t for t in tarefas if t in ja_feitas]
            etapa["revelada"] = (i == 0) or bool(etapa["tarefas_concluidas"])
        estado["plano_atual"] = plano
        guardado = _gravar_plano(plano)
        primeira = plano[0] if plano else None
        emit_event("executing", function="Iniciando plano de execução")
        emit_event("plan_started", plan=[primeira] if primeira else [], stack=estado.get("plano_stack"), total=len(plano))
        return f"SUCESSO: Plano iniciado e exibido na interface.{guardado}"
    except Exception as e:
        return f"ERRO ao iniciar plano: {str(e)}"


def _normalizar_tarefas(tarefas):
    """Aceita 'texto', '[ ] texto' e '[x] texto'; devolve o texto limpo e as que ja vinham feitas."""
    limpas, feitas = [], set()
    for bruta in tarefas or []:
        texto = str(bruta or "").strip()
        if texto[:3].lower() == "[x]":
            texto = texto[3:].strip()
        elif texto[:3] == "[ ]":
            texto = texto[3:].strip()
        if not texto:
            continue
        if str(bruta).strip()[:3].lower() == "[x]":
            feitas.add(texto)
        limpas.append(texto)
    return limpas, feitas


def _markdown_do_plano(plano, objetivo=""):
    """O plano inteiro em markdown: objetivo, uma seccao por fase com o corpo, e as caixas das tarefas."""
    partes = [f"# Plano de execução\n\n_Atualizado a {datetime.now().strftime('%Y-%m-%d %H:%M')}_\n\n"]
    if (objetivo or "").strip():
        partes.append(objetivo.strip() + "\n\n")
    for numero, etapa in enumerate(plano, 1):
        tarefas = etapa.get("tarefas", [])
        feitas = set(etapa.get("tarefas_concluidas", []))
        if tarefas and all(t in feitas for t in tarefas):
            marca = " · concluída"
        elif feitas:
            marca = " · em curso"
        else:
            marca = ""
        partes.append(f"## {numero}. {etapa.get('titulo', 'Etapa')}{marca}\n\n")
        corpo = (etapa.get("corpo") or "").strip()
        if corpo:
            partes.append(corpo + "\n\n")
        for tarefa in tarefas:
            partes.append(f"- [{'x' if tarefa in feitas else ' '}] {tarefa}\n")
        partes.append("\n")
    return "".join(partes)


def _nome_do_plano(plano):
    for fonte in (estado.get("plano_nome"), estado.get("plano_objetivo"), (plano[0].get("titulo") if plano else "")):
        nome = slug(fonte or "")
        if nome:
            return nome
    return "plano"


def _caminho_do_plano(plano):
    if not estado.get("pasta_raiz"):
        return ""
    if estado.get("plano_arquivo"):
        return estado["plano_arquivo"]
    return destino_de_material("plano", _nome_do_plano(plano) + ".md")


def _concluidas_do_ficheiro(caminho):
    """Tarefas ja marcadas no md, para o mesmo plano continuar depois de um reinicio do backend."""
    feitas = set()
    if not caminho:
        return feitas
    try:
        with open(caminho, encoding="utf-8") as f:
            for linha in f:
                achado = re.match(r"^- \[x\]\s*(.+?)\s*$", linha)
                if achado:
                    feitas.add(achado.group(1))
    except OSError:
        return feitas
    return feitas


def _gravar_plano(plano):
    """REESCREVE o plano em gerados/<projeto>/planos/ (substitui, nunca acrescenta) e devolve a linha da resposta."""
    try:
        if not plano:
            return ""
        caminho = _caminho_do_plano(plano)
        if not caminho:
            return ""
        estado["plano_arquivo"] = caminho
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(_markdown_do_plano(plano, estado.get("plano_objetivo", "")))
        return f" Gravado em {rotulo_de_material(caminho)}."
    except Exception as falha:
        return f" (o plano nao pode ser gravado em disco: {falha})"


@register(
    "tool_atualizar_plano",
    'Atualiza o status de uma tarefa no plano visual. Risca a tarefa concluída e, se etapa_concluida=true, marca a etapa inteira como concluída.',
    {
        'id_etapa': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'tarefa_concluida': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'etapa_concluida': {"tipo": "BOOLEAN", "obrig": True, "padrao": False},
    },
    disponivel="edicao",
)
def tool_atualizar_plano(id_etapa: str, tarefa_concluida: str, etapa_concluida: bool):
    plano = estado.get("plano_atual")
    if not plano:
        return ("SEM PLANO ATIVO: reabra-o com tool_iniciar_plano passando o mesmo 'ficheiro' "
                "- o md devolve as tarefas ja marcadas.")
    proxima = None
    if plano:
        for i, etapa in enumerate(plano):
            if etapa.get("id") == id_etapa:
                concluidas = etapa.setdefault("tarefas_concluidas", [])
                if etapa_concluida:
                    concluidas = list(etapa.get("tarefas", []))
                elif tarefa_concluida and tarefa_concluida not in concluidas:
                    concluidas.append(tarefa_concluida)
                etapa["tarefas_concluidas"] = concluidas
                if etapa_concluida and i + 1 < len(plano):
                    prox = plano[i + 1]
                    if not prox.get("revelada"):
                        prox["revelada"] = True
                        proxima = prox
                break
    emit_event("executing", function="Concluindo etapa do plano" if etapa_concluida else f"Atualizando plano: {tarefa_concluida}")
    emit_event("plan_updated", id_etapa=id_etapa, tarefa_concluida=tarefa_concluida, etapa_concluida=etapa_concluida)
    if proxima:
        emit_event("plan_step_added", step=proxima, total=len(plano))
    return f"SUCESSO: Plano atualizado na interface.{_gravar_plano(plano or [])}"


@register(
    "tool_adicionar_etapa_plano",
    "Adiciona uma nova etapa ao plano visual em andamento. nova_etapa_json deve ser uma string JSON: {'id': 'etapa_extra', 'titulo': 'Nova Etapa', 'tarefas': ['Tarefa 1']}",
    {
        'nova_etapa_json': {"tipo": "STRING", "obrig": True, "padrao": ""},
    },
    disponivel="edicao",
)
def tool_adicionar_etapa_plano(nova_etapa_json: str):
    try:
        etapa = json.loads(nova_etapa_json)
        etapa["tarefas_concluidas"] = []
        etapa["revelada"] = True
        plano = estado.get("plano_atual")
        if not isinstance(plano, list):
            return "SEM PLANO ATIVO: reabra-o com tool_iniciar_plano antes de acrescentar etapas."
        plano.append(etapa)
        emit_event("executing", function="Adicionando etapa ao plano")
        emit_event("plan_step_added", step=etapa, total=len(plano) if isinstance(plano, list) else 0)
        return f"SUCESSO: Nova etapa adicionada ao plano na interface.{_gravar_plano(plano if isinstance(plano, list) else [])}"
    except Exception as e:
        return f"ERRO ao adicionar etapa: {str(e)}"
