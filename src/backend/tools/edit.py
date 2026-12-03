"""Escrita de conteudo: substituir texto (uma ou todas as ocorrencias) e salvar.

Verbatim de tools/filesystem.py; importa-lo e o que regista as suas 3 tools de
gravacao, todas passando por `gravar_edicao_com_diff` - o unico ponto onde se
escreve um ficheiro (a cadeia de avisos/gates de escrita esta em tools/syntax_estrutural.py).
"""
import difflib
import glob
import os
import re

from src.backend.state import estado, emit_event, notificar_mudanca_arquivos
from src.backend.tools.registry import register
from src.backend.services.file_service import resolver_caminho, normalizar_unicode, normalizar_nfc, registrar_edicao, codificacao_do_ficheiro
from src.backend.services.diff import gerar_diff
from src.backend.services.materiais import aviso_de_destino
from src.backend.tools.syntax import validar_arquivo_apos_edicao
from src.backend.tools.syntax_estrutural import aviso_estrutural_pos_edicao, aviso_import_local, bloquear_import_local
from src.backend.services import indice_simbolos


def _ler_para_edicao(caminho_relativo, rotulo):
    if estado.get("bloquear_edicao"):
        return None, "BLOQUEADO (FASE 1): Você está em modo semi-automático e ainda não recebeu aprovação para editar. Apresente seu plano e pergunte ao usuário se pode aplicar. Após a aprovação, chame 'tool_aprovar_plano' para destravar a edição."
    emit_event("executing", function=f"{rotulo}: {caminho_relativo}")
    caminho_absoluto, erro_caminho = resolver_caminho(caminho_relativo, permitir_extra=False, permitir_escrita=True)
    if erro_caminho:
        return None, erro_caminho
    if not os.path.exists(caminho_absoluto):
        return None, f"ERRO: O arquivo '{caminho_relativo}' não existe."
    try:
        with open(caminho_absoluto, 'r', encoding=codificacao_do_ficheiro(caminho_absoluto)) as f:
            conteudo = f.read()
    except Exception as e:
        return None, f"ERRO: {str(e)}"
    return (caminho_absoluto, conteudo, normalizar_nfc(conteudo)), None


def _base_de_trabalho(conteudo_fiel, ancoras):
    """Escolhe o texto sobre o qual a substituicao e feita e GRAVADA.

    O ficheiro fiel (so NFC) e a base normal. O texto com escapes desfeitos so
    entra quando uma ancora casa la e nao aqui - e nesse caso o ficheiro tinha
    mesmo os acentos escapados e e isso que se quer casar. Sem esta escolha, um
    ficheiro com a sequencia literal \\uXXXX noutro sitio (regex, JSON) era
    reescrito inteiro com os escapes convertidos em caracteres."""
    if '\\u' not in conteudo_fiel and '\\U' not in conteudo_fiel:
        return conteudo_fiel
    desescapado = normalizar_unicode(conteudo_fiel)
    if desescapado == conteudo_fiel:
        return conteudo_fiel
    for ancora in ancoras:
        if ancora and ancora in desescapado and ancora not in conteudo_fiel:
            return desescapado
    return conteudo_fiel


def _preparar_substituicao(caminho_relativo, rotulo, texto_antigo, texto_novo):
    """Valida o caminho, le o arquivo alvo e normaliza os textos (NFC).

    Devolve ((caminho_absoluto, conteudo, conteudo_nfc, texto_antigo_nfc,
    texto_novo_nfc, ocorrencias), erro). Quando `erro` nao for None, o chamador
    deve devolve-lo imediatamente.
    """
    dados, erro = _ler_para_edicao(caminho_relativo, rotulo)
    if erro:
        return None, erro
    caminho_absoluto, conteudo, conteudo_nfc = dados
    texto_antigo_nfc = normalizar_unicode(texto_antigo)
    texto_novo_nfc = normalizar_unicode(texto_novo)
    if texto_antigo_nfc == texto_novo_nfc:
        return None, (f"ERRO: o 'texto_novo' e igual ao 'texto_antigo' em '{caminho_relativo}': "
                      "nao ha nada a mudar. Nada foi gravado.")
    conteudo_nfc = _base_de_trabalho(conteudo_nfc, (texto_antigo_nfc,))
    return (caminho_absoluto, conteudo, conteudo_nfc, texto_antigo_nfc, texto_novo_nfc, conteudo_nfc.count(texto_antigo_nfc)), None


def _diagnostico_ancora(conteudo, texto_antigo):
    """Aponta onde a ancora diverge do ficheiro, para nao se adivinhar espacos."""
    linhas_arquivo = conteudo.split("\n")
    busca = texto_antigo.split("\n")
    primeira = next((l for l in busca if l.strip()), None)
    if primeira is None:
        return " O trecho antigo nao tem nenhuma linha com conteudo."
    for i, linha in enumerate(linhas_arquivo):
        if linha.strip() != primeira.strip():
            continue
        if linha != primeira:
            return (f" A linha {i + 1} tem esse texto mas difere em espacos: "
                    f"{_diferenca_de_espacos(linha, primeira)}. "
                    f"ficheiro={linha!r} vs ancora={primeira!r}.")
        for j, alvo in enumerate(busca):
            if i + j >= len(linhas_arquivo):
                return f" O trecho comeca a casar na linha {i + 1} mas acaba antes do fim do ficheiro."
            if linhas_arquivo[i + j] != alvo:
                return (f" O trecho comeca a casar na linha {i + 1} e diverge na linha {i + j + 1}: "
                        f"ficheiro={linhas_arquivo[i + j]!r} vs ancora={alvo!r}.")
        return (f" O trecho aparece inteiro a partir da linha {i + 1} - se a busca nao casou, "
                "ha diferenca de caracteres invisivel (reporte isto).")
    return (f" Nenhuma linha do ficheiro e igual a primeira linha da ancora "
            f"({primeira.strip()[:70]!r}).") + _linha_mais_parecida(linhas_arquivo, primeira)


def _linha_mais_parecida(linhas, procurada):
    """Aponta a linha mais parecida com a ancora, para o texto nao se procurar as cegas."""
    alvo = procurada.strip()
    for i, linha in enumerate(linhas):
        if alvo and alvo in linha.strip():
            inteira = linha.strip()
            if len(inteira) <= 300:
                return (f" Esse texto existe na linha {i + 1}, mas como PEDACO dela: a ancora tem de "
                        f"ser a linha INTEIRA - use {inteira!r}.")
            return (f" Esse texto existe na linha {i + 1}, mas como PEDACO dela: a ancora tem de ser "
                    f"a linha INTEIRA, que tem {len(inteira)} caracteres - leia-a no ficheiro com "
                    f"tool_ler_trecho_arquivo (linha {i + 1}) e use-a verbatim, sem cortar.")
    melhor, indice = 0.0, -1
    for i, linha in enumerate(linhas):
        if not linha.strip():
            continue
        razao = difflib.SequenceMatcher(None, alvo, linha.strip()).ratio()
        if razao > melhor:
            melhor, indice = razao, i
    if indice >= 0 and melhor >= 0.6:
        return (f" A linha mais parecida e a {indice + 1} ({melhor:.0%} de semelhanca): "
                f"{linhas[indice].strip()[:140]!r}.")
    return " Nao ha nenhuma linha parecida com a ancora neste ficheiro - confirme o FICHEIRO."


def _linhas_da_ancora(conteudo, antigo):
    """Numeros (1 a contar do inicio) das linhas onde a ancora casa, ignorando espacos no fim."""
    linhas = conteudo.split("\n")
    linhas_ancora = [linha.rstrip() for linha in antigo.split("\n")]
    if not any(linhas_ancora):
        return []
    achadas = []
    for i in range(len(linhas) - len(linhas_ancora) + 1):
        if all(linhas[i + j].rstrip() == linhas_ancora[j] for j in range(len(linhas_ancora))):
            achadas.append(i + 1)
    return achadas

def _onde_estao(conteudo, antigo):
    """As linhas de cada ocorrencia da ancora - a ancora ambigua deixa de ser um misterio."""
    achadas = _linhas_da_ancora(conteudo, antigo)
    if not achadas:
        return ""
    return (" Estao nas linhas " + ", ".join(str(n) for n in achadas[:12])
            + (" (e mais)" if len(achadas) > 12 else "") + ".")

def _linhas_vizinhas(conteudo, antigo):
    """O ficheiro a volta da linha mais parecida com a ancora: e a ancora que erra, nao o caminho."""
    linhas = conteudo.split("\n")
    procurada = (antigo.split("\n")[0] if antigo else "").strip()
    if not procurada:
        return ""
    melhor, indice = 0.0, -1
    for i, linha in enumerate(linhas):
        ponto = difflib.SequenceMatcher(None, linha.strip(), procurada).ratio()
        if ponto > melhor:
            melhor, indice = ponto, i
    if indice < 0 or melhor < 0.35:
        return ""
    inicio = max(0, indice - 2)
    fim = min(len(linhas), indice + 3)
    corpo = "\n".join(f"  {n + 1}: {linhas[n]}" for n in range(inicio, fim))
    return f"\nO ficheiro por volta da linha {indice + 1} (a mais parecida com a ancora):\n{corpo}"

def _quantos_prontos(prontos):
    """Diz que os blocos anteriores ja tinham casado - sem isto o trabalho era recalculado a mao."""
    if not prontos:
        return ""
    return (f" Os {prontos} bloco(s) anteriores deste ficheiro JA tinham casado - corrija so o que "
            "falta e repita o lote inteiro (nada foi gravado).")

def _intervalo_tolerando_espacos(conteudo, antigo):
    """O intervalo onde a ancora casa ignorando espacos no fim das linhas.

    O codigo legado (servidores de OT, datapacks, HTML e CSS antigos) tem espacos
    a mais no fim das linhas: quem escreve a ancora a partir do que le no ficheiro
    nao os ve, e a substituicao falha por causa deles. Devolve (inicio, fim) so
    quando ha UMA correspondencia - com mais do que uma, a ancora e ambigua e o
    erro normal (com o diagnostico) e que deve sair.
    """
    linhas_ancora = [linha.rstrip() for linha in antigo.split("\n")]
    if not any(linhas_ancora):
        return None
    linhas = conteudo.split("\n")
    if len(linhas_ancora) > len(linhas):
        return None
    inicio_de = []
    posicao = 0
    for linha in linhas:
        inicio_de.append(posicao)
        posicao += len(linha) + 1
    achado = None
    for i in range(len(linhas) - len(linhas_ancora) + 1):
        if any(linhas[i + j].rstrip() != linhas_ancora[j] for j in range(len(linhas_ancora))):
            continue
        if achado is not None:
            return None
        ultima = i + len(linhas_ancora) - 1
        achado = (inicio_de[i], inicio_de[ultima] + len(linhas[ultima]))
    return achado


def _diferenca_de_espacos(no_ficheiro, na_ancora):
    """Onde estao os espacos que fazem duas linhas iguais divergirem, dito em palavras."""
    partes = []
    fim_ficheiro = len(no_ficheiro) - len(no_ficheiro.rstrip())
    fim_ancora = len(na_ancora) - len(na_ancora.rstrip())
    if fim_ficheiro > fim_ancora:
        partes.append(f"o FICHEIRO tem {fim_ficheiro - fim_ancora} espaco(s) no FIM da linha a mais - "
                      "inclua-os no fim da ancora")
    elif fim_ancora > fim_ficheiro:
        partes.append(f"a ANCORA tem {fim_ancora - fim_ficheiro} espaco(s) no FIM que o ficheiro nao tem - "
                      "tire-os")
    inicio_ficheiro = len(no_ficheiro) - len(no_ficheiro.lstrip())
    inicio_ancora = len(na_ancora) - len(na_ancora.lstrip())
    if inicio_ficheiro != inicio_ancora:
        partes.append(f"indentacao: o ficheiro comeca com {inicio_ficheiro} espaco(s) e a ancora com "
                      f"{inicio_ancora}")
    if not partes:
        partes.append("a diferenca nao e espaco comum (tabulacao ou caracter invisivel) - leia a linha com "
                      "tool_ler_trecho_arquivo e copie-a verbatim")
    return "; ".join(partes)


def gravar_edicao_com_diff(caminho_relativo, caminho_absoluto, conteudo, novo_conteudo, action_name):
    """Grava o novo conteudo, registra no undo e emite o diff para a UI.

    Devolve os avisos pos-edicao (sintaxe, checklist estrutural e import local).
    Levanta ValueError quando a trava de import local barra a escrita: nesse caso
    nada e gravado e nada entra na pilha de undo.
    """
    bloqueio = bloquear_import_local(caminho_relativo, conteudo, novo_conteudo)
    if bloqueio:
        raise ValueError(bloqueio)
    codificacao = codificacao_do_ficheiro(caminho_absoluto)
    try:
        novo_conteudo.encode(codificacao)
    except UnicodeEncodeError:
        raise ValueError(f"ERRO: '{caminho_relativo}' esta gravado em {codificacao} e o texto novo tem "
                         f"caracteres que essa codificacao nao representa. Nada foi gravado.")
    registrar_edicao(caminho_absoluto, conteudo, novo_conteudo)
    with open(caminho_absoluto, 'w', encoding=codificacao) as f:
        f.write(novo_conteudo)
    diff = gerar_diff(conteudo, novo_conteudo)
    emit_event("action_diff", actionName=action_name, diff=diff)
    notificar_mudanca_arquivos()
    relato = (validar_arquivo_apos_edicao(caminho_relativo, caminho_absoluto, conteudo)
              + aviso_estrutural_pos_edicao(caminho_relativo, conteudo, novo_conteudo, caminho_absoluto)
              + aviso_import_local(caminho_relativo, conteudo, novo_conteudo))
    indice_simbolos.atualizar_ficheiro(caminho_absoluto)
    return relato


_PARAMS_SUBSTITUICAO = {
    'caminho_relativo': {"tipo": "STRING", "obrig": True, "padrao": ""},
    'texto_antigo': {"tipo": "STRING", "obrig": True, "padrao": ""},
    'texto_novo': {"tipo": "STRING", "obrig": True, "padrao": ""},
}


@register(
    "tool_substituir_texto",
    'Substitui texto (compara com normalização Unicode NFC — acentos compostos e decompostos casam automaticamente). NUNCA substitua caractere acentuado isolado; use âncoras longas e únicas.',
    _PARAMS_SUBSTITUICAO,
    disponivel="edicao",
)
def tool_substituir_texto(caminho_relativo: str, texto_antigo: str, texto_novo: str):
    dados, erro = _preparar_substituicao(caminho_relativo, "Substituindo texto", texto_antigo, texto_novo)
    if erro:
        return erro
    caminho_absoluto, conteudo, conteudo_nfc, texto_antigo_nfc, texto_novo_nfc, ocorrencias = dados
    try:
        if ocorrencias == 0:
            intervalo = _intervalo_tolerando_espacos(conteudo_nfc, texto_antigo_nfc)
            if intervalo is None:
                return ("ERRO: O 'texto_antigo' não foi encontrado."
                        + _diagnostico_ancora(conteudo_nfc, texto_antigo_nfc)
                        + _linhas_vizinhas(conteudo_nfc, texto_antigo_nfc))
            novo_conteudo = conteudo_nfc[:intervalo[0]] + texto_novo_nfc + conteudo_nfc[intervalo[1]:]
            aviso = gravar_edicao_com_diff(caminho_relativo, caminho_absoluto, conteudo, novo_conteudo, f"Modificado: {caminho_relativo}")
            return (f"SUCESSO: Trecho substituído em '{caminho_relativo}' "
                    f"(a âncora casou ignorando espaços no fim das linhas).{aviso}")
        elif ocorrencias > 1:
            return (f"ERRO: O 'texto_antigo' ocorre {ocorrencias} vezes no arquivo. A âncora é ambígua. "
                    "Forneça um trecho maior ou mais específico para garantir que apenas o local correto seja alterado."
                    + _onde_estao(conteudo_nfc, texto_antigo_nfc))
        
        novo_conteudo = conteudo_nfc.replace(texto_antigo_nfc, texto_novo_nfc, 1)
        aviso = gravar_edicao_com_diff(caminho_relativo, caminho_absoluto, conteudo, novo_conteudo, f"Modificado: {caminho_relativo}")
        return f"SUCESSO: Trecho substituído em '{caminho_relativo}'.{aviso}"
    except Exception as e: return f"ERRO: {str(e)}"


_MARCA_ANTIGO = "<<<<<<< ANTIGO"
_MARCA_SEPARADOR = "======="
_MARCA_NOVO = ">>>>>>> NOVO"
_MARCA_ESCOPO = "@"
_ESCOPO_DE_TODOS = ("*", "todos", "all", "-")


def _dividir_lote(texto):
    """Corta o texto em blocos (escopo, antigo, novo) pelas marcas, sem tocar no codigo la dentro."""
    itens = []
    antigo = novo = None
    escopo = None
    for linha in normalizar_unicode(texto).split("\n"):
        marca = linha.strip()
        if marca == _MARCA_ANTIGO:
            if antigo is not None:
                return None, f"ERRO: o bloco {len(itens) + 1} nao foi fechado com '>>>>>>> NOVO'."
            antigo = []
        elif antigo is None:
            if not marca:
                continue
            if marca.startswith(_MARCA_ESCOPO):
                escrito = marca[len(_MARCA_ESCOPO):].strip()
                if escrito in _ESCOPO_DE_TODOS:
                    escopo = None
                elif escrito:
                    escopo = escrito
                else:
                    return None, (f"ERRO: a linha '@' do bloco {len(itens) + 1} nao diz o ficheiro "
                                  "- escreva '@ <caminho>', '@ *' para voltar a valer em todos os "
                                  "arquivos, ou tire a linha.")
            elif marca:
                return None, (f"ERRO: texto fora de um bloco: '{marca[:60]}'. Cada alteracao comeca com a linha "
                              f"'{_MARCA_ANTIGO}' ou com '@ <caminho>'.")
        elif marca == _MARCA_SEPARADOR:
            if novo is not None:
                return None, f"ERRO: o bloco {len(itens) + 1} tem dois separadores '======='."
            novo = []
        elif marca == _MARCA_NOVO:
            if novo is None:
                return None, (f"ERRO: o bloco {len(itens) + 1} fechou sem o separador '======='. "
                              "Para APAGAR o trecho antigo, escreva na mesma a linha '=======' e deixe o lado novo vazio.")
            itens.append((escopo, "\n".join(antigo), "\n".join(novo)))
            antigo = novo = None
        else:
            (antigo if novo is None else novo).append(linha)
    if antigo is not None:
        return None, f"ERRO: o ultimo bloco ({len(itens) + 1}) nao foi fechado com '>>>>>>> NOVO'."
    if not itens:
        return None, "ERRO: nenhum bloco encontrado."
    return itens, None


def _aplicar_lote(conteudo_nfc, itens, caminho=None):
    """Aplica por ordem os blocos que tocam este ficheiro; se um falhar, nada e gravado.

    Devolve (conteudo_novo, erro, quantos_blocos). Com caminho=None todos os
    blocos contam; com caminho, os blocos com escopo de outro ficheiro sao saltados.
    """
    atual = conteudo_nfc
    usados = 0
    for indice, (escopo, antigo, novo) in enumerate(itens, 1):
        if escopo is not None and not _mesmo_caminho(escopo, caminho):
            continue
        usados += 1
        antigo = normalizar_unicode(antigo)
        novo = normalizar_unicode(novo)
        if not antigo:
            return None, (f"ERRO: o bloco {indice} tem o trecho antigo vazio."
                          + _quantos_prontos(usados - 1)), usados
        ocorrencias = atual.count(antigo)
        if ocorrencias > 1:
            return None, (f"ERRO: o trecho do bloco {indice} ocorre {ocorrencias} vezes no ficheiro "
                          "(ancora ambigua) - nada foi gravado."
                          + _onde_estao(atual, antigo) + _quantos_prontos(usados - 1)), usados
        if ocorrencias == 1:
            atual = atual.replace(antigo, novo, 1)
            continue
        intervalo = _intervalo_tolerando_espacos(atual, antigo)
        if intervalo is None:
            return None, (f"ERRO: o trecho do bloco {indice} nao foi encontrado (nada foi gravado)."
                          + _diagnostico_ancora(atual, antigo)
                          + _linhas_vizinhas(atual, antigo)
                          + _quantos_prontos(usados - 1)), usados
        atual = atual[:intervalo[0]] + novo + atual[intervalo[1]:]
    if not usados:
        return conteudo_nfc, None, 0
    if atual == conteudo_nfc:
        return None, "ERRO: as substituicoes deixariam o ficheiro igual - nada foi gravado.", usados
    return atual, None, usados


def _chave_caminho(caminho):
    return normalizar_unicode(caminho).strip().replace("\\", "/").strip("/").lower()


def _mesmo_caminho(um, outro):
    if not um or not outro:
        return False
    return _chave_caminho(um) == _chave_caminho(outro)


def _validar_escopos(itens, caminhos):
    """Recusa um bloco que aponte para ficheiro fora da lista (apanha o caminho mal escrito)."""
    chaves = {_chave_caminho(c) for c in caminhos}
    for indice, (escopo, _, _) in enumerate(itens, 1):
        if escopo is not None and _chave_caminho(escopo) not in chaves:
            return (f"ERRO: o bloco {indice} aponta para '{escopo}', que nao esta na lista de ficheiros. "
                    f"A lista tem {len(caminhos)}: {' | '.join(caminhos)}. Nada foi gravado.")
    return None


def _resumir_motivo(motivo):
    texto = " ".join(str(motivo).split())
    return texto if len(texto) <= 220 else texto[:217] + "..."


def _lote_num_ficheiro(caminho, itens):
    dados, erro = _ler_para_edicao(caminho, "Substituindo em lote")
    if erro:
        return erro
    caminho_absoluto, conteudo, conteudo_nfc = dados
    conteudo_nfc = _base_de_trabalho(conteudo_nfc, tuple(normalizar_unicode(a) for _, a, _ in itens))
    novo_conteudo, erro, usados = _aplicar_lote(conteudo_nfc, itens, caminho)
    if erro:
        return erro
    if not usados:
        return f"ERRO: nenhum bloco se aplica a '{caminho}'. Nada foi gravado."
    try:
        aviso = gravar_edicao_com_diff(caminho, caminho_absoluto, conteudo, novo_conteudo, f"Modificado em lote: {caminho}")
        return f"SUCESSO: {usados} substituicoes em '{caminho}'.{aviso}"
    except Exception as e:
        return f"ERRO: {str(e)}"


def _lote_em_varios(caminhos, itens):
    """Corre cada ficheiro por si: o que falha num fica intacto e nao trava os outros."""
    feitos, falhas, vazios = [], [], []
    for caminho in caminhos:
        chave = _chave_caminho(caminho)
        if not any(escopo is None or _chave_caminho(escopo) == chave for escopo, _, _ in itens):
            vazios.append(caminho)
            continue
        dados, erro = _ler_para_edicao(caminho, "Substituindo em lote")
        if erro:
            falhas.append((caminho, erro))
            continue
        caminho_absoluto, conteudo, conteudo_nfc = dados
        conteudo_nfc = _base_de_trabalho(conteudo_nfc, tuple(normalizar_unicode(a) for _, a, _ in itens))
        novo_conteudo, erro, usados = _aplicar_lote(conteudo_nfc, itens, caminho)
        if erro:
            falhas.append((caminho, erro))
            continue
        try:
            gravar_edicao_com_diff(caminho, caminho_absoluto, conteudo, novo_conteudo, f"Modificado em lote: {caminho}")
            feitos.append((caminho, usados))
        except Exception as e:
            falhas.append((caminho, f"ERRO: {str(e)}"))
    linhas = [f"LOTE: {len(feitos)} de {len(caminhos)} arquivos alterados, {len(falhas) + len(vazios)} sem alteracao."]
    for caminho, quantos in feitos:
        linhas.append(f"  ok: {caminho} ({quantos} bloco(s))")
    for caminho, motivo in falhas:
        linhas.append(f"  falhou: {caminho} -> {_resumir_motivo(motivo)}")
    for caminho in vazios:
        linhas.append(f"  sem bloco: {caminho}")
    return "\n".join(linhas)


_PARAMS_LOTE = {
    'caminho_relativo': {"tipo": "STRING", "obrig": True, "padrao": ""},
    'substituicoes': {"tipo": "STRING", "obrig": True, "padrao": ""},
}


@register(
    "tool_substituir_lote",
    "Aplica VARIAS substituicoes numa so gravacao (um diff e um passo de desfazer por arquivo). Cada bloco: linha <<<<<<< ANTIGO, o trecho exato, =======, o novo, >>>>>>> NOVO. Se um bloco falhar, NADA e gravado nesse arquivo. LEIA O MANUAL: tool_manual('tool_substituir_lote').",
    _PARAMS_LOTE,
    disponivel="edicao",
)
def tool_substituir_lote(caminho_relativo: str, substituicoes: str):
    itens, erro = _dividir_lote(substituicoes)
    if erro:
        return erro
    caminhos = [
        linha.strip().lstrip(_MARCA_ESCOPO).strip()
        for linha in normalizar_unicode(caminho_relativo).splitlines()
        if linha.strip()
    ]
    if not caminhos:
        return "ERRO: nenhum arquivo indicado."
    erro = _validar_escopos(itens, caminhos)
    if erro:
        return erro
    if len(caminhos) == 1:
        return _lote_num_ficheiro(caminhos[0], itens)
    return _lote_em_varios(caminhos, itens)


_PARAMS_REGEX = {
    'caminho_relativo': {"tipo": "STRING", "obrig": True, "padrao": ""},
    'padrao': {"tipo": "STRING", "obrig": True, "padrao": ""},
    'substituicao': {"tipo": "STRING", "obrig": True, "padrao": ""},
    'filtro': {"tipo": "STRING", "obrig": False, "padrao": "*.xml"},
}


def _ficheiros_do_padrao(caminho_relativo, filtro):
    """Arquivos indicados a mao ou, para uma pasta, os que casam o filtro (recursivo)."""
    padrao_do_filtro = (filtro or "*.xml").strip() or "*.xml"
    raiz = estado.get("pasta_raiz") or os.getcwd()
    encontrados = []
    for linha in normalizar_unicode(caminho_relativo).splitlines():
        linha = linha.strip()
        if not linha:
            continue
        absoluto, erro = resolver_caminho(linha, permitir_extra=False, permitir_escrita=True)
        if erro or not absoluto:
            continue
        if os.path.isfile(absoluto):
            encontrados.append(linha)
            continue
        if not os.path.isdir(absoluto):
            continue
        for achado in sorted(glob.glob(os.path.join(absoluto, "**", padrao_do_filtro), recursive=True)):
            if os.path.isfile(achado):
                encontrados.append(os.path.relpath(achado, raiz).replace("\\", "/"))
    vistos, unicos = set(), []
    for caminho in encontrados:
        chave = _chave_caminho(caminho)
        if chave in vistos:
            continue
        vistos.add(chave)
        unicos.append(caminho)
    return unicos


def _definicoes_de_topo(texto):
    """Quantas definicoes de ferramenta (@register / def tool_) o texto tem.

    Compara-se o NUMERO, nao a posicao: uma substituicao que engole blocos entre
    duas ancoras distantes continua a ser sintaxe valida e deixa o registo com um
    nome a apontar para a funcao errada - foi assim que o edit.py perdeu o
    tool_substituir_regex e o tool_salvar_arquivo numa rodada so.
    """
    return len(re.findall(r"(?m)^\s*(?:@register\(|def tool_)", texto))


@register(
    "tool_substituir_regex",
    "Aplica expressao regular a um arquivo, a uma lista ou a uma pasta (filtro '*.xml'), com grupos e retro-referencia; passa pelo caminho normal de gravacao (diff, undo, sintaxe). LEIA O MANUAL: tool_manual('tool_substituir_regex').",
    _PARAMS_REGEX,
    disponivel="edicao",
)
def tool_substituir_regex(caminho_relativo: str, padrao: str, substituicao: str, filtro: str = "*.xml"):
    try:
        expressao = re.compile(padrao)
    except re.error as erro:
        return f"ERRO: a expressao regular nao compila: {erro}"
    ficheiros = _ficheiros_do_padrao(caminho_relativo, filtro)
    if not ficheiros:
        return (f"ERRO: nenhum arquivo encontrado em '{caminho_relativo}'"
                f" com o filtro '{filtro or '*.xml'}'.")
    feitos, iguais, falhas, perdidos = [], [], [], []
    for caminho in ficheiros:
        dados, erro = _ler_para_edicao(caminho, "Substituindo por expressao")
        if erro:
            falhas.append((caminho, _resumir_motivo(erro)))
            continue
        caminho_absoluto, conteudo, conteudo_nfc = dados
        novo, quantos = expressao.subn(substituicao, conteudo_nfc)
        if not quantos:
            continue
        if novo == conteudo_nfc:
            iguais.append((caminho, quantos))
            continue
        removidas = _definicoes_de_topo(conteudo_nfc) - _definicoes_de_topo(novo)
        if removidas > 0:
            perdidos.append((caminho, removidas))
        try:
            gravar_edicao_com_diff(caminho, caminho_absoluto, conteudo, novo,
                                   f"Modificado em lote: {caminho}")
            feitos.append((caminho, quantos))
        except Exception as erro_gravacao:
            falhas.append((caminho, _resumir_motivo(erro_gravacao)))
    linhas = [f"REGEX: {len(feitos)} de {len(ficheiros)} arquivos alterados."]
    if perdidos:
        linhas.append("ATENCAO: a substituicao apagou definicoes de topo (def/@register) - "
                      "confira o diff antes de seguir:")
        for caminho, quantas in perdidos:
            linhas.append(f"  PERDEU {quantas} definicao(oes) em {caminho}")
    for caminho, quantos in feitos:
        linhas.append(f"  ok: {caminho} ({quantos} substituicao(oes))")
    for caminho, quantos in iguais:
        linhas.append(f"  igual: {caminho} ({quantos} casaram, o texto ficava o mesmo)")
    for caminho, motivo in falhas:
        linhas.append(f"  falhou {caminho} -> {motivo}")
    return "\n".join(linhas)


_EXT_CODIGO = (".py", ".js", ".ts", ".jsx", ".tsx", ".mjs", ".cjs", ".vue", ".svelte",
               ".html", ".css", ".scss", ".json", ".toml", ".yaml", ".yml", ".rs", ".go",
               ".java", ".c", ".cpp", ".cc", ".h", ".hpp", ".cs", ".php", ".rb", ".swift",
               ".kt", ".lua", ".sql", ".sh", ".ps1", ".bat", ".cmake", ".qml")


def _eh_projeto_novo():
    raiz = estado.get("pasta_raiz", "")
    if not raiz or not os.path.isdir(raiz):
        return False
    src = os.path.join(raiz, "src")
    if os.path.isdir(src):
        if os.path.isdir(os.path.join(src, "backend")) or os.path.isdir(os.path.join(src, "frontend")):
            return False
    ignorados = {".axio", ".git", "__pycache__", "node_modules", ".venv", "venv"}
    dirs_codigo = {"src", "app", "backend", "frontend", "lib", "packages"}
    try:
        itens = os.listdir(raiz)
    except OSError:
        return False
    for item in itens:
        if item in ignorados or item.startswith("."):
            continue
        caminho = os.path.join(raiz, item)
        if os.path.isdir(caminho) and item.lower() in dirs_codigo:
            return False
        if os.path.isfile(caminho) and item.lower().endswith(_EXT_CODIGO):
            return False
    return True


def _precisa_planejar(caminho_relativo):
    return str(caminho_relativo or "").lower().endswith(_EXT_CODIGO)


@register(
    "tool_salvar_arquivo",
    "Salva (cria ou sobrescreve) um arquivo do projeto com o conteudo dado: mostra o diff, entra no desfazer e valida a sintaxe. Para alterar so um trecho de um arquivo existente, use tool_substituir_texto ou tool_substituir_lote.",
    {
        'caminho_relativo': {"tipo": "STRING", "obrig": True, "padrao": ""},
        'conteudo': {"tipo": "STRING", "obrig": True, "padrao": ""},
    },
    disponivel="edicao",
)
def tool_salvar_arquivo(caminho_relativo: str, conteudo: str):
    if estado.get("bloquear_edicao"):
        return "BLOQUEADO (FASE 1): Você está em modo semi-automático e ainda não recebeu aprovação para editar. Apresente seu plano e pergunte ao usuário se pode aplicar. Após a aprovação, chame 'tool_aprovar_plano' para destravar a edição."
    
    caminho_absoluto, erro_caminho = resolver_caminho(caminho_relativo, permitir_extra=False, permitir_escrita=True)
    if not erro_caminho and not os.path.exists(caminho_absoluto):
        if not estado.get("projeto_planejado") and _eh_projeto_novo() and _precisa_planejar(caminho_relativo):
            return (
                "⚠️ TRAVA DE SEGURANÇA DO SISTEMA: Acesso negado.\n"
                "Você tentou criar um arquivo de CÓDIGO num projeto NOVO sem concluir as etapas obrigatórias de preparação. "
                "Esta ação foi BLOQUEADA pelo backend.\n\n"
                "Documentos (.md, .txt, .csv, .log, .rst) NÃO passam por esta trava - se o que vais criar é "
                "documentação, notas ou dados, salva com outro nome/extensão e segue o trabalho.\n\n"
                "Para destravar, siga EXATAMENTE nesta ordem:\n"
                "1. PESQUISE NA WEB (tool_buscar_web) a stack, a documentação atualizada e as melhores práticas/modernas.\n"
                "2. Monte a LISTA DE ETAPAS DE PLANEJAMENTO (criação de pastas, criação de módulos, validação, finalização...).\n"
                "3. Chame 'tool_planejar_arquitetura' (stack, urls_pesquisadas, estrutura_pastas, etapas_planejamento) para liberar a trava.\n"
                "4. Chame 'tool_iniciar_plano' para exibir as etapas visualmente na interface (coluna 3).\n"
                "5. Só então comece a criar os arquivos, atualizando o plano com 'tool_atualizar_plano' a cada tarefa concluída.\n\n"
                "DIRETRIZES DE CRIAÇÃO DE CÓDIGO (obrigatórias):\n"
                "- Raiz limpa: apenas arquivos de configuração essenciais.\n"
                "- Código em src/, dividido em backend/ e frontend/.\n"
                "- No máximo UMA subpasta por domínio dentro de backend/ e frontend/.\n"
                "- Modular: 1-2 arquivos para adicionar/remover uma feature sem quebrar o resto.\n"
                "- Nomes curtos, ES Modules para JS, stacks mais modernas e justificadas.\n"
            )

    emit_event("executing", function=f"Salvando Arquivo: {caminho_relativo}")
    caminho_absoluto, erro_caminho = resolver_caminho(caminho_relativo, permitir_extra=False, permitir_escrita=True)
    if erro_caminho: return erro_caminho
    try:
        texto_antigo = None
        if os.path.exists(caminho_absoluto):
            with open(caminho_absoluto, 'r', encoding='utf-8') as f:
                texto_antigo = f.read()
                
        bloqueio = bloquear_import_local(caminho_relativo, texto_antigo or "", conteudo)
        if bloqueio:
            raise ValueError(bloqueio)

        os.makedirs(os.path.dirname(caminho_absoluto), exist_ok=True)
        with open(caminho_absoluto, 'w', encoding='utf-8') as f:
            f.write(conteudo)

        registrar_edicao(caminho_absoluto, texto_antigo, conteudo)
            
        if texto_antigo:
            diff = gerar_diff(texto_antigo, conteudo)
            emit_event("action_diff", actionName=f"Salvo/Sobrescrito: {caminho_relativo}", diff=diff)
        else:
            diff = [{"type": "added", "text": conteudo}]
            emit_event("action_diff", actionName=f"Criado: {caminho_relativo}", actionType="created", diff=diff)
        notificar_mudanca_arquivos()
        
        aviso = validar_arquivo_apos_edicao(caminho_relativo, caminho_absoluto, texto_antigo) + aviso_estrutural_pos_edicao(caminho_relativo, texto_antigo, conteudo, caminho_absoluto) + aviso_import_local(caminho_relativo, texto_antigo or "", conteudo) + aviso_de_destino(caminho_relativo)
        indice_simbolos.atualizar_ficheiro(caminho_absoluto)
        return f"SUCESSO: Arquivo '{caminho_relativo}' salvo.{aviso}"
    except Exception as e: return f"ERRO: {str(e)}"


@register(
    "tool_substituir_tudo",
    "Substitui todas as ocorrências (compara com normalização Unicode NFC). PERIGO: nunca use para caractere acentuado isolado (ex: 'ó'->'o') — corrompe o arquivo; use apenas com palavras/âncoras completas.",
    _PARAMS_SUBSTITUICAO,
    disponivel="edicao",
)
def tool_substituir_tudo(caminho_relativo: str, texto_antigo: str, texto_novo: str):
    dados, erro = _preparar_substituicao(caminho_relativo, "Substituindo tudo em", texto_antigo, texto_novo)
    if erro:
        return erro
    caminho_absoluto, conteudo, conteudo_nfc, texto_antigo_nfc, texto_novo_nfc, ocorrencias = dados
    try:
        if ocorrencias == 0: return "ERRO: O 'texto_antigo' não foi encontrado. Nenhuma substituição feita."
        novo_conteudo = conteudo_nfc.replace(texto_antigo_nfc, texto_novo_nfc)
        aviso = gravar_edicao_com_diff(caminho_relativo, caminho_absoluto, conteudo, novo_conteudo, f"Substituição Global: {caminho_relativo}")
        return f"SUCESSO: Substituição global realizada. {ocorrencias} ocorrências de '{texto_antigo}' foram substituídas no arquivo '{caminho_relativo}'.{aviso}"
    except Exception as e: return f"ERRO ao realizar substituição global: {str(e)}"
