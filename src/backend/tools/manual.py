import os

from src.backend.tools.registry import register

PASTA_DOS_MANUAIS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "manuais")


def _slug(nome):
    return (nome or "").strip().replace("/", "_").replace("\\", "_")


def manuais_disponiveis():
    """Nomes dos manuais gravados, sem a extensao, em ordem alfabetica."""
    if not os.path.isdir(PASTA_DOS_MANUAIS):
        return []
    return sorted(
        os.path.splitext(arquivo)[0]
        for arquivo in os.listdir(PASTA_DOS_MANUAIS)
        if arquivo.lower().endswith(".md")
    )


def _com_e_sem_prefixo(nome):
    candidatos = [nome]
    if nome.startswith("tool_"):
        candidatos.append(nome[len("tool_"):])
    else:
        candidatos.append("tool_" + nome)
    return candidatos


def ler_manual(nome):
    """Texto de um manual, ou None quando nao existe."""
    for candidato in _com_e_sem_prefixo(_slug(nome)):
        caminho = os.path.join(PASTA_DOS_MANUAIS, candidato + ".md")
        if os.path.isfile(caminho):
            with open(caminho, encoding="utf-8") as arquivo:
                return arquivo.read()
    return None


@register(
    "tool_manual",
    "Le o manual (a receita longa) de uma ferramenta, fora do prompt. Use ANTES de chamar uma "
    "ferramenta que diz 'LEIA O MANUAL': sao as regras que evitam o erro silencioso. Sem 'nome', "
    "lista os manuais que existem.",
    {
        "nome": {
            "tipo": "STRING",
            "desc": "Nome da ferramenta (ex: 'tool_validar_monstro' ou 'validar_monstro'). Vazio lista os manuais.",
            "padrao": "",
        },
    },
)
def tool_manual(nome=""):
    disponiveis = manuais_disponiveis()
    if not _slug(nome):
        if not disponiveis:
            return "Nenhum manual gravado ainda em %s." % PASTA_DOS_MANUAIS
        return "Manuais disponiveis (%d):\n%s" % (
            len(disponiveis),
            "\n".join("  " + item for item in disponiveis),
        )
    texto = ler_manual(nome)
    if texto is not None:
        return texto
    if not disponiveis:
        return "Manual '%s' nao existe e nao ha nenhum gravado. A ferramenta continua a funcionar." % nome
    return "Manual '%s' nao existe. Disponiveis: %s.\nA ferramenta continua a funcionar sem ele." % (
        nome,
        ", ".join(disponiveis),
    )
