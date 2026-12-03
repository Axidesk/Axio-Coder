"""Ferramenta do cofre de credenciais: ler, guardar, revelar e apagar entradas.

A regra de ouro vive aqui, nao no prompt: o que o agente recebe por omissao e a
versao MASCARADA. O valor em claro so sai quando ele o pede com 'revelar', e o
caminho preferido nem isso e - '{{cofre:<id>.<campo>}}' no texto de um gesto faz
o backend abrir o cofre na hora de escrever no ecra, e o segredo nunca entra no
contexto do modelo.
"""

import json
import re

from src.backend.services import cofre
from src.backend.tools.registry import register


@register(
    "tool_gerenciar_cofre",
    "Le e escreve o cofre de credenciais (data/cofre.json): identidade, cartoes, email, contas de site e chaves de API. Para usar um segredo SEM O VER, passe a referencia cofre (id e campo) no texto de operar_preview ou operar_janela e o backend troca pelo valor. Com acao='documentos' lista os documentos do titular (passaporte, ID, comprovativo) guardados no cofre, com o caminho para anexar. LEIA O MANUAL: tool_manual('tool_gerenciar_cofre').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "listar | escrever | revelar | remover | documentos",
            "enum": ["listar", "escrever", "revelar", "remover", "documentos"],
            "obrig": True,
        },
        "id": {
            "tipo": "STRING",
            "desc": "Identificador da entrada (ex: 'gmail', 'openai'). Em branco no 'escrever' gera-se a partir do titulo.",
            "padrao": "",
        },
        "titulo": {
            "tipo": "STRING",
            "desc": "Nome legivel da entrada (ex: 'Gmail pessoal').",
            "padrao": "",
        },
        "categoria": {
            "tipo": "STRING",
            "desc": "identidade | bancaria | pagamento | email | api | site | servidor",
            "enum": ["identidade", "bancaria", "pagamento", "email", "api", "site", "servidor"],
            "padrao": "",
        },
        "campos": {
            "tipo": "STRING",
            "desc": "Campos no formato 'nome=valor' (ou 'nome: valor'), um por linha, ou um objeto JSON. Ex: 'endereco=eu@gmail.com\\nsenha=segredo\\nservidor_imap=imap.gmail.com'. Use os nomes de campo da categoria.",
            "padrao": "",
        },
        "campo": {
            "tipo": "STRING",
            "desc": "Com acao='revelar', qual campo revelar. Em branco devolve a entrada inteira em claro.",
            "padrao": "",
        },
    },
)
def tool_gerenciar_cofre(acao, id="", titulo="", categoria="", campos="", campo=""):
    acao = (acao or "").strip().lower()
    if acao == "listar":
        return _listar_cofre()
    if acao == "escrever":
        return _escrever_no_cofre(id, titulo, categoria, campos)
    if acao == "revelar":
        return _revelar_do_cofre(id, campo)
    if acao == "remover":
        return _remover_do_cofre(id)
    if acao == "documentos":
        return _documentos_do_cofre()
    return f"ERRO: acao desconhecida '{acao}'. Use listar, escrever, revelar, remover ou documentos."


_NOME_DE_CAMPO = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\s*[:=]\s*(.*)$", re.S)


def _campos_do_texto(texto):
    """Le 'nome=valor', 'nome: valor' por linha, ou um objeto JSON.

    As tres formas existem porque a que falhava calada era a que destruia: um
    'campos' em JSON era descartado inteiro e as credenciais nunca chegavam ao
    cofre, sem um unico aviso. Linha sem 'nome='/'nome:' e continuacao do valor
    anterior, para as notas longas nao se perderem a meio.
    """
    limpo = (texto or "").strip()
    if not limpo:
        return {}
    if limpo.startswith("{"):
        try:
            dados = json.loads(limpo)
        except ValueError:
            return {}
        if not isinstance(dados, dict):
            return {}
        return {
            str(nome).strip().lower(): ("" if valor is None else str(valor)).strip()
            for nome, valor in dados.items()
            if str(nome).strip()
        }
    pedacos = limpo.split("\n") if "\n" in limpo else re.split(r";\s*(?=[A-Za-z][A-Za-z0-9_]*\s*[:=])", limpo)
    campos = {}
    atual = ""
    for pedaco in pedacos:
        linha = pedaco.strip()
        if not linha:
            continue
        achado = _NOME_DE_CAMPO.match(linha)
        if achado:
            atual = achado.group(1).strip().lower()
            campos[atual] = achado.group(2).strip()
        elif atual:
            campos[atual] = (campos[atual] + "\n" + linha).strip()
    return campos


def _campos_estranhos(entrada):
    esperados = (cofre.CATEGORIAS.get(entrada.get("categoria")) or {}).get("campos") or ()
    return [nome for nome in (entrada.get("campos") or {}) if nome not in esperados]


def _linhas_da_entrada(entrada):
    categoria = entrada.get("categoria")
    esperados = list((cofre.CATEGORIAS.get(categoria) or {}).get("campos") or ())
    campos = entrada.get("campos") or {}
    linhas = []
    for nome in dict.fromkeys(esperados + list(campos)):
        valor = campos.get(nome) or ""
        linhas.append(f"  {nome}: {cofre.mascarar(valor, detalhe=True) if (valor and cofre.e_sensivel(nome)) else (valor or '(vazio)')}")
    return "\n".join(linhas)


def _listar_cofre():
    entradas = cofre.listar(detalhe=True)
    if not entradas:
        return (
            "O cofre esta vazio. Guarde a primeira credencial com acao='escrever', por exemplo:\n"
            "  titulo='Gmail pessoal', categoria='email', campos='endereco=eu@gmail.com\\nsenha=...\\n"
            "servidor_imap=imap.gmail.com'"
        )
    partes = []
    for entrada in entradas:
        linhas = [f"[{entrada['id']}] {entrada['titulo']} ({entrada['categoria']})"]
        for nome, valor in (entrada.get("campos") or {}).items():
            linhas.append(f"  {nome}: {valor or '(vazio)'}")
        if entrada.get("faltando"):
            linhas.append(f"  FALTA definir: {', '.join(entrada['faltando'])}")
        partes.append("\n".join(linhas))
    return (
        "\n".join(partes)
        + "\n\nSensiveis vem mascarados de proposito. Para USAR um valor sem o ver, escreva "
        "'{{cofre:<id>.<campo>}}' no texto de tool_operar_preview(escrever) ou tool_operar_janela(escrever)."
    )


def _escrever_no_cofre(id, titulo, categoria, campos):
    id = (id or "").strip()
    existente = cofre.obter(id, revelar=True) if id else None
    if not existente and not (titulo or "").strip():
        return "ERRO: escrever exige 'titulo' (ex: 'Gmail') ou o 'id' de uma entrada que ja exista."
    titulo = (titulo or "").strip() or (existente or {}).get("titulo") or id
    categoria = (categoria or "").strip().lower() or (existente or {}).get("categoria") or "site"
    valores = _campos_do_texto(campos)
    if (campos or "").strip() and not valores:
        return (
            "ERRO: nao consegui ler nenhum campo de 'campos' e NADA foi gravado. "
            "Escreva um por linha no formato 'nome=valor' (ex: usuario=eu@gmail.com) ou um objeto JSON."
        )
    try:
        entrada = cofre.definir({
            "id": id or None,
            "titulo": titulo,
            "categoria": categoria,
            "campos": valores,
        })
    except ValueError as e:
        return f"ERRO: {e}"
    texto = (
        f"Guardado no cofre: [{entrada['id']}] {entrada['titulo']} ({entrada['categoria']}).\n"
        f"{_linhas_da_entrada(entrada)}\n"
        f"Para usar um destes valores sem o escrever aqui, referencie '{{{{cofre:{entrada['id']}.<campo>}}}}' no texto do gesto."
    )
    estranhos = _campos_estranhos(entrada)
    if estranhos:
        esperados = (cofre.CATEGORIAS.get(entrada["categoria"]) or {}).get("campos") or ()
        texto += (
            "\nATENCAO: estes nomes de campo nao pertencem a categoria e ficaram gravados como estao: "
            + ", ".join(estranhos)
            + ". Os nomes esperados sao: " + ", ".join(esperados)
            + " - com outro nome o valor fica no cofre mas a janela nao o mostra."
        )
    return texto


def _revelar_do_cofre(id, campo):
    if not id:
        return "ERRO: revelar exige 'id' (veja os identificadores com acao='listar')."
    campo = (campo or "").strip().lower()
    if campo:
        valor = cofre.obter(id, revelar=True, campo=campo)
        if valor is None:
            return f"ERRO: nao ha o campo '{campo}' em '{id}'."
        return f"{id}.{campo} = {valor}"
    entrada = cofre.obter(id, revelar=True)
    if entrada is None:
        return f"ERRO: nao ha entrada '{id}' no cofre."
    linhas = [f"[{entrada['id']}] {entrada['titulo']} ({entrada['categoria']})"]
    for nome, valor in (entrada.get("campos") or {}).items():
        linhas.append(f"  {nome}: {valor or '(vazio)'}")
    return "\n".join(linhas)


def _remover_do_cofre(id):
    if not id:
        return "ERRO: remover exige 'id'."
    if not cofre.remover(id):
        return f"ERRO: nao ha entrada '{id}' no cofre."
    return f"Entrada '{id}' removida do cofre."


def _tamanho_legivel(bytes_):
    numero = int(bytes_ or 0)
    if numero < 1024:
        return f"{numero} B"
    if numero < 1024 * 1024:
        return f"{round(numero / 1024)} KB"
    return f"{numero / (1024 * 1024):.1f} MB"


def _documentos_do_cofre():
    """Documentos do titular, com o caminho que se passa a anexar e o que conferir antes.

    O aviso de conferir o documento antes de o enviar nao e decoracao: um site
    pede 'comprovativo de morada' e o cofre pode ter tres ficheiros com esse
    aspecto. Enviar o errado a uma plataforma de pagamento atrasa a verificacao e
    as vezes fecha-a.
    """
    documentos = cofre.listar_documentos()
    if not documentos:
        return (
            "O cofre nao tem documentos guardados. O dono anexa-os em Configuracoes -> Cofre, "
            "na entrada de identidade. Sem documento nao se submete verificacao de identidade."
        )
    linhas = ["Documentos do titular guardados no cofre (caminho pronto a anexar):"]
    for item in documentos:
        linhas.append(
            f"  {item['nome']} ({_tamanho_legivel(item['bytes'])}, {item['modificado']})"
            f"\n    {item['caminho']}"
        )
    linhas.extend([
        "",
        "ANTES DE ANEXAR, OLHE PARA O DOCUMENTO: tool_ver_imagem no caminho acima (PDF com 'pagina=1')",
        "para confirmar que e o documento certo e que se le bem. Confirme tambem que o campo do site",
        "pede AQUELE documento (passaporte nao e cartao de cidadao; 'proof of address' e uma conta com",
        "morada, nao um documento de identidade). Anexe com tool_operar_preview(acao='ficheiro').",
        "NUNCA anexe documentos em sites duvidosos - so em plataformas conhecidas (Gumroad, Stripe,",
        "bancos, servicos publicos). Na duvida, pergunte ao dono antes de enviar.",
    ])
    return "\n".join(linhas)
