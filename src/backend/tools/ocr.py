"""Texto escrito dentro de uma imagem: print, prancha, planta, documento fotografado.

O motor e o RapidOCR sobre o onnxruntime que ja esta instalado, com os modelos do
proprio pacote - nao descarrega nada e nao precisa de binario externo. Cada trecho
sai com a caixa e a confianca: numa prancha, a POSICAO do numero e o que diz a que
parede ele pertence, e a confianca e o que separa uma cota de uma letra inventada.
"""
import io
import os
import re
import tempfile

from PIL import Image

from src.backend.services.file_service import resolver_caminho
from src.backend.services.imagem import pagina_do_pdf_em_png, retangulo_da_regiao
from src.backend.state import emit_event
from src.backend.tools.registry import register

DPI_LEITURA = 200
CONFIANCA_BAIXA = 60
MAX_TRECHOS = 80
PERGUNTA_PADRAO = (
    "Transcreva todo o texto do documento, em ordem, mantendo titulos e tabelas (as tabelas em markdown). "
    "Nao resuma e nao comente."
)
_EXTENSOES_SEM_PARSING = (
    ".txt", ".md", ".csv", ".json", ".xlsx", ".xls", ".epub", ".mobi",
    ".py", ".js", ".ts", ".html", ".css", ".xml", ".yaml", ".yml",
    ".log", ".sql", ".php", ".c", ".cpp", ".cc", ".h", ".hpp", ".java", ".rs", ".go",
)
_TOKEN_DE_CAIXA = re.compile(
    r"<\|ref\|>\s*([^<]*?)\s*<\|/ref\|>\s*<\|box\|>\s*\[\[\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,\s*([-\d.]+)\s*\]\]\s*<\|/box\|>"
)
_motor = None
_motor_com_gpu = None


@register(
    "tool_ler_texto_imagem",
    "Le o TEXTO escrito numa imagem ou numa pagina de PDF - print, prancha, planta, documento "
    "fotografado, painel de interface - e devolve cada trecho com a caixa (em % da imagem) e a "
    "confianca. 'motor'='auto' usa o RapidOCR local e cai para o OCR da API DeepSeek se a leitura "
    "sair vazia ou insegura. E o caminho para tirar as COTAS de uma prancha ou o texto de um print "
    "em vez de adivinhar pela forma das letras. Nao descreve cenas nem mede geometria: para isso "
    "use tool_ver_imagem e tool_medir_referencia.",
    {
        "caminho_relativo": {
            "tipo": "STRING",
            "obrig": True,
            "padrao": "",
            "desc": "Imagem (png, jpg, webp, bmp, tif) ou PDF, no projeto ou fora dele.",
        },
        "pagina": {
            "tipo": "INTEGER",
            "desc": "Pagina do PDF a ler (1 = a primeira).",
            "padrao": 1,
        },
        "regiao": {
            "tipo": "STRING",
            "desc": "Le so 'x,y,largura,altura' em pixels da imagem (ex: '0,570,300,120'). Vazio = a imagem inteira, que e o caminho normal: o motor localiza sozinho toda a escrita. Use 'regiao' para isolar uma zona carregada, e com folga - medido, recortes apertados em cima do texto podem nao devolver nada.",
            "padrao": "",
        },
        "motor": {
            "tipo": "STRING",
            "desc": "'auto' (RapidOCR local e cai para a API DeepSeek se a leitura sair vazia ou com confianca baixa), 'local' (so RapidOCR) ou 'deepseek' (so o OCR da API DeepSeek).",
            "padrao": "auto",
        },
    },
)
def tool_ler_texto_imagem(caminho_relativo, pagina=1, regiao="", motor="auto"):
    emit_event("executing", function=f"Lendo texto em: {caminho_relativo}")
    alvo, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return erro
    if not os.path.isfile(alvo):
        return f"ERRO: ficheiro nao encontrado: {caminho_relativo}"
    escolha = (motor or "auto").strip().lower()
    if escolha not in ("auto", "local", "deepseek"):
        return "ERRO: 'motor' tem de ser 'auto', 'local' ou 'deepseek'."
    temporario = ""
    try:
        caminho, temporario, largura, altura, deslocamento = _imagem_a_ler(alvo, pagina, regiao)
        if escolha == "deepseek":
            return _relato_da_api(caminho_relativo, caminho, largura, altura, deslocamento, bool(regiao))
        leitura = _motor_de_leitura()(caminho)
        relato = _relato(caminho_relativo, leitura, largura, altura, deslocamento, bool(regiao))
        if escolha == "local" or not _leitura_duvidosa(leitura):
            return relato
        try:
            da_api = _relato_da_api(caminho_relativo, caminho, largura, altura, deslocamento, bool(regiao))
        except Exception as falha:
            return relato + f"\n\n(leitura local insegura; o OCR da API DeepSeek tambem falhou: {falha})"
        return relato + "\n\n--- leitura local insegura; caiu para a API DeepSeek ---\n" + da_api
    except ValueError as falha:
        return f"ERRO: {falha}"
    except Exception as falha:
        return f"ERRO: nao foi possivel ler '{caminho_relativo}' ({falha})."
    finally:
        if temporario:
            try:
                os.remove(temporario)
            except OSError:
                pass


@register(
    "tool_ler_documento",
    "File Parsing da DeepSeek (Files API): sobe um PDF/DOC/PPT/imagem ou xlsx/txt (ate 100 MiB) e o "
    "deepseek-flash responde a 'pergunta' sobre o documento (vazio = transcrever). 'modo'='layout' "
    "tambem entrega as figuras ao modelo. 'acao'='listar'/'apagar' gerem os ficheiros da conta. "
    "LEIA O MANUAL: tool_manual('tool_ler_documento').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "'perguntar' (padrao), 'listar' (ficheiros na conta) ou 'apagar' (limpa um 'file_id').",
            "padrao": "perguntar",
        },
        "caminho_relativo": {
            "tipo": "STRING",
            "desc": "Documento para subir (PDF, DOC/DOCX, PPT/PPTX, imagem; xlsx/txt/csv vao por user_data).",
            "padrao": "",
        },
        "pergunta": {
            "tipo": "STRING",
            "desc": "O que quer saber do documento; vazio = transcrever o texto todo.",
            "padrao": "",
        },
        "modo": {
            "tipo": "STRING",
            "desc": "'texto' (padrao: so texto) ou 'layout' (texto + figuras ao modelo, para graficos/diagramas).",
            "padrao": "texto",
        },
        "file_id": {
            "tipo": "STRING",
            "desc": "Reusa um documento ja enviado (o id devolvido antes, vale 1h) ou o ficheiro a apagar.",
            "padrao": "",
        },
    },
)
def tool_ler_documento(acao="perguntar", caminho_relativo="", pergunta="", modo="texto", file_id=""):
    from src.backend.services import deepseek_documentos

    escolha = (acao or "perguntar").strip().lower()
    if escolha == "listar":
        return _relato_dos_ficheiros()
    if escolha == "apagar":
        if not (file_id or "").strip():
            return "ERRO: informe 'file_id' para apagar."
        try:
            apagado = deepseek_documentos.apagar(file_id.strip())
        except Exception as falha:
            return f"ERRO: {falha}"
        return f"Ficheiro {file_id.strip()} apagado." if apagado else f"ERRO: a API nao confirmou a remocao de {file_id}."
    if escolha != "perguntar":
        return "ERRO: 'acao' tem de ser 'perguntar', 'listar' ou 'apagar'."
    identificador = (file_id or "").strip()
    if identificador:
        return _perguntar_ao_documento(identificador, pergunta)
    if not (caminho_relativo or "").strip():
        return "ERRO: informe 'caminho_relativo' (para subir) ou 'file_id' (ja enviado)."
    alvo, erro = resolver_caminho(caminho_relativo, permitir_extra=True)
    if erro:
        return erro
    if not os.path.isfile(alvo):
        return f"ERRO: ficheiro nao encontrado: {caminho_relativo}"
    extensao = os.path.splitext(alvo)[1].lower()
    if extensao in _EXTENSOES_SEM_PARSING:
        proposito = "user_data"
    else:
        proposito = "rich_layout_recognition" if (modo or "").strip().lower() == "layout" else "text_recognition"
    emit_event("executing", function=f"Enviando documento para a DeepSeek: {caminho_relativo}")
    try:
        ficheiro = deepseek_documentos.enviar(alvo, proposito)
    except Exception as falha:
        return f"ERRO: nao foi possivel enviar '{caminho_relativo}' para a DeepSeek ({falha})."
    identificador = ficheiro.get("id") or ""
    if not identificador:
        return "ERRO: a API nao devolveu file_id."
    resposta = _perguntar_ao_documento(identificador, pergunta)
    return (
        resposta
        + f"\n\n---\nfile_id: {identificador} (purpose {proposito}; vive 1h; reusa-o com file_id para nao subir de novo)"
    )


def _perguntar_ao_documento(file_id, pergunta):
    from src.backend.services import deepseek_documentos

    texto = (pergunta or "").strip() or PERGUNTA_PADRAO
    try:
        resposta = deepseek_documentos.perguntar(file_id, texto)
    except Exception as falha:
        return f"ERRO: a DeepSeek nao respondeu sobre o documento ({falha})."
    if not resposta:
        return "ERRO: a resposta do modelo veio vazia."
    return resposta


def _relato_dos_ficheiros():
    from src.backend.services import deepseek_documentos

    try:
        ficheiros = deepseek_documentos.listar()
    except Exception as falha:
        return f"ERRO: {falha}"
    if not ficheiros:
        return "Nenhum ficheiro guardado na conta DeepSeek."
    linhas = [f"{len(ficheiros)} ficheiro(s) na conta DeepSeek (mais recentes primeiro):"]
    for item in ficheiros[:60]:
        linhas.append(
            f"  {item.get('id', '?')}  {item.get('purpose', '?')}  {item.get('bytes', 0)} B  {item.get('filename', '')}"
        )
    return "\n".join(linhas)


def esquecer_motor():
    """Descarta o motor para ele ser reconstruido no modo atual.

    O RapidOCR guarda dentro de si a sessao do onnxruntime: com a sessao viva, desligar
    o interruptor da GPU nao devolvia a placa - continuava tudo a correr la."""
    global _motor, _motor_com_gpu
    _motor = None
    _motor_com_gpu = None


def _motor_de_leitura():
    global _motor, _motor_com_gpu
    from rapidocr import RapidOCR

    from src.backend.services.aceleracao import provar

    com_gpu, _ = provar()
    if _motor is not None and _motor_com_gpu != com_gpu:
        esquecer_motor()
    if _motor is None:
        parametros = {"Global.log_level": "warning"}
        if com_gpu:
            parametros["EngineConfig.onnxruntime.use_cuda"] = True
        _motor = RapidOCR(params=parametros)
        _motor_com_gpu = com_gpu
    return _motor


def _imagem_a_ler(alvo, pagina, regiao):
    """(caminho para o motor, temporario a apagar, largura, altura, canto do recorte)."""
    if alvo.lower().endswith(".pdf"):
        bruto, _ = pagina_do_pdf_em_png(alvo, pagina, DPI_LEITURA)
        temporario = _em_temporario(bruto)
        largura, altura = _dimensoes_do_bruto(bruto)
        return temporario, temporario, largura, altura, (0, 0)
    largura, altura = _dimensoes_do_ficheiro(alvo)
    if not regiao:
        return alvo, "", largura, altura, (0, 0)
    caixa = retangulo_da_regiao(regiao)
    if not caixa:
        raise ValueError("'regiao' tem de ser 'x,y,largura,altura' em pixels (ex: '30,540,300,90').")
    if caixa[0] < 0 or caixa[1] < 0 or caixa[2] > largura or caixa[3] > altura:
        raise ValueError(f"a regiao {caixa} sai fora da imagem, que tem {largura}x{altura} px.")
    with Image.open(alvo) as imagem:
        imagem.load()
        recorte = imagem.crop(caixa).convert("RGB")
    buffer = io.BytesIO()
    recorte.save(buffer, format="PNG", optimize=True)
    temporario = _em_temporario(buffer.getvalue())
    return temporario, temporario, largura, altura, (caixa[0], caixa[1])


def trechos_da_imagem(imagem, confianca_minima=CONFIANCA_BAIXA):
    """Cada trecho escrito numa imagem JA aberta, com o centro da caixa em PIXELS.

    Serve quem ja tem os bytes na mao - o print de uma janela, um recorte - e precisa de
    SABER ONDE esta escrito para agir ali, e nao de um relatorio para ler. A janela que
    desenha a sua propria interface (Slate do Unreal, Electron, Qt sem acessibilidade) nao
    declara botao nenhum a API do Windows: a imagem e a unica fonte que resta.
    """
    import numpy

    leitura = _motor_de_leitura()(numpy.array(imagem.convert("RGB")))
    textos = _lista(getattr(leitura, "txts", None))
    caixas = _lista(getattr(leitura, "boxes", None))
    notas = _lista(getattr(leitura, "scores", None))
    achados = []
    for texto, caixa, nota in zip(textos, caixas, notas):
        confianca = float(nota) * 100
        if confianca < confianca_minima:
            continue
        xs = [float(ponto[0]) for ponto in caixa]
        ys = [float(ponto[1]) for ponto in caixa]
        achados.append({
            "texto": str(texto).strip(),
            "x": (min(xs) + max(xs)) / 2,
            "y": (min(ys) + max(ys)) / 2,
            "largura": max(xs) - min(xs),
            "altura": max(ys) - min(ys),
            "confianca": confianca,
        })
    return achados


def _em_temporario(bruto):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as ficheiro:
        ficheiro.write(bruto)
        return ficheiro.name


def _dimensoes_do_ficheiro(alvo):
    with Image.open(alvo) as imagem:
        return imagem.size


def _dimensoes_do_bruto(bruto):
    with Image.open(io.BytesIO(bruto)) as imagem:
        return imagem.size


def _lista(valor):
    """Lista de um campo do motor de leitura: None, tuplo ou array do numpy."""
    return [] if valor is None else list(valor)


def _relato(caminho, leitura, largura, altura, deslocamento, recortada):
    textos = [str(texto) for texto in _lista(getattr(leitura, "txts", None))]
    caixas = _lista(getattr(leitura, "boxes", None))
    notas = [float(nota) for nota in _lista(getattr(leitura, "scores", None))]
    onde = "no recorte" if recortada else "na imagem"
    if not textos:
        return (
            f"Nenhum texto encontrado {onde} de '{caminho}' ({largura}x{altura} px). Pode nao "
            "haver escrita nenhuma (um desenho puro, uma foto sem letras), a letra ser pequena "
            "demais para o motor, ou o recorte ter ficado apertado em cima do texto. Com 'regiao', "
            "isole a zona com folga - e, em duvida, leia a imagem inteira: sem 'regiao' o motor "
            "localiza sozinho toda a escrita."
        )
    medidas = [_caixa_em_percentagem(caixa, largura, altura, deslocamento) for caixa in caixas]
    trechos = list(zip(textos, medidas, notas))
    linhas = [
        f"  {nota * 100:5.1f}%  x {medida[0]:3.0f}..{medida[2]:3.0f}%  y {medida[1]:3.0f}..{medida[3]:3.0f}%"
        f"  {texto.strip()}"
        for texto, medida, nota in trechos[:MAX_TRECHOS]
    ]
    media = 100 * sum(notas) / len(notas)
    relato = [
        f"Texto lido {onde} de '{caminho}' ({largura}x{altura} px): {len(textos)} trecho(s).",
        "  conf.   caixa (em % da imagem)                                  escrita",
        *linhas,
    ]
    if len(trechos) > MAX_TRECHOS:
        relato.append(f"  (mais {len(trechos) - MAX_TRECHOS} trecho(s) nao mostrados)")
    relato.append(f"Confianca media: {media:.0f}%.")
    if media < CONFIANCA_BAIXA:
        relato.append(
            f"AVISO: confianca media de {media:.0f}% - leitura insegura. Confirme o texto na "
            "imagem antes de o usar: numa imagem gerada por IA (render, concept art) a escrita "
            "pode ser pseudo-texto, letras plausiveis que nao formam palavra nenhuma."
        )
    return "\n".join(relato)


def _caixa_em_percentagem(caixa, largura, altura, deslocamento):
    xs = [float(ponto[0]) + deslocamento[0] for ponto in caixa]
    ys = [float(ponto[1]) + deslocamento[1] for ponto in caixa]
    return (100 * min(xs) / largura, 100 * min(ys) / altura,
            100 * max(xs) / largura, 100 * max(ys) / altura)


def _leitura_duvidosa(leitura):
    textos = _lista(getattr(leitura, "txts", None))
    if not textos:
        return True
    notas = [float(nota) for nota in _lista(getattr(leitura, "scores", None))]
    return bool(notas) and (100 * sum(notas) / len(notas)) < CONFIANCA_BAIXA


def _relato_da_api(caminho_mostrado, caminho, largura, altura, deslocamento, recortada):
    from src.backend.services import deepseek_documentos

    resultado = deepseek_documentos.ocr(caminho, "rich_layout_recognition")
    paginas = resultado.get("pages") or []
    texto = "\n".join(str(pagina.get("text") or "") for pagina in paginas).strip()
    cortada = any(pagina.get("finish_reason") == "length" for pagina in paginas)
    onde = "no recorte" if recortada else "na imagem"
    if not texto:
        return (
            f"O OCR da API DeepSeek nao encontrou texto {onde} de '{caminho_mostrado}' "
            f"({largura}x{altura} px). Pode nao haver escrita, a letra ser pequena demais ou o "
            "ficheiro nao ser legivel."
        )
    largura_envio, altura_envio = _dimensoes_do_ficheiro(caminho)
    trechos = _trechos_dos_tokens(texto, largura_envio, altura_envio, largura, altura, deslocamento)
    linhas = [
        f"Texto lido pela API DeepSeek (OCR) {onde} de '{caminho_mostrado}' ({largura}x{altura} px): "
        f"{len(trechos) or 1} trecho(s)."
    ]
    if trechos:
        linhas.append("  caixa (em % da imagem)                                  escrita")
        for conteudo, caixa, tipo in trechos[:MAX_TRECHOS]:
            marca = f"({tipo}) " if tipo else ""
            linhas.append(f"  x {caixa[0]:3.0f}..{caixa[2]:3.0f}%  y {caixa[1]:3.0f}..{caixa[3]:3.0f}%  {marca}{conteudo}")
        if len(trechos) > MAX_TRECHOS:
            linhas.append(f"  (mais {len(trechos) - MAX_TRECHOS} trecho(s) nao mostrados)")
    elif _TOKEN_DE_CAIXA.search(texto.replace("｜", "|")):
        linhas.append("  (a API so detetou figuras, sem texto escrito para transcrever)")
    else:
        linhas.append("  (a API devolveu texto sem marcadores de caixa; texto abaixo)")
        linhas.append(texto[:MAX_TRECHOS * 120])
    if cortada:
        linhas.append("AVISO: o OCR da API marcou a pagina como CORTADA (finish_reason=length) - o texto pode estar incompleto.")
    return "\n".join(linhas)


def _trechos_dos_tokens(texto, largura_envio, altura_envio, largura, altura, deslocamento):
    limpo = texto.replace("｜", "|")
    marcas = list(_TOKEN_DE_CAIXA.finditer(limpo))
    achados = []
    for posicao, marca in enumerate(marcas):
        fim = marcas[posicao + 1].start() if posicao + 1 < len(marcas) else len(limpo)
        conteudo = re.sub(r"\s+", " ", limpo[marca.end():fim]).strip()
        if not conteudo:
            continue
        x1, y1, x2, y2 = (float(marca.group(i)) for i in range(2, 6))
        caixa = (
            100 * (deslocamento[0] + x1 * largura_envio / 1000) / largura,
            100 * (deslocamento[1] + y1 * altura_envio / 1000) / altura,
            100 * (deslocamento[0] + x2 * largura_envio / 1000) / largura,
            100 * (deslocamento[1] + y2 * altura_envio / 1000) / altura,
        )
        achados.append((conteudo, caixa, marca.group(1).strip()))
    return achados
