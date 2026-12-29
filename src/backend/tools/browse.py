"""Navegacao e estrutura do projeto: listar pasta, listar arvore e pesquisar texto.

Verbatim de tools/filesystem.py; importa-lo e o que regista as suas 3 tools e
a pasta mostrada ao modelo passa a ser a que este modulo devolve.
"""
import fnmatch
import os
import re
import time

from src.backend.config import APP_ROOT
from src.backend.state import estado, emit_event
from src.backend.tools.registry import register
from src.backend.services.file_service import resolver_caminho, caminho_contido, entradas_diretorio, resumo_entradas, normalizar_unicode, buscar_em_revisao, PASTAS_FORA_DA_BUSCA, EXT_FORA_DA_BUSCA
from src.backend.services.busca_texto import EXTS_TEXTO, ordem_da_varredura, peso_da_pasta
from src.backend.services.materiais import raiz_do_gerados, raiz_do_material

LIMITE_BYTES_LIDOS = 8 * 1024 * 1024
LIMITE_EXCERTO = 200
TETO_DA_LISTAGEM = 200
_TETO_CANDIDATOS = 8
_RE_DEFINICAO = re.compile(r"(?:function|def|class|sub)\s+([A-Za-z_][A-Za-z0-9_.:]*)")


def _formato_tamanho(num):
    try:
        n = float(num)
    except (TypeError, ValueError):
        return "-"
    if n < 1024:
        return f"{n:.0f} B"
    for unidade in ("KB", "MB", "GB", "TB"):
        n /= 1024
        if n < 1024:
            return f"{n:.1f} {unidade}"
    return f"{n:.1f} PB"


@register(
    "tool_listar_pasta",
    "Lista o conteudo de uma pasta ('caminho_relativo'; vazio = raiz). Ignora por predefinicao build/sistema (Release, Debug, obj, node_modules, .git, ocultos) e binarios, mas DIZ quantos ficaram de fora; incluir_ocultos=true lista-os tambem. Mais de 200 itens: mostra 200 e diz quantos faltam. LEIA O MANUAL: tool_manual('tool_listar_pasta').",
    {
        'caminho_relativo': {"tipo": "STRING", "desc": 'Subpasta opcional', "padrao": ""},
        'incluir_ocultos': {"tipo": "BOOLEAN", "obrig": False, "padrao": False, "desc": "Mostra tambem o que a listagem esconde por predefinicao (pastas de build/sistema, nomes com ponto inicial, binarios), cada item marcado com (oculto). E o caminho para auditar uma pasta de build sem ela deixar de estar fora das varreduras normais."},
    },
)
def tool_listar_pasta(caminho_relativo="", incluir_ocultos=False):
    emit_event("executing", function=f"Listando: {caminho_relativo or 'Raiz'}")
    
    caminho_alvo, erro_caminho = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro_caminho:
        return erro_caminho
    
    if not os.path.exists(caminho_alvo):
        return f"ERRO: O caminho '{caminho_relativo}' não existe."

    try:
        entradas, ocultos = resumo_entradas(caminho_alvo, incluir_ocultos=incluir_ocultos)
        entradas.sort(key=lambda e: (e["tipo"] != "dir", e["nome"].lower()))
        resumo = f"{len(entradas)} itens"
        if ocultos and not incluir_ocultos:
            resumo += f" (+{ocultos} oculto(s) fora da listagem: pastas de build/sistema e binarios - repita com incluir_ocultos=true para os ver)"
        elif ocultos:
            resumo += f" ({ocultos} ocultos por predefinicao, marcados)"
        total = len(entradas)
        if total > TETO_DA_LISTAGEM:
            entradas = entradas[:TETO_DA_LISTAGEM]
            resumo += f" - mostrando os primeiros {TETO_DA_LISTAGEM}; {total - TETO_DA_LISTAGEM} ficaram de fora (para achar um ficheiro pelo nome use tool_localizar_arquivos, para procurar conteudo use tool_pesquisar_no_projeto)"
        linhas = [f"Caminho: {caminho_relativo or os.path.basename(caminho_alvo.rstrip(os.sep)) or caminho_alvo}",
                  resumo]
        for e in entradas:
            nome = e["nome"] + "/" if e["tipo"] == "dir" else e["nome"]
            if e.get("oculto"):
                nome += "  (oculto)"
            try:
                st = os.stat(os.path.join(caminho_alvo, e["nome"]))
                tam = _formato_tamanho(st.st_size)
                data = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))
            except OSError:
                tam, data = "-", "-"
            linhas.append(f"{data}  {tam:>10}  {nome}")
        if len(linhas) > 2:
            return "\n".join(linhas)
        if ocultos:
            return f"{linhas[0]}\nNenhum item visivel ({ocultos} oculto(s): pastas de build/sistema e binarios)."
        return "Pasta vazia."
    except Exception as e:
        return f"ERRO ao acessar pasta: {str(e)}"


@register(
    "tool_listar_arvore",
    "Mapeia recursivamente a arvore de pastas e arquivos em formato de arvore (ramos e indentacao), ignorando node_modules, .git, __pycache__, binarios. USE ESTA para a estrutura geral ou localizar onde algo esta; binarios e build ficam fora (para auditar um diretorio exato use tool_listar_pasta). LEIA O MANUAL: tool_manual('tool_listar_arvore').",
    {
        'caminho_relativo': {"tipo": "STRING", "desc": 'Pasta inicial (padrão: raiz do projeto)', "padrao": ""},
        'profundidade_max': {"tipo": "INTEGER", "desc": 'Profundidade máxima (padrão 4)', "padrao": 4},
        'max_entradas': {"tipo": "INTEGER", "desc": 'Teto de entradas exibidas no total (padrão 400)', "padrao": 400},
    },
)
def tool_listar_arvore(caminho_relativo="", profundidade_max=4, max_entradas=400):
    emit_event("executing", function=f"Mapeando árvore: {caminho_relativo or 'Raiz'}")
    caminho_alvo, erro_caminho = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro_caminho:
        return erro_caminho
    if not os.path.isdir(caminho_alvo):
        return f"ERRO: O caminho '{caminho_relativo}' não é uma pasta."

    contador = {"n": 0}
    linhas = []
    limite_por_dir = 60

    def _arvore(pasta, prefixo, profundidade):
        if profundidade > profundidade_max:
            linhas.append(prefixo + "(...)")
            return False
        entradas = entradas_diretorio(pasta)
        entradas.sort(key=lambda e: (e["tipo"] != "dir", e["nome"].lower()))
        total = len(entradas)
        exibir = entradas[:limite_por_dir]
        for idx, e in enumerate(exibir):
            contador["n"] += 1
            if contador["n"] > max_entradas:
                linhas.append(prefixo + "... (limite de entradas atingido)")
                return True
            eh_ultimo = (idx == len(exibir) - 1) and (total <= limite_por_dir)
            ramo = "└── " if eh_ultimo else "├── "
            if e["tipo"] == "dir":
                linhas.append(prefixo + ramo + e["nome"] + "/")
                if _arvore(os.path.join(pasta, e["nome"]), prefixo + ("    " if eh_ultimo else "│   "), profundidade + 1):
                    return True
            else:
                linhas.append(prefixo + ramo + e["nome"])
        if total > limite_por_dir:
            linhas.append(prefixo + f"... (+{total - limite_por_dir} itens ocultos nesta pasta)")
        return False

    try:
        _arvore(caminho_alvo, "", 1)
        cabecalho = caminho_relativo if caminho_relativo else os.path.basename(caminho_alvo.rstrip(os.sep))
        resultado = cabecalho + "/\n" + "\n".join(linhas) if linhas else cabecalho + "/\n(pasta vazia)"
        return resultado
    except Exception as e:
        return f"ERRO ao mapear árvore: {str(e)}"


@register(
    "tool_localizar_arquivos",
    "Acha arquivo ou pasta pelo NOME no projeto (aceita curingas como '*.spr', um por linha) e devolve caminho, tamanho e data; com no_sistema procura fora do projeto. LEIA O MANUAL: tool_manual('tool_localizar_arquivos').",
    {
        'nome': {"tipo": "STRING", "obrig": True, "padrao": "", "desc": "Um nome ou padrao, ou varios separados por quebra de linha (ex: 'Tibia.url\\n*.spr'). Sem curinga, casa por trecho do nome, sem distinguir maiusculas nem acentos."},
        'pasta': {"tipo": "STRING", "padrao": "", "desc": "Limita a procura a uma subpasta do projeto (ex: 'Tools/Compilador'). Aceita tambem o material gerado do projeto, em 'gerados/<projeto>/...' (ex: 'gerados/tibia74/baixados'), mesmo com outro workspace aberto. Aceita tambem um caminho absoluto desta maquina ou com variaveis de ambiente (%APPDATA%, %PROGRAMFILES%) - com ou sem no_sistema."},
        'excluir': {"tipo": "STRING", "padrao": "", "desc": "Uma pasta por linha (ex: 'libs') para a varredura ignorar PELO NOME, em qualquer nivel da arvore."},
        'incluir_ignoradas': {"tipo": "BOOLEAN", "obrig": False, "padrao": False, "desc": "Procura tambem dentro das pastas ignoradas por predefinicao (node_modules, .venv, .git, build, dist) - e o caminho para achar um arquivo dentro de uma dependencia instalada."},
        'limite': {"tipo": "INTEGER", "padrao": 60, "desc": "Teto de resultados por padrao (padrao 60)."},
        'no_sistema': {"tipo": "BOOLEAN", "obrig": False, "padrao": False, "desc": "Procura FORA do projeto. Sem 'pasta', varre o PERFIL DO UTILIZADOR (%USERPROFILE%), que e onde os programas guardam os dados deles. Com 'pasta', varre essa raiz: caminho absoluto ou com variaveis de ambiente (ex: '%ProgramFiles%', 'C:/xampp', '%APPDATA%/Algum Programa'). E o caminho para achar a pasta de dados de um programa instalado (o editor de mapa, o XAMPP, o Visual Studio) e os arquivos que ele guarda no perfil do utilizador, sem sair a escrever um script. So LE nomes, tamanhos e datas."},
    },
)
def tool_localizar_arquivos(nome: str, pasta: str = "", excluir: str = "", incluir_ignoradas: bool = False, limite: int = 60, no_sistema: bool = False):
    padroes = [p.strip().strip("/\\") for p in str(nome).splitlines() if p.strip()]
    if not padroes:
        return "ERRO: indique pelo menos um nome ou padrao (ex: 'Tibia.url' ou '*.spr')."
    alvos = [normalizar_unicode(p).lower() for p in padroes]
    emit_event("executing", function="Procurando: " + ", ".join(padroes))

    raiz_projeto = estado["pasta_raiz"]
    raiz_busca, erro = _raiz_de_busca(pasta, no_sistema)
    if erro:
        return erro
    if not os.path.isdir(raiz_busca):
        return f"ERRO: '{pasta}' nao e uma pasta (nem do projeto nem desta maquina)."
    if caminho_contido(raiz_busca, raiz_projeto):
        base_da_varredura = raiz_projeto
    elif caminho_contido(raiz_busca, APP_ROOT) and not no_sistema:
        base_da_varredura = APP_ROOT
    else:
        base_da_varredura = raiz_busca

    excluidas = {linha.strip().strip("/\\").lower() for linha in str(excluir).splitlines() if linha.strip()}
    teto = max(1, int(limite or 60))
    achados = [[] for _ in padroes]
    ficheiros_vistos = 0
    incompleta = False
    tempo_inicio = time.time()

    def casa(texto, alvo):
        if any(caractere in alvo for caractere in "*?["):
            return fnmatch.fnmatch(texto, alvo)
        return alvo in texto

    for root, dirs, files in os.walk(raiz_busca):
        dirs[:] = [d for d in dirs if d != ".axio"]
        if not incluir_ignoradas:
            dirs[:] = [d for d in dirs if d not in PASTAS_FORA_DA_BUSCA and not d.startswith(".")]
        if excluidas:
            dirs[:] = [d for d in dirs if d.lower() not in excluidas]
        if all(len(lista) >= teto for lista in achados):
            incompleta = True
            break

        relativo = os.path.relpath(root, base_da_varredura)
        prefixo = "" if relativo == "." else relativo + os.sep
        for nome_pasta in dirs:
            texto = normalizar_unicode(nome_pasta).lower()
            for indice, alvo in enumerate(alvos):
                if len(achados[indice]) < teto and casa(texto, alvo):
                    achados[indice].append(prefixo + nome_pasta + os.sep)
        ficheiros_vistos += len(files)
        for nome_ficheiro in files:
            texto = normalizar_unicode(nome_ficheiro).lower()
            for indice, alvo in enumerate(alvos):
                if len(achados[indice]) < teto and casa(texto, alvo):
                    achados[indice].append(prefixo + nome_ficheiro)
        if time.time() - tempo_inicio > 20:
            incompleta = True
            break

    linhas = []
    for indice, padrao in enumerate(padroes):
        lista = achados[indice]
        linhas.append(f"{padrao}: nenhum" if not lista else f"{padrao} ({len(lista)}):")
        for item in sorted(lista):
            caminho = os.path.join(base_da_varredura, item.rstrip("/\\"))
            try:
                st = os.stat(caminho)
            except OSError:
                linhas.append(f"    {item}")
                continue
            quando = time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))
            linhas.append(f"{quando}  {_formato_tamanho(st.st_size):>9}  {item}")

    aviso = f"{ficheiros_vistos} arquivo(s) varrido(s)"
    if no_sistema:
        aviso = f"Varredura FORA do projeto, em '{raiz_busca}' - " + aviso
    if incompleta:
        aviso += (f" - VARREDURA INCOMPLETA: parou no teto de {teto} resultado(s) por padrao ou nos 20s. "
                  "NAO CONCLUA QUE NAO EXISTE a partir daqui: repita com 'pasta' apontado a subpasta "
                  "certa, ou com limite maior.")
    if excluidas:
        aviso += f" [pastas excluidas a pedido: {', '.join(sorted(excluidas))}]"
    if not no_sistema and not any(achados):
        aviso += (" - NADA encontrado DENTRO do projeto. Se o arquivo for de um programa instalado ou "
                  "viver noutra unidade, isto nao diz nada: repita com no_sistema=true e 'pasta' "
                  "apontado a raiz certa (ex: 'D:/').")
    if no_sistema and not any(achados):
        aviso = (f"VARREDURA VAZIA em '{raiz_busca}'. Isto NAO prova que o arquivo nao existe na "
                 f"maquina: o perfil do utilizador nao cobre outras unidades nem pastas de backup. "
                 f"Repita com 'pasta' apontado a raiz onde ele deve estar. - " + aviso)
    if incompleta:
        aviso = "*** VARREDURA INCOMPLETA *** " + aviso
    return "\n".join([aviso, ""] + linhas)


@register(
    "tool_pesquisar_no_projeto",
    "Procura STRINGS no codigo do projeto (nao e busca semantica; para isso use tool_buscar_codigo). Aceita varios termos, um por linha, e varre o projeto uma so vez. Com 'revisao' procura na versao do git; com 'excluir' ignora pastas pelo nome; com 'incluir_ignoradas' entra em node_modules e .venv. Com 'pasta' aceita tambem um CAMINHO ABSOLUTO da maquina (ex: D:/Programas/xampp) para procurar codigo de um programa instalado FORA do projeto. NUNCA pesquise termos leigos crus: mapeie o nome tecnico primeiro. LEIA O MANUAL: tool_manual('tool_pesquisar_no_projeto').",
    {
        'termo': {"tipo": "STRING", "obrig": True, "padrao": "", "desc": "Um termo, ou varios separados por quebra de linha (ex: 'nome1\\nnome2'). Com varios, o projeto e varrido uma so vez e cada termo sai com o seu bloco."},
        'revisao': {"tipo": "STRING", "padrao": ""},
        'incluir_ignoradas': {"tipo": "BOOLEAN", "obrig": False, "padrao": False, "desc": "Procura tambem dentro das pastas ignoradas por predefinicao: as de build (node_modules, .venv, .git, build, dist, target) E as de terceiros (libs, vendor, third_party, boost, qt, sdk, deps). Serve para ler tipagens e codigo das dependencias instaladas. Custa tempo - so numa arvore de biblioteca sao centenas de MB de texto; a busca avisa sempre quais as pastas que saltou."},
        'excluir': {"tipo": "STRING", "obrig": False, "padrao": "", "desc": "Uma pasta por linha (ex: 'libs') para a varredura ignorar PELO NOME, em qualquer nivel da arvore. Serve para arvores de terceiros (boost, vendor, libs externas) que fazem a busca esgotar os 10s antes de chegar ao codigo do projeto."},
        'pasta': {"tipo": "STRING", "padrao": "", "desc": "Limita a busca a uma pasta (ex: node_modules/dxf-viewer) OU a um ficheiro do projeto (procura so dentro dele). E o caminho para procurar dentro de uma dependencia SEM percorrer as outras todas: sem isto, incluir_ignoradas varre o node_modules inteiro e o limite de 10s devolve resultados parciais (os ficheiros ordenados depois do corte nunca sao vistos). Aceita tambem 'gerados/<projeto>/...' (o material gerado/baixado do projeto, mesmo com outro workspace aberto). Aceita ainda CAMINHO ABSOLUTO desta maquina (ex: 'D:/Programas/xampp/phpmyadmin/libraries/classes') ou com variaveis (%ProgramFiles%) - procura codigo de um programa instalado FORA do projeto (so leitura)."},
        'segundos': {"tipo": "INTEGER", "obrig": False, "padrao": 10, "desc": "Teto de tempo da varredura, em segundos (padrao 10, maximo 120). Aumente quando a arvore for grande - pasta de terceiros com milhares de arquivos, ou XMLs de varios MB - e a busca cortar a meio sem chegar ao fim."},
    },
)
def tool_pesquisar_no_projeto(termo: str, revisao: str = "", incluir_ignoradas: bool = False, pasta: str = "", excluir: str = "", segundos: int = 10):
    termos = [t.strip() for t in str(termo).split("\n") if t.strip()]
    if not termos:
        return "ERRO: indique pelo menos um termo para procurar."
    padroes = [normalizar_unicode(t) for t in termos]
    emit_event("executing", function="Pesquisando: " + ", ".join(termos))
    if revisao:
        achados = []
        for t in termos:
            resultados, erro = buscar_em_revisao(t, revisao, estado["pasta_raiz"])
            if erro:
                return erro
            achados.append(resultados or [])
        saida = _formatar_busca(termos, achados, f" na revisao {revisao}")
        return saida[:10000] + "\n... [RESULTADO TRUNCADO]" if len(saida) > 10000 else saida
    resultados = [[] for _ in termos]
    try:
        limite_segundos = max(5, min(120, int(segundos)))
    except (TypeError, ValueError):
        limite_segundos = 10
    tempo_inicio = time.time()
    pastas_ignoradas = PASTAS_FORA_DA_BUSCA
    extensoes_ignoradas = EXT_FORA_DA_BUSCA
    excluidas = {linha.strip().strip("/\\").lower() for linha in str(excluir).splitlines() if linha.strip()}

    raiz_projeto = estado["pasta_raiz"]
    raiz_busca, erro = _raiz_de_busca(pasta)
    if erro:
        return erro
    saltou_gerados = False
    if not incluir_ignoradas and os.path.abspath(raiz_busca) == os.path.abspath(raiz_projeto):
        excluidas.add("gerados")
        saltou_gerados = True
    if caminho_contido(raiz_busca, raiz_projeto):
        base_relativa = raiz_projeto
    elif caminho_contido(raiz_busca, APP_ROOT):
        base_relativa = APP_ROOT
    else:
        base_relativa = raiz_busca
    if os.path.isfile(raiz_busca):
        if os.path.getsize(raiz_busca) > LIMITE_BYTES_LIDOS:
            return f"ERRO: '{pasta}' tem mais de {LIMITE_BYTES_LIDOS // (1024 * 1024)} MB - nao vale a pena procura-lo como texto."
        with open(raiz_busca, "r", encoding="utf-8", errors="ignore") as ficheiro:
            linhas_do_ficheiro = ficheiro.readlines()
        achados = [[f"{pasta.strip()} (Linha {i + 1}): {_excerto(linha, p)}"
                    for i, linha in enumerate(linhas_do_ficheiro)
                    if p in normalizar_unicode(linha)][:100] for p in padroes]
        return _formatar_busca(termos, achados, f" em '{pasta.strip()}'")[:10000]
    if not os.path.isdir(raiz_busca):
        return f"ERRO: '{pasta}' nao e uma pasta nem um ficheiro do projeto."

    ignorados_por_tamanho = 0
    ignorados_por_binario = 0
    terceiros_saltados = set()
    fragmentos = {}
    for t in termos:
        for frag in _fragmentos(t):
            fragmentos.setdefault(frag, [])

    for root, dirs, files in os.walk(raiz_busca):
        dirs[:] = [d for d in dirs if d != '.axio']
        if not incluir_ignoradas:
            dirs[:] = [d for d in dirs if d not in pastas_ignoradas and not d.startswith('.')]
        if excluidas:
            dirs[:] = [d for d in dirs if d.lower() not in excluidas]
        if not incluir_ignoradas:
            terceiros_saltados.update(d for d in dirs if peso_da_pasta(d))
            dirs[:] = [d for d in dirs if not peso_da_pasta(d)]
        dirs[:] = ordem_da_varredura(dirs)

        
        for name in files:
            if time.time() - tempo_inicio > limite_segundos:
                onde = os.path.relpath(root, base_relativa)
                aviso = (f"[AVISO] VARREDURA INCOMPLETA: os {limite_segundos}s esgotaram em '{onde}' e o resto da arvore "
                         "nao chegou a ser varrido. Um termo sem resultados ABAIXO nao e prova de que nao "
                         "existe - so diz que nao esta na parte varrida. Repita com 'pasta' apontado a "
                         "subpasta certa antes de concluir que algo nao existe.")
                saida = aviso + "\n" + _formatar_busca(termos, resultados)
                return saida[:10000] + "\n... [RESULTADO TRUNCADO]" if len(saida) > 10000 else saida

            if name.endswith(extensoes_ignoradas): continue
            caminho_absoluto = os.path.join(root, name)

            if os.path.splitext(name)[1].lower() not in EXTS_TEXTO and _parece_binario(caminho_absoluto):
                ignorados_por_binario += 1
                continue
            
            try:
                if os.path.getsize(caminho_absoluto) > LIMITE_BYTES_LIDOS:
                    ignorados_por_tamanho += 1
                    continue
                caminho_relativo = os.path.relpath(caminho_absoluto, base_relativa)
                
                with open(caminho_absoluto, 'r', encoding='utf-8', errors='ignore') as f:
                    for i, linha in enumerate(f):
                        alvo = normalizar_unicode(linha)
                        if fragmentos and ("function" in alvo or "def " in alvo or "class " in alvo):
                            _recolher_candidatos(fragmentos, _TETO_CANDIDATOS, caminho_relativo, i + 1, alvo)
                        for indice, p in enumerate(padroes):
                            if p in alvo:
                                resultados[indice].append(f"{caminho_relativo} (Linha {i+1}): {_excerto(linha, p)}")
            except Exception: pass
            
    aviso = ""
    if terceiros_saltados:
        nomes = sorted(terceiros_saltados)
        amostra = ", ".join(nomes[:6]) + (" ..." if len(nomes) > 6 else "")
        aviso += (f" [pastas de terceiros saltadas: {amostra}"
                  " - um clone de biblioteca nao tem codigo do projeto; use incluir_ignoradas para as varrer.]")
    if ignorados_por_binario:
        aviso += f" [{ignorados_por_binario} ficheiro(s) binario(s) saltados - nao ha la codigo para procurar.]"
    if ignorados_por_tamanho:
        aviso += (f" [{ignorados_por_tamanho} ficheiro(s) com mais de {LIMITE_BYTES_LIDOS // (1024 * 1024)} MB"
                  f" nao foram lidos nesta busca; os bundles em dist/ ficam sempre de fora.]")
    if saltou_gerados:
        aviso += " [gerados/ nao foi varrido (material gerado pesado): use pasta='gerados/...' para procurar la.]"
    if excluidas and not saltou_gerados:
        aviso += f" [pastas excluidas a pedido: {', '.join(sorted(excluidas))}]"
    if raiz_busca != raiz_projeto and not caminho_contido(raiz_busca, raiz_projeto) \
            and not caminho_contido(raiz_busca, APP_ROOT):
        aviso += f" [busca FORA do projeto, em '{raiz_busca}' - os caminhos acima sao relativos a ela.]"
    if not any(resultados):
        return (_aviso_busca_literal(termos, resultados)
                + _aviso_nomes_parecidos(termos, resultados, fragmentos, terceiros_saltados)
                + _formatar_busca(termos, resultados) + aviso)
    saida = _formatar_busca(termos, resultados)
    if len(saida) > 10000: return saida[:10000] + "\n... [RESULTADO TRUNCADO]" + aviso
    return saida + aviso


def _formatar_busca(termos, achados, sufixo=""):
    if len(termos) == 1:
        if not achados[0]:
            return f"Nenhuma ocorrência encontrada para o termo '{termos[0]}'{sufixo}."
        return "\n".join(achados[0])
    linhas = []
    for termo, achadas in zip(termos, achados):
        linhas.append(f"=== {termo} ===")
        linhas.extend(achadas or ["(nenhuma ocorrência)"])
        linhas.append("")
    return "\n".join(linhas).rstrip()


def _aviso_busca_literal(termos, resultados):
    curingas = set("*?[]()|^$+\\")
    suspeitos = [t for t, achadas in zip(termos, resultados)
                 if not achadas and any(c in curingas for c in t)]
    if not suspeitos:
        return ""
    lista = ", ".join("'" + t + "'" for t in suspeitos)
    return ("[AVISO] A busca e LITERAL, nao aceita padrao: "
            f"{lista} foi procurado caractere a caractere - o '[' e o '*' valem como si mesmos, "
            "nao como curinga. Nenhum resultado aqui NAO prova que a forma nao existe; "
            "para varrer por forma use tool_executar_python a ler o texto.\n")


def _fragmentos(termo):
    frags = []
    for parte in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", str(termo)):
        for sub in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", parte) + [parte]:
            sub = sub.lower()
            if len(sub) >= 3 and sub not in frags:
                frags.append(sub)
    return frags


def _recolher_candidatos(fragmentos, teto, caminho, numero, linha):
    definicao = _RE_DEFINICAO.search(linha)
    if not definicao:
        return
    nome = definicao.group(1)
    minusculo = nome.lower()
    for frag, achados in fragmentos.items():
        if len(achados) >= teto or frag not in minusculo:
            continue
        entrada = f"   {nome}  ->  {caminho}:{numero}"
        if entrada not in achados:
            achados.append(entrada)


def _aviso_nomes_parecidos(termos, resultados, fragmentos, pastas_saltadas=None):
    vazios = [t for t, achadas in zip(termos, resultados) if not achadas]
    if not vazios:
        return ""
    sugestoes = []
    for frag in fragmentos or {}:
        for entrada in fragmentos[frag]:
            if entrada not in sugestoes:
                sugestoes.append(entrada)
    lista = ", ".join("'" + t + "'" for t in vazios)
    aviso = ("[AVISO] Sem ocorrencias para " + lista + ". Isto so prova que ESTE nome nao existe no "
             "projeto - NAO que a funcionalidade nao exista. Um zero com o nome errado diz apenas que se "
             "procurou mal: procure pelo VERBO ou pelo EFEITO, nunca pelo nome que supoe.")
    if sugestoes:
        aviso += " Nomes parecidos que o projeto define:\n" + "\n".join(sugestoes[:12])
    elif pastas_saltadas:
        aviso += (" E esta busca NAO varreu " + ", ".join(sorted(pastas_saltadas))
                  + " - repita com incluir_ignoradas=true antes de dar a funcionalidade por inexistente.")
    return aviso + "\n"


def _parece_binario(caminho_absoluto):
    try:
        with open(caminho_absoluto, "rb") as ficheiro:
            return b"\x00" in ficheiro.read(4096)
    except OSError:
        return False


def _excerto(linha, padrao):
    texto = linha.strip()
    if len(texto) <= LIMITE_EXCERTO:
        return texto
    texto = normalizar_unicode(texto)
    posicao = texto.find(padrao)
    if posicao < 0:
        return texto[:LIMITE_EXCERTO] + " ..."
    inicio = max(0, posicao - LIMITE_EXCERTO // 2)
    fim = inicio + LIMITE_EXCERTO
    return ("... " if inicio else "") + texto[inicio:fim] + (" ..." if fim < len(texto) else "")


def _raiz_de_busca(pasta, no_sistema=False):
    raiz_projeto = estado["pasta_raiz"]
    if not pasta or not pasta.strip():
        if no_sistema:
            return os.path.expanduser("~"), ""
        return raiz_projeto, ""
    texto = pasta.strip().strip('"')
    expandido = os.path.abspath(os.path.expandvars(os.path.expanduser(texto)))
    if no_sistema:
        if not os.path.isdir(expandido):
            return "", f"ERRO: '{texto}' nao e uma pasta desta maquina."
        return expandido, ""
    candidata = os.path.abspath(os.path.join(raiz_projeto, texto.strip("/\\")))
    if caminho_contido(candidata, raiz_projeto) and os.path.exists(candidata):
        return candidata, ""
    raiz_gerados = raiz_do_gerados()
    alternativas = [candidata]
    if os.path.isabs(texto):
        alternativas.append(expandido)
    alternativas.append(os.path.abspath(os.path.join(APP_ROOT, texto.strip("/\\"))))
    alternativas.append(os.path.abspath(os.path.join(raiz_do_gerados(), texto.strip("/\\"))))
    alternativas.append(os.path.abspath(os.path.join(raiz_do_material(), texto.strip("/\\"))))
    for alternativa in alternativas:
        if caminho_contido(alternativa, raiz_gerados) and os.path.exists(alternativa):
            return alternativa, ""
    parece_caminho_da_maquina = bool(os.path.splitdrive(texto)[0]) or texto.startswith(("~", "%"))
    if parece_caminho_da_maquina and os.path.exists(expandido):
        return expandido, ""
    if caminho_contido(candidata, raiz_projeto):
        return candidata, ""
    return "", (f"ERRO: '{pasta}' esta fora do projeto. Aceita o projeto aberto, o material gerado em "
                f"'gerados/<projeto>/' (dentro de '{raiz_gerados}') ou um CAMINHO ABSOLUTO desta maquina "
                f"que exista (ex: 'D:/Programas/xampp/phpmyadmin') - a busca so le texto.")
