import json
import os
import re
import shutil
import unicodedata

from src.backend.config import caminho_data
from src.backend.state import nome_do_projeto_atual

LIMITE_DESCRICAO = 1024
LIMITE_DESCRICAO_NO_PROMPT = 230
FICHEIRO_DA_SKILL = "SKILL.md"
AUTOR_AXIO = "Axio Coder"
TETO_DE_LINHAS_DA_SKILL = 500

_RE_NOME = re.compile(r"^[a-z0-9]([a-z0-9-]{0,62}[a-z0-9])?$")
_RE_CABECALHO = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)
_RE_PRECISA_QUOTES = re.compile(r"^[-?:,\[\]{}#&*!|>'\"%@`]|: |\s#")

_CAMPOS_QUE_ESCREVO = ("name", "description")


def _valor_yaml(texto):
    """Escalar seguro: o frontmatter e YAML, e um `: ` no valor sem quotes quebra o parser de quem le de fora."""
    if _RE_PRECISA_QUOTES.search(texto):
        return '"' + texto.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return texto


def _sem_quotes(valor):
    valor = valor.strip()
    if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in ("'", '"'):
        interior = valor[1:-1]
        if valor[0] == '"':
            interior = interior.replace('\\"', '"').replace("\\\\", "\\")
        return interior
    return valor


def _blocos_extras(caminho):
    """Blocos do frontmatter que NAO sao meus (allowed-tools, license, metadata) - mantidos ao atualizar."""
    if not os.path.isfile(caminho):
        return []
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            bruto = fh.read()
    except (OSError, UnicodeError):
        return []
    casamento = _RE_CABECALHO.match(bruto)
    if not casamento:
        return []
    blocos = []
    for linha in casamento.group(1).splitlines():
        if linha[:1] in (" ", "\t") or not linha.strip():
            if blocos:
                blocos[-1].append(linha.rstrip())
            continue
        blocos.append([linha.rstrip()])
    return [
        bloco for bloco in blocos
        if ":" in bloco[0]
        and bloco[0].split(":", 1)[0].strip().lower() not in _CAMPOS_QUE_ESCREVO
    ]


def pasta_skills(criar=True):
    """Biblioteca de skills do projeto aberto.

    No proprio Axio e data/skills (viaja com o codigo); noutro projeto e o
    .axio/skills dele - as receitas de um projeto nao seguem para o seguinte.
    """
    from src.backend.state import caminho_estado_projeto, no_diretorio_do_axio
    if no_diretorio_do_axio():
        pasta = caminho_data("skills")
    else:
        pasta = caminho_estado_projeto("skills") or caminho_data("skills")
    if criar and not os.path.isdir(pasta):
        os.makedirs(pasta, exist_ok=True)
    return pasta


def nome_de_skill(texto):
    """Titulo livre -> nome valido de skill (minusculas, hifens, sem acento)."""
    limpo = unicodedata.normalize("NFKD", str(texto or ""))
    limpo = "".join(c for c in limpo if not unicodedata.combining(c))
    limpo = re.sub(r"[^a-zA-Z0-9]+", "-", limpo).strip("-").lower()
    limpo = re.sub(r"-{2,}", "-", limpo)[:64].strip("-")
    return limpo or "skill"


def _ficheiro_do_estado():
    from src.backend.state import caminho_estado_projeto, no_diretorio_do_axio
    if no_diretorio_do_axio():
        return caminho_data("skills_estado.json")
    return caminho_estado_projeto("skills_estado.json") or caminho_data("skills_estado.json")


def caminho_do_estado():
    return _ficheiro_do_estado()


def _ler_estado():
    vazio = {"desligadas": [], "travada": False}
    caminho = _ficheiro_do_estado()
    if not caminho or not os.path.exists(caminho):
        return vazio
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            dados = json.load(fh)
    except (OSError, ValueError):
        return vazio
    if not isinstance(dados, dict):
        return vazio
    desligadas = dados.get("desligadas") or []
    return {
        "desligadas": [d for d in desligadas if isinstance(d, str)],
        "travada": bool(dados.get("travada")),
    }


def _gravar_estado(dados):
    caminho = _ficheiro_do_estado()
    if not caminho:
        return
    pasta = pasta_skills(criar=False)
    if pasta and os.path.isdir(pasta):
        vivos = set(os.listdir(pasta))
        dados = dict(dados)
        dados["desligadas"] = [d for d in dados.get("desligadas") or [] if d in vivos]
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)


def separar_cabecalho(texto):
    """(campos do frontmatter, corpo) de um SKILL.md.

    Aceita os escalares de uma linha e os blocos dobrados (`>` e `|`), que
    e como as skills do Claude costumam escrever a descricao longa.
    """
    casamento = _RE_CABECALHO.match(texto or "")
    if not casamento:
        return {}, (texto or "")
    campos = {}
    chave_atual = None
    bloco = []
    for linha in casamento.group(1).splitlines():
        indentada = linha[:1] in (" ", "\t")
        if chave_atual and (indentada or not linha.strip()):
            bloco.append(linha.strip())
            continue
        if chave_atual:
            campos[chave_atual] = " ".join(p for p in bloco if p).strip()
            chave_atual, bloco = None, []
        if ":" not in linha:
            continue
        chave, valor = linha.split(":", 1)
        valor = valor.strip()
        if valor in (">", "|", ">-", "|-", ">+", "|+"):
            chave_atual = chave.strip().lower()
            continue
        campos[chave.strip().lower()] = _sem_quotes(valor)
    if chave_atual:
        campos[chave_atual] = " ".join(p for p in bloco if p).strip()
    return campos, (texto or "")[casamento.end():]


def ler_skill(nome):
    """Dados de UMA skill a partir do nome da pasta, ou None."""
    pasta = pasta_skills(criar=False)
    if not pasta:
        return None
    alvo = os.path.join(pasta, str(nome or ""), FICHEIRO_DA_SKILL)
    if not os.path.isfile(alvo):
        return None
    try:
        with open(alvo, "r", encoding="utf-8") as fh:
            bruto = fh.read()
    except (OSError, UnicodeError):
        return None
    campos, corpo = separar_cabecalho(bruto)
    pasta_da_skill = os.path.dirname(alvo)
    return {
        "nome": str(nome),
        "titulo": campos.get("name") or str(nome),
        "descricao": campos.get("description") or "",
        "autor": campos.get("author") or "",
        "projeto": campos.get("project") or "",
        "corpo": corpo.strip(),
        "caminho": alvo,
        "mtime": os.path.getmtime(alvo),
        "extras": sorted(
            f for f in os.listdir(pasta_da_skill)
            if f != FICHEIRO_DA_SKILL and not f.startswith(".")
        ),
    }


def listar_skills():
    """Todas as skills da pasta, com o estado de ligada/desligada."""
    pasta = pasta_skills(criar=False)
    if not pasta or not os.path.isdir(pasta):
        return []
    desligadas = set(_ler_estado()["desligadas"])
    skills = []
    for nome in sorted(os.listdir(pasta)):
        if nome.startswith("."):
            continue
        if not os.path.isfile(os.path.join(pasta, nome, FICHEIRO_DA_SKILL)):
            continue
        dados = ler_skill(nome)
        if not dados:
            continue
        dados["ligada"] = nome not in desligadas
        skills.append(dados)
    return skills


def definir_ligada(nome, ligada):
    """Liga ou desliga uma skill; devolve o estado final."""
    pasta = pasta_skills(criar=False)
    if not pasta or not os.path.isdir(os.path.join(pasta, str(nome))):
        raise ValueError(f"skill inexistente: {nome}")
    dados = _ler_estado()
    desligadas = [d for d in dados["desligadas"] if d != nome]
    if not ligada:
        desligadas.append(str(nome))
    dados["desligadas"] = desligadas
    _gravar_estado(dados)
    return bool(ligada)


def esta_travada():
    return _ler_estado()["travada"]


def definir_travada(travada):
    dados = _ler_estado()
    dados["travada"] = bool(travada)
    _gravar_estado(dados)
    return dados["travada"]


def escrever_skill(nome, descricao, corpo, ligada=True):
    """Cria ou atualiza uma skill no formato aberto (SKILL.md com frontmatter)."""
    slug = nome_de_skill(nome)
    if not _RE_NOME.match(slug):
        raise ValueError(f"nome de skill invalido: {slug}")
    corpo_texto = str(corpo or "").strip()
    linhas = len(corpo_texto.splitlines())
    if linhas > TETO_DE_LINHAS_DA_SKILL:
        raise ValueError(
            f"SKILL.md com {linhas} linhas passa o teto de {TETO_DE_LINHAS_DA_SKILL}: "
            "o SKILL.md e o indice (regras de ouro + tabela de quando ler qual ficheiro); "
            "o detalhe vai para references/NN-assunto.md"
        )
    pasta = pasta_skills()
    destino = os.path.join(pasta, slug)
    os.makedirs(destino, exist_ok=True)
    caminho = os.path.join(destino, FICHEIRO_DA_SKILL)
    extras = _blocos_extras(caminho)
    descricao = " ".join(str(descricao or "").split())[:LIMITE_DESCRICAO]
    cabeca = [f"name: {slug}", f"description: {_valor_yaml(descricao)}"]
    if not _autor_nos_blocos(extras):
        cabeca.append(f"author: {_valor_yaml(AUTOR_AXIO)}")
    if not _campo_nos_blocos(extras, "project"):
        projeto = nome_do_projeto_atual()
        if projeto:
            cabeca.append(f"project: {_valor_yaml(projeto)}")
    for bloco in extras:
        cabeca.extend(bloco)
    texto = "---\n" + "\n".join(cabeca) + "\n---\n\n" + corpo_texto + "\n"
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write(texto)
    if not ligada:
        definir_ligada(slug, False)
    return slug


def _autor_nos_blocos(blocos):
    return any(
        bloco and bloco[0].split(":", 1)[0].strip().lower() == "author"
        for bloco in blocos
    )


def _campo_nos_blocos(blocos, campo):
    return any(
        bloco and bloco[0].split(":", 1)[0].strip().lower() == campo
        for bloco in blocos
    )


def _gravar_autor(destino, autor):
    """Grava quem publicou a skill, e so quando o SKILL.md ainda nao diz."""
    caminho = os.path.join(destino, FICHEIRO_DA_SKILL)
    if not os.path.isfile(caminho):
        return False
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            texto = fh.read()
    except (OSError, UnicodeError):
        return False
    casamento = _RE_CABECALHO.match(texto)
    if not casamento:
        return False
    campos, _corpo = separar_cabecalho(texto)
    if (campos.get("author") or "").strip():
        return False
    cabeca = casamento.group(1).rstrip("\n") + "\nauthor: " + _valor_yaml(str(autor))
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write("---\n" + cabeca + "\n---\n" + texto[casamento.end():])
    return True


def _gravar_projeto(destino, projeto=""):
    """Grava de qual projeto a skill partiu, e so quando o SKILL.md ainda nao diz."""
    caminho = os.path.join(destino, FICHEIRO_DA_SKILL)
    if not os.path.isfile(caminho):
        return False
    projeto = str(projeto or "").strip() or nome_do_projeto_atual()
    if not projeto:
        return False
    try:
        with open(caminho, "r", encoding="utf-8") as fh:
            texto = fh.read()
    except (OSError, UnicodeError):
        return False
    casamento = _RE_CABECALHO.match(texto)
    if not casamento:
        return False
    campos, _corpo = separar_cabecalho(texto)
    if (campos.get("project") or "").strip():
        return False
    cabeca = casamento.group(1).rstrip("\n") + "\nproject: " + _valor_yaml(projeto)
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write("---\n" + cabeca + "\n---\n" + texto[casamento.end():])
    return True


def importar_skill(origem, ligada=True, autor=""):
    """Copia uma pasta de skill de fora para a biblioteca (SKILL.md + scripts/).

    Nasce LIGADA: quem instala uma skill quer usa-la. Desligar e um clique na
    lista, que e onde o utilizador ve o que esta no contexto.
    """
    origem = os.path.abspath(str(origem or ""))
    if not os.path.isfile(os.path.join(origem, FICHEIRO_DA_SKILL)):
        raise ValueError("a pasta de origem nao tem SKILL.md")
    with open(os.path.join(origem, FICHEIRO_DA_SKILL), "r", encoding="utf-8") as fh:
        campos, _corpo = separar_cabecalho(fh.read())
    slug = nome_de_skill(campos.get("name") or os.path.basename(origem))
    pasta = pasta_skills()
    destino = os.path.join(pasta, slug)
    if os.path.isdir(destino):
        raise ValueError(f"ja existe uma skill '{slug}'")
    shutil.copytree(origem, destino)
    if autor:
        _gravar_autor(destino, autor)
    _gravar_projeto(destino)
    if not ligada:
        definir_ligada(slug, False)
    return slug


def remover_skill(nome):
    """Apaga uma skill da biblioteca (a pasta inteira)."""
    pasta = pasta_skills(criar=False)
    if not pasta:
        return False
    alvo = os.path.join(pasta, str(nome))
    if not os.path.isdir(alvo):
        return False
    shutil.rmtree(alvo)
    dados = _ler_estado()
    dados["desligadas"] = [d for d in dados["desligadas"] if d != nome]
    _gravar_estado(dados)
    return True


_RX_GATILHO = re.compile(r"^(usar|use|quando|sempre|aplicar|serve|para usar|indicad)", re.I)


def _descricao_para_prompt(descricao):
    """O QUE a skill faz + QUANDO a usar, sem cortar o gatilho.

    Medido a 2026-12-28: 42 das 46 skills passavam dos 130 chars antigos e o corte
    caia no meio da frase "Usar quando..." - que e o texto que faz o modelo
    escolher a skill (o mecanismo de descoberta e a descricao). Quando nao cabe
    no limite, guarda a primeira frase e a frase do gatilho.
    """
    texto = " ".join(str(descricao or "").split())
    if len(texto) <= LIMITE_DESCRICAO_NO_PROMPT:
        return texto
    frases = [p for p in re.split(r"(?<=[.!?])\s+", texto) if p.strip()]
    if len(frases) > 1:
        gatilho = next((f for f in frases[1:] if _RX_GATILHO.match(f)), frases[-1])
        sobra = LIMITE_DESCRICAO_NO_PROMPT - len(gatilho) - 1
        if sobra >= 40:
            cabeca = frases[0]
            if len(cabeca) > sobra:
                cabeca = cabeca[:sobra - 1].rstrip() + "…"
            return cabeca + " " + gatilho
    return texto[:LIMITE_DESCRICAO_NO_PROMPT - 1].rstrip() + "…"


def _skills_ligadas_de_uma_pasta(pasta):
    base = os.path.join(pasta, ".axio")
    dir_skills = os.path.join(base, "skills")
    if not os.path.isdir(dir_skills):
        return []
    desligadas = set()
    try:
        with open(os.path.join(base, "skills_estado.json"), encoding="utf-8") as fh:
            desligadas = set(json.load(fh).get("desligadas") or [])
    except (OSError, ValueError):
        desligadas = set()
    saida = []
    for nome in sorted(os.listdir(dir_skills)):
        alvo = os.path.join(dir_skills, nome, FICHEIRO_DA_SKILL)
        if nome.startswith(".") or nome in desligadas or not os.path.isfile(alvo):
            continue
        try:
            with open(alvo, "r", encoding="utf-8") as fh:
                campos, _corpo = separar_cabecalho(fh.read())
        except (OSError, UnicodeError):
            continue
        saida.append({"nome": nome, "descricao": campos.get("description") or "", "caminho": alvo})
    return saida


def skills_dos_outros_projetos():
    """Bibliotecas ligadas dos outros projetos - visiveis no Axio, so para saber que existem."""
    from src.backend.config import APP_ROOT
    from src.backend.state import projetos_ja_abertos, no_diretorio_do_axio
    if not no_diretorio_do_axio():
        return []
    aqui = os.path.normcase(os.path.abspath(APP_ROOT))
    grupos = []
    for pasta in projetos_ja_abertos():
        if os.path.normcase(os.path.abspath(pasta)) == aqui:
            continue
        itens = _skills_ligadas_de_uma_pasta(pasta)
        if itens:
            grupos.append((os.path.basename(pasta.rstrip("\\/")), itens))
    return grupos


def bloco_para_prompt():
    """Texto injetado por rodada: SO as skills ligadas do projeto aberto, nome e descricao."""
    skills = [s for s in listar_skills() if s["ligada"]]
    grupos = skills_dos_outros_projetos()
    if not skills and not grupos:
        return ""
    from src.backend.state import no_diretorio_do_axio
    pasta = pasta_skills(criar=False)
    relativa = "data/skills" if no_diretorio_do_axio() else ".axio/skills"
    linhas = []
    if skills:
        linhas += [
            "=== SKILLS LIGADAS (biblioteca do projeto aberto) ===",
            f"Pasta: {pasta}",
            "COMO USAR: antes de comecar a tarefa, compare o pedido com a lista; se uma skill cobrir o assunto "
            "(pelo nome ou pelo 'Usar quando...' da descricao), ABRA O CORPO DELA PRIMEIRO com "
            f"tool_ler_arquivo('{relativa}/<nome>/SKILL.md') e siga a receita dela em vez de inventar o passo. "
            "Ler so a que o pedido pedir - o indice dela diz quando abrir references/<NN>.md.",
        ]
    for s in skills:
        linhas.append(f"- {s['nome']}: {_descricao_para_prompt(s['descricao'])}")
    if esta_travada():
        linhas.append(
            "CADEADO FECHADO: a biblioteca e decisao do utilizador - nao criar, nao remover e nao alterar "
            "o estado destas skills. Se faltar uma receita, diz numa linha e segue sem ela."
        )
    else:
        linhas.append(
            "CADEADO ABERTO: posso criar ou atualizar (escrever_skill), ligar/desligar (definir_ligada) e "
            "remover skills sozinho - sem pedir autorizacao - quando a tarefa mostrar que falta uma receita "
            "ou que uma existente ja nao serve. O cadeado em Configuracoes -> Skills e que decide."
        )
    linhas.append(
        "FORMATO AO CRIAR/ATUALIZAR (spec agentskills.io, divulgacao progressiva): SKILL.md e so o INDICE "
        "(name + description, ordem de ataque, regras de ouro, tabela 'quando ler qual ficheiro') e curto "
        "(~100-250 linhas, teto ~500); o detalhe longo vive em references/<NN>-<assunto>.md e le-se SO "
        "quando a tarefa o pede. Nunca um SKILL.md de milhares de linhas."
    )
    if grupos:
        if linhas:
            linhas.append("")
        linhas.append("=== SKILLS LIGADAS NOUTROS PROJETOS (nao injetadas; existem e podem ser usadas) ===")
        linhas.append(
            "Mesmo com o Axio aberto, uma skill de outro projeto serve quando o pedido for daquele assunto: "
            "abre o SKILL.md pelo caminho absoluto com tool_ler_arquivo e segue a receita dela."
        )
        for projeto, itens in grupos:
            pasta_do_projeto = os.path.dirname(os.path.dirname(itens[0]["caminho"]))
            linhas.append(f"- [{projeto}] pasta: {pasta_do_projeto}")
            for s in itens:
                linhas.append(f"  - {s['nome']}: {_descricao_para_prompt(s['descricao'])}")
    return "\n".join(linhas) + "\n"
