import json
import os
import shutil
import tempfile
import threading
import time

from src.backend.config import caminho_data

SETTINGS_PATH = caminho_data("settings.json")

DEFAULT_SETTINGS = {
    "terminal": {"shell": ""},
    "deepseek": {"api_key": "", "enabled": False},
    "gemini": {
        "mode": "studio",
        "studio_api_key": "",
        "vertex_json_name": "",
        "vertex_json": None,
        "project_id": "",
        "location": "global",
        "enabled": False,
    },
    "tavily": {"api_key": "", "enabled": False},
    "busca": {"provedor": "auto"},
    "imagens": {"premium": False},
    "videos": {"ativo": False, "api_key": "", "modelo": ""},
    "projeto": {"ultima_pasta": ""},
    "interface": {"zoom": 1},
    "git": {"automatico": True, "automatico_escolhido": False},
    "preview": {"abas_fixadas": []},
    "depurador": {"asan": False},
    "gpu": {"local": True},
    "dados": {"usar_preferencias": True, "usar_glossario": True},
}

def gpu_local():
    """Liga o OCR, a visao e os embeddings a placa de video.

    Desligado, tudo corre na CPU: mais lento, mas o processo deixa de segurar o
    contexto CUDA (medido a 2026-12-07: 3,3 GB de VRAM presos durante toda a vida
    do processo, mesmo ocioso)."""
    return bool((load_settings().get("gpu") or {}).get("local", True))

def definir_gpu_local(ligado):
    atualizar_settings({"gpu": {"local": bool(ligado)}})
    try:
        from src.backend.services import aceleracao

        aceleracao.esquecer()
    except Exception:
        pass
    return gpu_local()

def _deep_merge(base, extra):
    for chave, valor in (extra or {}).items():
        if isinstance(valor, dict) and isinstance(base.get(chave), dict):
            _deep_merge(base[chave], valor)
        else:
            base[chave] = valor
    return base

def load_settings():
    """Le as configuracoes, caindo na copia de seguranca quando o ficheiro esta partido.

    A escrita e atomica (tmp + replace), mas o processo pode morrer a meio de uma
    gravacao antiga: sem a copia, um JSON truncado devolvia os defaults e o
    salvamento seguinte gravava por cima das chaves ja configuradas.
    """
    dados = json.loads(json.dumps(DEFAULT_SETTINGS))
    persistido = {}
    for caminho in (SETTINGS_PATH, SETTINGS_PATH + ".bak"):
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                lido = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError, ValueError):
            continue
        if isinstance(lido, dict):
            persistido = lido
            break
    _deep_merge(dados, persistido)
    return dados

_TENTATIVAS_DE_SUBSTITUICAO = 12
_ESPERA_TOTAL_SEGUNDOS = 0.5

def _escrever_temporario(texto):
    """Temporario de nome UNICO ao lado do settings.json.

    O nome era fixo (`settings.json.tmp`): duas escritas em processos
    diferentes - esta e a do Electron (main.js grava o zoom no mesmo
    ficheiro) - caiam no mesmo caminho e a segunda apanhava WinError 32.
    """
    pasta = os.path.dirname(SETTINGS_PATH) or "."
    descritor, caminho = tempfile.mkstemp(prefix="settings.", suffix=".tmp", dir=pasta)
    try:
        with os.fdopen(descritor, "w", encoding="utf-8") as f:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
    except OSError:
        try:
            os.remove(caminho)
        except OSError:
            pass
        raise
    return caminho

def _gravar_settings(dados):
    """Grava as configuracoes sem depender de o ficheiro estar livre no instante.

    MEDIDO a 2026-12-08 (o 500 em /api/set_folder): no Windows o os.replace so'
    passa se ninguem tiver o settings.json aberto - o open() do Python nao
    partilha a remocao - e o leque de leitores e' largo: gpu_local,
    pasta_anexada, git_automatico e provedor_de_busca sao chamados a cada
    pedido, e o processo do Electron le e escreve o mesmo ficheiro. Reproduzido
    com as funcoes reais: 32 PermissionError (WinError 5 e 32) em 6 segundos de
    leituras concorrentes. Nada estava errado com os dados - a escrita e' que
    era refem do instante. Agora: temporario unico, substituicao com novas
    tentativas e, se todas falharem, escrita por cima (nao atomica, mas o valor
    nao se perde nem vira 500).
    """
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    if os.path.isfile(SETTINGS_PATH):
        try:
            shutil.copyfile(SETTINGS_PATH, SETTINGS_PATH + ".bak")
        except OSError:
            pass
    texto = json.dumps(dados, ensure_ascii=False, indent=2)
    temporario = _escrever_temporario(texto)
    ultimo_erro = None
    espera = _ESPERA_TOTAL_SEGUNDOS / _TENTATIVAS_DE_SUBSTITUICAO / 2
    try:
        for tentativa in range(_TENTATIVAS_DE_SUBSTITUICAO):
            try:
                os.replace(temporario, SETTINGS_PATH)
                return dados
            except OSError as erro:
                ultimo_erro = erro
                if tentativa + 1 < _TENTATIVAS_DE_SUBSTITUICAO:
                    time.sleep(espera * (1 + (tentativa % 3)))
    finally:
        if os.path.exists(temporario):
            try:
                os.remove(temporario)
            except OSError:
                pass
    for tentativa in range(3):
        try:
            with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
                f.write(texto)
                f.flush()
                os.fsync(f.fileno())
            print(f"[settings] substituicao recusada ({ultimo_erro}); gravado por cima")
            return dados
        except OSError as erro:
            ultimo_erro = erro
            if tentativa < 2:
                time.sleep(espera)
    raise ultimo_erro

_TRAVA_DE_GRAVACAO = threading.Lock()

def atualizar_settings(parcial):
    """Merge parcial no disco SEM resetar os clientes de IA.

    Usar para preferencias que nao mexem em credenciais (ex: shell do
    terminal). Gravar pelo modulo de IA derrubaria os clientes a cada clique.

    MEDIDO a 2026-12-02: dois cliques em icones diferentes no mesmo instante
    corriam dois ler-juntar-gravar ao mesmo tempo e o segundo apagava o
    primeiro (o Flask atende em threads). A trava serializa - o que se perde
    e' so a espera de um milissegundo."""
    with _TRAVA_DE_GRAVACAO:
        dados = load_settings()
        _deep_merge(dados, parcial or {})
        return _gravar_settings(dados)

def git_automatico():
    """Modo automatico: a cada rodada o agente guarda o ponto sem o utilizador pedir."""
    return bool((load_settings().get("git") or {}).get("automatico"))

def definir_git_automatico(ligado):
    atualizar_settings({"git": {"automatico": bool(ligado), "automatico_escolhido": True}})
    return git_automatico()

def migrar_automatico_padrao():
    """Uma so vez: o interruptor passou a nascer ligado; quem nunca o tocou fica ligado."""
    git = load_settings().get("git") or {}
    if git.get("automatico_escolhido"):
        return False
    atualizar_settings({"git": {"automatico": True, "automatico_escolhido": True}})
    return True

def asan_ligado():
    """Liga o build instrumentado (AddressSanitizer) ao depurar C++."""
    return bool((load_settings().get("depurador") or {}).get("asan"))

def pasta_anexada():
    """Se a pasta do projeto deve ser reaberta sozinha no arranque.

    A chave nasce ausente: quem ja tinha uma pasta guardada antes de ela
    existir continua a reabri-la. So a escolha explicita de desanexar muda
    o comportamento, e essa escolha fica gravada em `pasta_anexada`."""
    projeto = load_settings().get("projeto") or {}
    if "pasta_anexada" in projeto:
        return bool(projeto.get("pasta_anexada"))
    return bool(str(projeto.get("ultima_pasta") or "").strip())

def imagem_premium():
    """O icone da imagem ligado: o Google entra antes do Cloudflare."""
    return bool((load_settings().get("imagens") or {}).get("premium"))

def video_ativo():
    """O icone do video ligado, com chave do fal.ai configurada."""
    videos = load_settings().get("videos") or {}
    return bool(videos.get("ativo")) and bool(str(videos.get("api_key") or "").strip())

PROVEDORES_DE_BUSCA = ("auto", "tavily", "deepseek")

def provedor_de_busca():
    """Provedor da busca na web: tavily, deepseek ou auto (Tavily primeiro, DeepSeek como rede)."""
    valor = str((load_settings().get("busca") or {}).get("provedor") or "auto").strip().lower()
    return valor if valor in PROVEDORES_DE_BUSCA else "auto"

def definir_provedor_de_busca(valor):
    valor = str(valor or "auto").strip().lower()
    if valor not in PROVEDORES_DE_BUSCA:
        raise ValueError(f"provedor de busca invalido: {valor!r}")
    atualizar_settings({"busca": {"provedor": valor}})
    return valor

_CHAVES_PRESERVADAS = ("api_key", "studio_api_key")

def _manter_chaves_vazias(antigo, novo):
    """Chave vazia no pedido nao apaga a que ja esta gravada.

    O formulario envia o valor que tem no campo; uma leitura atrasada, ou um
    clique antes de as chaves chegarem do servidor, mandava '' e apagava tudo.
    Para trocar a chave basta escrever a nova; para a remover, `limpar_chaves`.
    """
    if not isinstance(antigo, dict) or not isinstance(novo, dict):
        return
    for bloco, valores in novo.items():
        if not isinstance(valores, dict):
            continue
        anteriores = antigo.get(bloco)
        if not isinstance(anteriores, dict):
            continue
        for chave in _CHAVES_PRESERVADAS:
            if chave in valores and not str(valores.get(chave) or "").strip():
                guardada = str(anteriores.get(chave) or "").strip()
                if guardada:
                    valores[chave] = anteriores[chave]

def save_settings(dados):
    with _TRAVA_DE_GRAVACAO:
        return _save_settings_travado(dados)

def _save_settings_travado(dados):
    anteriores = load_settings()
    dados = dados or {}
    if not dados.get("limpar_chaves"):
        _manter_chaves_vazias(anteriores, dados)
    dados.pop("limpar_chaves", None)
    dados = _deep_merge(anteriores, dados)

    gemini = dados.get("gemini") or {}
    vertex_json = gemini.get("vertex_json")
    if isinstance(vertex_json, dict):
        gemini["project_id"] = vertex_json.get("project_id") or gemini.get("project_id", "")
        if not gemini.get("vertex_json_name"):
            gemini["vertex_json_name"] = (gemini.get("project_id") or "conta_servico") + ".json"

    _gravar_settings(dados)

    from src.backend.ai.deepseek import reset_deepseek_client
    from src.backend.ai.gemini import reset_gemini_client
    reset_deepseek_client()
    reset_gemini_client()

    return dados
