
import os
from src.backend.config import APP_ROOT, DATA_DIR, carregar_env

PORTA_DO_SERVIDOR = 5000

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "4")

carregar_env()

from src.backend.services.aceleracao import (
    aquecer_em_segundo_plano as _aquecer_cudnn,
    iniciar_preparacao as _iniciar_runtime_cuda,
)

_iniciar_runtime_cuda()

import sys
import logging

from flask import cli

from src.backend.memory.vector import preaquecer_mempalace
from src.backend.services.persistencia import limpar_temporarios_orfaos
from src.backend.services.arranque import registar_arranque
from src.backend.services.aquecimento import aquecer_contexto_do_turno
from src.backend.services.envio_automatico import iniciar_vigia_do_envio
from src.backend.services.despertador import iniciar_vigia as iniciar_vigia_do_despertador
from src.backend.services.persistente import retomar_no_arranque as retomar_modo_persistente
from src.backend.services.vigia_janelas import iniciar_vigia as iniciar_vigia_de_janelas
from src.backend.services.session import pasta_session_logs_em
from src.backend.services.settings import migrar_automatico_padrao
from src.backend.tools.registry import carregar_ferramentas_em_segundo_plano
from src.backend.routes.static import static_bp
from src.backend.routes.chat import chat_bp
from src.backend.routes.terminal import terminal_bp
from src.backend.routes.editor import editor_bp
from src.backend.routes.files import files_bp
from src.backend.routes.session import session_bp
from src.backend.routes.git_panel import git_bp
from src.backend.routes.settings import settings_bp
from src.backend.routes.cofre import cofre_bp
from src.backend.routes.projeto import projeto_bp
from src.backend.routes.viewer import viewer_bp
from src.backend.routes.despertador import despertador_bp
from src.backend.routes.persistente import persistente_bp
from src.backend.routes.mcp import mcp_bp
from src.backend.routes.uso_dados import uso_dados_bp
from src.backend.routes.memorias import memorias_bp
from src.backend.routes.conectores import conectores_bp

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8")
        except Exception:
            pass

from src.backend.extensions import app, socketio

from flask import request as _request
from src.backend.state import ligar_workspace as _ligar_workspace

_CABECALHO_DO_WORKSPACE = "X-Axio-Workspace"


@app.before_request
def _prender_workspace_do_pedido():
    """Cada pedido trabalha no workspace que o pediu.

    A janela manda a chave no cabecalho; sem ela (o caso de sempre, uma area de
    trabalho so) o pedido cai no principal. E o que deixa duas areas abertas ao
    mesmo tempo sem uma ver os arquivos da outra.
    """
    _ligar_workspace(_request.headers.get(_CABECALHO_DO_WORKSPACE) or "principal")


app.register_blueprint(static_bp)
app.register_blueprint(chat_bp)
app.register_blueprint(terminal_bp)
app.register_blueprint(editor_bp)
app.register_blueprint(files_bp)
app.register_blueprint(session_bp)
app.register_blueprint(git_bp)
app.register_blueprint(settings_bp)
app.register_blueprint(cofre_bp)
app.register_blueprint(projeto_bp)
app.register_blueprint(viewer_bp)
app.register_blueprint(despertador_bp)
app.register_blueprint(persistente_bp)
app.register_blueprint(mcp_bp)
app.register_blueprint(uso_dados_bp)
app.register_blueprint(memorias_bp)
app.register_blueprint(conectores_bp)

log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)
cli.show_server_banner = lambda *args: None

if __name__ == '__main__':
    registar_arranque()
    recolhidos = limpar_temporarios_orfaos([DATA_DIR, pasta_session_logs_em(APP_ROOT)])
    if recolhidos:
        print(f"[limpeza] {recolhidos} temporario(s) orfao(s) de escrita recolhido(s)")
    migrar_automatico_padrao()
    preaquecer_mempalace()
    aquecer_contexto_do_turno(PORTA_DO_SERVIDOR)
    iniciar_vigia_do_envio()
    iniciar_vigia_do_despertador()
    iniciar_vigia_de_janelas()
    from src.backend.services.aquecimento import depois_do_arranque as _depois_do_arranque_persistente
    _depois_do_arranque_persistente(PORTA_DO_SERVIDOR, retomar_modo_persistente, espera=2.0, nome="persistente-retomada")
    carregar_ferramentas_em_segundo_plano(PORTA_DO_SERVIDOR)
    from src.backend.services.cena import aquecer_a_cena as _aquecer_a_cena
    _aquecer_a_cena(PORTA_DO_SERVIDOR)
    from src.backend.services.unreal_log import marcar as _marcar_log_do_unreal
    _marcar_log_do_unreal()
    from src.backend.services.uso_dados import aquecer_em_segundo_plano as _aquecer_uso_de_dados
    _aquecer_uso_de_dados(PORTA_DO_SERVIDOR)
    _aquecer_cudnn(PORTA_DO_SERVIDOR)
    socketio.run(app, port=PORTA_DO_SERVIDOR, debug=False, allow_unsafe_werkzeug=True)