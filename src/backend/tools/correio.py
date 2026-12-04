import email
import email.header
import imaplib
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

from src.backend.services import cofre
from src.backend.tools.registry import register


@register(
    "tool_ler_email",
    "Le a caixa de entrada por IMAP com o cartao de categoria 'email' do cofre: as mensagens recentes, as que casam com um termo, ou o CODIGO de confirmacao que acabou de chegar. Nao marca nada como lido. LEIA O MANUAL: tool_manual('tool_ler_email').",
    {
        "acao": {
            "tipo": "STRING",
            "desc": "recentes | procurar | codigo",
            "enum": ["recentes", "procurar", "codigo"],
            "obrig": True,
        },
        "conta": {
            "tipo": "STRING",
            "desc": "id do cartao de email no cofre (ex: 'e_mail_principal'). Em branco usa o primeiro cartao de email.",
            "padrao": "",
        },
        "termo": {
            "tipo": "STRING",
            "desc": "Texto a casar no assunto, no remetente ou no corpo.",
            "padrao": "",
        },
        "remetente": {
            "tipo": "STRING",
            "desc": "Filtra pelo remetente (parte do endereco, ex: 'stripe').",
            "padrao": "",
        },
        "corpo": {
            "tipo": "INTEGER",
            "desc": "Quantos caracteres do corpo devolver por mensagem (padrao 240). Use 0 para o corpo INTEIRO - e o que precisa quando o email explica o que fazer (um link de confirmacao, um requisito do Stripe).",
            "padrao": 240,
        },
        "minutos": {
            "tipo": "INTEGER",
            "desc": "Janela para tras, em minutos (padrao 180).",
            "padrao": 180,
        },
        "limite": {
            "tipo": "INTEGER",
            "desc": "Quantas mensagens devolver (padrao 6, maximo 30).",
            "padrao": 6,
        },
        "caixa": {
            "tipo": "STRING",
            "desc": "Pasta do servidor (padrao INBOX).",
            "padrao": "",
        },
    },
)
def tool_ler_email(acao, conta="", termo="", remetente="", minutos=180, limite=6, caixa="", corpo=240):
    acao = (acao or "").strip().lower()
    if acao not in ("recentes", "procurar", "codigo"):
        return f"ERRO: acao desconhecida '{acao}'. Use recentes, procurar ou codigo."
    entrada, erro = _cartao(conta)
    if erro:
        return erro
    conexao, erro = _abrir(entrada)
    if erro:
        return erro
    try:
        achadas, erro = _recolher(conexao, caixa, _minutos(minutos), _limite(limite))
    finally:
        try:
            conexao.logout()
        except Exception:
            pass
    if erro:
        return erro
    casadas = [
        (quando, mensagem) for quando, mensagem in achadas
        if _casa(mensagem, termo, remetente)
    ]
    if acao == "codigo":
        return _responder_codigo(casadas, termo, remetente)
    if not casadas:
        return _sem_resultado(entrada, termo, remetente, minutos)
    if acao == "procurar":
        return _responder_lista(casadas, com_previa=True, corpo=corpo)
    return _responder_lista(casadas, com_previa=False, corpo=corpo)


def _limite(valor):
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return 6
    return max(1, min(30, numero))


def _minutos(valor):
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return 180
    return max(1, min(60 * 24 * 30, numero))


def _cartao(conta):
    alvo = (conta or "").strip().lower()
    if alvo:
        entrada = cofre.obter(alvo, revelar=True)
        if not entrada:
            return None, f"ERRO: nao ha cartao '{alvo}' no cofre."
        if (entrada.get("categoria") or "") != "email":
            return None, (
                f"ERRO: '{alvo}' e um cartao de '{(entrada.get('categoria') or '')}', "
                "nao de email - a leitura da caixa usa os campos endereco, senha_imap e servidor_imap."
            )
        return entrada, ""
    for resumido in cofre.listar(revelar=False, detalhe=True) or []:
        if (resumido.get("categoria") or "") == "email":
            entrada = cofre.obter(resumido.get("id"), revelar=True)
            if entrada:
                return entrada, ""
    return None, (
        "ERRO: o cofre nao tem nenhum cartao de email. Crie um em Configuracoes -> Cofre, "
        "categoria 'Email', com endereco, senha_imap (app password) e servidor_imap."
    )


def _servidor(texto):
    """'imap.gmail.com:993 (SSL)' -> ('imap.gmail.com', 993)."""
    achado = re.match(r"^\s*([a-z0-9.\-]+)\s*(?::\s*(\d+))?", (texto or "").strip().lower())
    if not achado:
        return "", 993
    return achado.group(1), (int(achado.group(2)) if achado.group(2) else 993)


def _abrir(entrada):
    campos = entrada.get("campos") or {}
    endereco = (campos.get("endereco") or campos.get("email_de_busca") or "").strip()
    senha = (campos.get("senha_imap") or "").strip()
    host, porta = _servidor(campos.get("servidor_imap"))
    faltam = []
    if not endereco:
        faltam.append("endereco")
    if not senha:
        faltam.append("senha_imap (app password)")
    if not host:
        faltam.append("servidor_imap (ex: imap.gmail.com)")
    if faltam:
        return None, (
            f"ERRO: ao cartao '{entrada.get('id')}' falta " + ", ".join(faltam)
            + ". Sem isso nao ha como abrir a caixa."
        )
    try:
        conexao = imaplib.IMAP4_SSL(host, porta, timeout=25)
    except Exception as e:
        return None, f"ERRO: nao consegui ligar a {host}:{porta} - {e}"
    try:
        conexao.login(endereco, senha)
    except imaplib.IMAP4.error as e:
        return None, (
            f"ERRO: o servidor recusou o login de {endereco} - {e}. "
            "No Gmail a senha_imap tem de ser uma App Password de 16 letras, nunca a senha da conta."
        )
    return conexao, ""


def _recolher(conexao, caixa, minutos, limite):
    pasta = (caixa or "").strip() or "INBOX"
    status, _ = conexao.select(pasta, readonly=True)
    if status != "OK":
        return None, f"ERRO: o servidor nao abriu a pasta '{pasta}'."
    desde = datetime.now(timezone.utc) - timedelta(days=minutos // 1440 + 1)
    status, dados = conexao.search(None, "SINCE", desde.strftime("%d-%b-%Y"))
    if status != "OK":
        return None, "ERRO: a busca no servidor falhou."
    corte = datetime.now(timezone.utc) - timedelta(minutes=minutos)
    achadas = []
    for numero in reversed((dados[0] or b"").split()):
        if len(achadas) >= limite:
            break
        status, bruto = conexao.fetch(numero, "(BODY.PEEK[])")
        if status != "OK" or not bruto or not isinstance(bruto[0], tuple):
            continue
        mensagem = email.message_from_bytes(bruto[0][1])
        quando = _quando(mensagem)
        if quando is not None and quando < corte:
            continue
        achadas.append((quando, mensagem))
    return achadas, ""


def _quando(mensagem):
    try:
        data = parsedate_to_datetime(mensagem.get("Date") or "")
    except (TypeError, ValueError):
        return None
    if data is None:
        return None
    if data.tzinfo is None:
        return data.replace(tzinfo=timezone.utc)
    return data


def _cabecalho(mensagem, nome):
    bruto = mensagem.get(nome) or ""
    partes = []
    for texto, codificacao in email.header.decode_header(bruto):
        if isinstance(texto, bytes):
            partes.append(texto.decode(codificacao or "utf-8", "replace"))
        else:
            partes.append(texto)
    return " ".join(partes).strip()


def _texto(parte):
    bruto = parte.get_payload(decode=True) or b""
    try:
        return bruto.decode(parte.get_content_charset() or "utf-8", "replace")
    except (LookupError, AttributeError):
        return bruto.decode("utf-8", "replace")


def _sem_tags(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def _corpo(mensagem):
    if mensagem.is_multipart():
        for parte in mensagem.walk():
            if parte.get_content_type() == "text/plain":
                try:
                    return _texto(parte)
                except Exception:
                    continue
        for parte in mensagem.walk():
            if parte.get_content_type() == "text/html":
                try:
                    return _sem_tags(_texto(parte))
                except Exception:
                    continue
        return ""
    if mensagem.get_content_type() == "text/html":
        return _sem_tags(_texto(mensagem))
    return _texto(mensagem)


def _casa(mensagem, termo, remetente):
    procurado = (termo or "").strip().lower()
    de = (remetente or "").strip().lower()
    if de and de not in _cabecalho(mensagem, "From").lower():
        return False
    if not procurado:
        return True
    alvos = [_cabecalho(mensagem, "Subject"), _cabecalho(mensagem, "From"), _corpo(mensagem)]
    return any(procurado in (alvo or "").lower() for alvo in alvos)


_PISTAS = re.compile(r"c[oó]digo|code|verifica|confirma|confirmation|otp|\bpin\b|token", re.I)
_CODIGO = re.compile(r"\b(?=[A-Z0-9]*[0-9])[A-Z0-9]{4,8}\b")


def _codigo_do_corpo(texto):
    """O codigo mais proximo de uma palavra que o anuncia; sem ela, a primeira sequencia valida."""
    linhas = [linha.strip() for linha in (texto or "").splitlines() if linha.strip()]
    for indice, linha in enumerate(linhas):
        if not _PISTAS.search(linha):
            continue
        for vizinha in linhas[max(0, indice - 1): indice + 4]:
            achado = _CODIGO.search(vizinha)
            if achado:
                return achado.group(0)
    achado = _CODIGO.search(texto or "")
    return achado.group(0) if achado else ""


def _data(quando):
    if quando is None:
        return "?"
    return quando.astimezone().strftime("%d/%m %H:%M")


def _cortar_corpo(texto, quantos):
    """Devolve o corpo pedido: 0 = inteiro, senao corta com marca do quanto falta.

    A previa curta serve para LISTAR; quando o email explica o que fazer (um link
    de confirmacao, o requisito do Stripe, o que falta no payout) o agente precisa
    do texto todo - e sem isto ele tem de revelar a senha do IMAP e ler por
    imaplib, o que poe o segredo no contexto sem necessidade.
    """
    try:
        limite = int(quantos)
    except (TypeError, ValueError):
        limite = 240
    if limite <= 0 or len(texto) <= limite:
        return texto
    faltam = len(texto) - limite
    return f"{texto[:limite]} ... (+{faltam} caracteres; repita com corpo=0 para ler tudo)"


def _responder_lista(casadas, com_previa, corpo=240):
    linhas = []
    for indice, (quando, mensagem) in enumerate(casadas, start=1):
        linhas.append(
            f"[{indice}] {_data(quando)} · {_cabecalho(mensagem, 'From')}\n"
            f"    {_cabecalho(mensagem, 'Subject') or '(sem assunto)'}"
        )
        if com_previa:
            texto = re.sub(r"\s+", " ", _corpo(mensagem)).strip()
            if texto:
                linhas.append("    " + _cortar_corpo(texto, corpo))
    return "\n".join(linhas) + "\n\n(so de leitura: nada foi marcado como lido)"


def _responder_codigo(casadas, termo, remetente):
    for quando, mensagem in casadas:
        codigo = _codigo_do_corpo(_corpo(mensagem))
        if not codigo:
            continue
        return (
            f"CODIGO: {codigo}\n"
            f"  de: {_cabecalho(mensagem, 'From')}\n"
            f"  assunto: {_cabecalho(mensagem, 'Subject') or '(sem assunto)'}\n"
            f"  recebido: {_data(quando)}\n"
            f"  (a mensagem continua NAO LIDA)"
        )
    filtro = " e ".join(
        [f"termo='{termo}'" for termo in [termo] if termo]
        + [f"remetente='{remetente}'" for remetente in [remetente] if remetente]
    ) or "sem filtro"
    return (
        f"Nenhum codigo em {len(casadas)} mensagem(ns) recente(s) ({filtro}). "
        "Se o email acabou de chegar, tente de novo com minutos=10; se nada aparecer, "
        "confirme que o cartao do cofre aponta para a caixa certa (campo endereco)."
    )


def _sem_resultado(entrada, termo, remetente, minutos):
    filtro = []
    if termo:
        filtro.append(f"termo='{termo}'")
    if remetente:
        filtro.append(f"remetente='{remetente}'")
    return (
        f"Nenhuma mensagem nos ultimos {minutos} minutos em '{entrada.get('id')}'"
        + (f" com {' e '.join(filtro)}" if filtro else "")
        + ". Aumente 'minutos' (ex: 1440 para um dia) ou tire o filtro."
    )
