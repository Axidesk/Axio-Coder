import { state } from './state.js';
import { state as chatState } from '../chat/state.js';
import { definirPastaDaArea } from '../chat/files.js';
import { limparAbasDaArea, restaurarAbasDoPreview } from './preview_abas.js';
import { ordenarPorChaves, tornarAbasArrastaveis } from './arrastar_abas.js';
import { renderImagePreviews } from '../chat/attach.js';
import { setView } from './explorer.js';

const CABECALHO = 'X-Axio-Workspace';
const ELEMENTOS_DA_CENA = ['chat-inner-left', 'chat-inner-right', 'current-logs-wrapper', 'history-logs-wrapper', 'files-list-container', 'code-view-container', 'files-list-container-history', 'code-view-container-history', 'term-cards'];
const ELEMENTOS_DE_ESTADO = ['lbl-metrics', 'btn-send', 'col-3-title', 'col-3-title-history'];
const ELEMENTOS_TRANSITORIOS = ['lbl-executing'];
const TITULOS_DE_ARQUIVO = ['col-3-title', 'col-3-title-history'];
const TEXTO_INICIAL_DOS_TITULOS = {};
const COLUNAS_2 = ['panel-col-2', 'panel-col-2-history'];
const TIPOS_GLOBAIS = new Set([
    'files_changed', 'despertador', 'envio',
    'debug_stop', 'debug_estado', 'debug_fim',
    'error', 'reinicio_da_interface',
]);
const CHAVE_GUARDADA = 'axio-workspaces';
const PRINCIPAL = 'principal';
const NOME_DE_PARTIDA = 'Novo projeto';
const BASE = {
    isGenerating: false, currentTurnId: null, currentTurnLogs: [], currentTurnSummary: '',
    isShowingSessionHistory: false, sessionHistoryList: [], sessionHistoryLoaded: false,
    sessionDetailCache: {}, sessionLogArquivo: '', sessionIndiceEmCurso: null,
    sessionIndiceEtag: '', mapaRodadasPorSessao: null,
    commitsDosTurnos: {}, commitsPorSubir: [], porSubirTruncado: false, porSubirLido: false,
    porSubirEmCurso: null, temRemotoGit: false, gitRemoto: '', versoesGit: null, versoesEmCurso: null,
    currentCheckpointId: null, checkpointRestoredAt: 0, restoreEvents: [],
    currentViewingTools: [], currentViewingThoughts: [], currentViewingQuestions: [],
    isShowingTools: false, isShowingGit: false, isShowingThoughts: false, isShowingQuestions: false,
    thoughtsExpanded: false, currentActiveFileBalloonHtml: '', undoRedoFiles: [], currentUndoFile: null,
    currentFileDataRef: null, isEyeMode: false, currentOpenedDiff: null,
    codigoDoHistoricoNoEditor: false, vistaDocAtual: 'chat', currentViewingAiResponse: '',
    areaDoTurnoDoEstado: '', ultimoUsoContexto: null,
    attachedImages: [], imageCounter: 1, currentSelectedHistoryGroup: null,
    currentSelectedHistoryEl: null,
};
const CHAVES_DO_ESTADO = Object.keys(BASE);

let areas = [];
let ativa = PRINCIPAL;
const cenas = {};
const pendentes = {};
let fetchOriginal = null;
let emTroca = false;
let aplicandoCena = false;
let areasComAgente = new Set();

function basename(caminho) {
    const partes = String(caminho || '').replace(/\\/g, '/').split('/').filter(Boolean);
    return partes.length ? partes[partes.length - 1] : '';
}

function normalizar(caminho) {
    return String(caminho || '').replace(/\//g, '\\').replace(/\\+$/, '').toLowerCase();
}

function copiarValor(valor) {
    if (Array.isArray(valor)) return valor.slice();
    if (valor instanceof Set) return new Set(valor);
    if (valor instanceof Map) return new Map(valor);
    if (valor && typeof valor === 'object' && Object.getPrototypeOf(valor) === Object.prototype) {
        return Object.assign({}, valor);
    }
    return valor;
}

function fotoDoEstado() {
    const foto = {};
    CHAVES_DO_ESTADO.forEach(k => { foto[k] = copiarValor(chatState[k]); });
    return foto;
}

function aplicarEstado(foto) {
    const origem = foto || BASE;
    CHAVES_DO_ESTADO.forEach(k => { chatState[k] = copiarValor(origem[k]); });
}

function fotoDosElementos() {
    const foto = {};
    ELEMENTOS_DE_ESTADO.forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        foto[id] = { html: el.innerHTML, titulo: el.title || '', desativado: !!el.disabled, caminho: el.dataset.caminhoExplorer || '' };
    });
    return foto;
}

function aplicarElementos(foto) {
    ELEMENTOS_DE_ESTADO.forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        const guardado = (foto && foto[id]) || null;
        const partida = TITULOS_DE_ARQUIVO.includes(id) ? (TEXTO_INICIAL_DOS_TITULOS[id] || '') : '';
        el.innerHTML = guardado ? guardado.html : partida;
        el.title = guardado ? guardado.titulo : '';
        if ('disabled' in el) el.disabled = guardado ? guardado.desativado : false;
        if (TITULOS_DE_ARQUIVO.includes(id)) religarTituloAoArquivo(el, guardado ? guardado.caminho : '');
    });
    ELEMENTOS_TRANSITORIOS.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.textContent = '';
    });
}

function religarTituloAoArquivo(titulo, caminho) {
    if (!titulo) return;
    if (caminho) titulo.dataset.caminhoExplorer = caminho;
    else delete titulo.dataset.caminhoExplorer;
    titulo.onclick = caminho
        ? () => {
            const wv = window.WorkspaceView;
            if (wv && typeof wv.revealAndSelectFile === 'function') wv.revealAndSelectFile(caminho);
        }
        : null;
}

function lerEstadoDoTurno() {
    const gancho = window.__axioEstadoDoTurno;
    return gancho && typeof gancho.ler === 'function' ? gancho.ler() : null;
}

function aplicarEstadoDoTurno(foto) {
    const gancho = window.__axioEstadoDoTurno;
    if (gancho && typeof gancho.por === 'function') gancho.por(foto || {});
}

function marcarTurnoDaArea(chave, turnId) {
    if (!chave || !turnId) return;
    if (chave === ativa) {
        chatState.currentTurnId = turnId;
        chatState.isGenerating = true;
        window.currentRoundStartedAt = Date.now();
        return;
    }
    const cena = cenas[chave] || (cenas[chave] = {});
    cena.turnoPendente = turnId;
}

function pastaViva() {
    const rotulo = document.getElementById('lbl-folder');
    return rotulo ? (rotulo.textContent || '').trim() : '';
}

function ponteElectron() {
    try {
        const { ipcRenderer } = window.require('electron');
        return ipcRenderer || null;
    } catch (e) {
        return null;
    }
}

function pastaNoTemporario(pasta) {
    const alvo = normalizar(pasta);
    if (!alvo) return false;
    let raiz = '';
    try {
        raiz = normalizar(require('os').tmpdir());
    } catch (e) {
        return false;
    }
    return !!raiz && (alvo === raiz || alvo.startsWith(raiz + '\\'));
}

function nomeDaArea(area) {
    if (!area) return NOME_DE_PARTIDA;
    if (area.pasta) return basename(area.pasta);
    return area.nome || NOME_DE_PARTIDA;
}

function desembrulharGuardado(bruto) {
    let dados = bruto;
    for (let i = 0; i < 3 && dados && !Array.isArray(dados.areas) && dados.areas && typeof dados.areas === 'object'; i++) {
        dados = dados.areas;
    }
    return dados;
}

function lerGuardado() {
    try {
        const bruto = desembrulharGuardado(JSON.parse(localStorage.getItem(CHAVE_GUARDADA) || 'null'));
        if (bruto && Array.isArray(bruto.areas) && bruto.areas.length) {
            areas = bruto.areas
                .filter(a => a && a.chave)
                .map(a => ({ chave: a.chave, nome: a.nome || '', pasta: a.pasta || '', rascunho: a.rascunho || '' }));
            ativa = bruto.ativa && areas.some(a => a.chave === bruto.ativa) ? bruto.ativa : areas[0].chave;
        }
    } catch (e) {
        areas = [];
    }
    if (!areas.some(a => a.chave === PRINCIPAL)) {
        areas.unshift({ chave: PRINCIPAL, nome: '', pasta: '' });
    }
    if (!areas.some(a => a.chave === ativa)) ativa = PRINCIPAL;
}

function guardar() {
    try {
        localStorage.setItem(CHAVE_GUARDADA, JSON.stringify({ areas, ativa }));
    } catch (e) {
        enviarListaAoBackend();
        return;
    }
    enviarListaAoBackend();
}

let copiaDaListaPronta = false;

function enviarListaAoBackend() {
    if (!copiaDaListaPronta) return;
    try {
        fetch('/api/workspaces/guardar', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ areas, ativa }),
            __area: PRINCIPAL,
        }).catch(() => {});
    } catch (e) {
        return;
    }
}

function temOutraAreaComPasta() {
    return areas.some(a => a && a.chave !== PRINCIPAL && a.pasta);
}

async function restaurarDoBackend() {
    if (temOutraAreaComPasta()) return false;
    let dados = null;
    try {
        const resposta = await fetch('/api/workspaces', { __area: PRINCIPAL });
        if (!resposta.ok) return null;
        dados = await resposta.json();
    } catch (e) {
        return null;
    }
    const salvo = dados && dados.guardado;
    const lista = salvo && Array.isArray(salvo.areas) ? salvo.areas : [];
    const outras = lista
        .filter(a => a && a.chave && a.chave !== PRINCIPAL && a.pasta)
        .map(a => ({ chave: a.chave, nome: a.nome || basename(a.pasta), pasta: a.pasta, rascunho: '' }));
    if (!outras.length) return false;
    const principalSalvo = lista.find(a => a && a.chave === PRINCIPAL) || null;
    const principal = areaDe(PRINCIPAL) || { chave: PRINCIPAL, nome: '', pasta: '', rascunho: '' };
    if (principalSalvo && principalSalvo.pasta && !principal.pasta) {
        principal.pasta = principalSalvo.pasta;
        principal.nome = principalSalvo.nome || basename(principalSalvo.pasta);
    }
    areas = [principal].concat(outras);
    ativa = salvo.ativa && areas.some(a => a.chave === salvo.ativa) ? salvo.ativa : PRINCIPAL;
    guardar();
    desenhar();
    aplicarPastaDaArea(ativa);
    return true;
}

function areaDe(chave) {
    return areas.find(a => a.chave === chave) || null;
}

function donoDoPedido() {
    return ativa;
}

function instalarFetch() {
    if (fetchOriginal) return;
    fetchOriginal = window.fetch.bind(window);
    window.fetch = (entrada, opcoes) => {
        const copia = Object.assign({}, opcoes || {});
        const dono = copia.__area || donoDoPedido();
        delete copia.__area;
        if (dono && dono !== PRINCIPAL && typeof entrada === 'string') {
            const cabecalhos = new Headers(copia.headers || {});
            cabecalhos.set(CABECALHO, dono);
            copia.headers = cabecalhos;
        }
        return fetchOriginal(entrada, copia);
    };
}

function desenhar() {
    const barra = document.getElementById('ws-barra');
    const lista = document.getElementById('ws-abas');
    if (!barra || !lista) return;
    lista.innerHTML = '';
    barra.classList.toggle('hidden', areas.length < 2);
    areas.forEach(area => {
        const aba = document.createElement('div');
        aba.className = 'ws-aba' + (area.chave === ativa ? ' ativa' : '');
        aba.dataset.id = area.chave;
        const rotulo = nomeDaArea(area);
        aba.title = area.pasta || rotulo;
        const nome = document.createElement('span');
        nome.className = 'ws-aba-nome';
        nome.textContent = rotulo;
        if (areas.length > 1) {
            const fechar = document.createElement('button');
            fechar.type = 'button';
            fechar.className = 'ws-aba-fechar';
            fechar.title = 'Fechar área de trabalho';
            fechar.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" class="h-3 w-3" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
            fechar.addEventListener('click', (e) => {
                e.stopPropagation();
                fecharArea(area.chave);
            });
            aba.appendChild(fechar);
        }
        aba.appendChild(nome);
        desenharBolinhaDeAgente(aba, area.chave);
        aba.addEventListener('click', () => trocarPara(area.chave));
        lista.appendChild(aba);
    });
    atualizarSetasDosWorkspaces();
}

function desenharBolinhaDeAgente(aba, chave) {
    if (!aba) return;
    let bolinha = aba.querySelector('.ws-aba-bolinha');
    if (!bolinha) {
        bolinha = document.createElement('span');
        bolinha.className = 'ws-aba-bolinha';
        bolinha.title = 'Agente trabalhando nesta área';
        aba.appendChild(bolinha);
    }
    bolinha.hidden = !(areasComAgente.has(chave) && chave !== ativa);
}

function pintarBolinhasDeAgentes() {
    const lista = document.getElementById('ws-abas');
    if (!lista) return;
    lista.querySelectorAll('.ws-aba').forEach((aba) => {
        desenharBolinhaDeAgente(aba, aba.dataset.id || '');
    });
}

async function atualizarAgentesDasAreas() {
    try {
        const resposta = await fetch('/api/workspaces');
        if (!resposta.ok) return;
        const dados = await resposta.json();
        const ocupadas = new Set((dados.workspaces || [])
            .filter((ws) => ws && ws.ocupado)
            .map((ws) => ws.chave));
        if (ocupadas.size === areasComAgente.size && [...ocupadas].every((chave) => areasComAgente.has(chave))) return;
        areasComAgente = ocupadas;
        pintarBolinhasDeAgentes();
    } catch (erro) {
        return;
    }
}

function reordenarAreas(ordem) {
    ordenarPorChaves(areas, ordem, area => area.chave);
    guardar();
    desenhar();
}

function atualizarSetasDosWorkspaces() {
    const lista = document.getElementById('ws-abas');
    const antes = document.getElementById('btn-ws-anterior');
    const depois = document.getElementById('btn-ws-seguinte');
    if (!lista) return;
    const transborda = lista.scrollWidth > lista.clientWidth + 1;
    if (antes) antes.classList.toggle('hidden', !transborda || lista.scrollLeft <= 1);
    if (depois) depois.classList.toggle('hidden', !transborda || lista.scrollLeft + lista.clientWidth >= lista.scrollWidth - 1);
}

function atualizarSetasDasAbas() {
    const lista = document.getElementById('editor-tabs');
    const antes = document.getElementById('btn-tabs-anterior');
    const depois = document.getElementById('btn-tabs-seguinte');
    if (!lista) return;
    const transborda = lista.scrollWidth > lista.clientWidth + 1;
    if (antes) antes.classList.toggle('hidden', !transborda || lista.scrollLeft <= 1);
    if (depois) depois.classList.toggle('hidden', !transborda || lista.scrollLeft + lista.clientWidth >= lista.scrollWidth - 1);
}

function rolarLista(lista, sentido) {
    if (!lista) return;
    lista.scrollBy({ left: sentido * Math.max(120, lista.clientWidth * 0.7), behavior: 'smooth' });
    setTimeout(() => {
        atualizarSetasDosWorkspaces();
        atualizarSetasDasAbas();
    }, 260);
}

const COLUNAS_3 = ['panel-col-3', 'panel-col-3-history', 'panel-col-3-notes', 'panel-col-3-debug'];

function campoDeEntrada() {
    return document.getElementById('input-text');
}

function qualColuna3Aberta() {
    return COLUNAS_3.find(id => {
        const el = document.getElementById(id);
        return !!el && !el.classList.contains('panel-col-closed');
    }) || '';
}

function fecharTodasAsColunas3() {
    COLUNAS_3.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.add('panel-col-closed');
    });
}

function fotoDasColunas2() {
    const foto = {};
    COLUNAS_2.forEach(id => {
        const el = document.getElementById(id);
        foto[id] = !!el && !el.classList.contains('panel-col-closed');
    });
    return foto;
}

function aplicarColunas2(foto) {
    COLUNAS_2.forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        const aberto = foto && foto[id] !== undefined ? !!foto[id] : false;
        el.classList.toggle('panel-col-closed', !aberto);
    });
}

function reabrirColuna3(id) {
    if (!id) return;
    if (id === 'panel-col-3-notes') {
        import('../chat/projeto_notas.js')
            .then(mod => (typeof mod.alternarCamadaNotas === 'function' ? mod.alternarCamadaNotas() : null))
            .catch(() => {});
        return;
    }
    const el = document.getElementById(id);
    if (el) el.classList.remove('panel-col-closed');
    import('../chat/historico/acoes.js')
        .then(mod => (typeof mod.repintarCol3Aberta === 'function' ? mod.repintarCol3Aberta() : null))
        .catch(() => {});
}

function fotoDaRolagem(el) {
    const pilha = [];
    let no = el;
    for (let i = 0; i < 5 && no; i++, no = no.parentElement) {
        pilha.push(no.scrollTop || 0);
    }
    return pilha;
}

function aplicarRolagem(el, pilha) {
    if (!pilha || !pilha.length) return;
    let no = el;
    for (let i = 0; i < pilha.length && no; i++, no = no.parentElement) {
        if (pilha[i]) no.scrollTop = pilha[i];
    }
}

function guardarCena(chave) {
    const nos = {};
    const rolagem = {};
    ELEMENTOS_DA_CENA.forEach(id => {
        const el = document.getElementById(id);
        nos[id] = el ? Array.from(el.children) : [];
        rolagem[id] = el ? fotoDaRolagem(el) : null;
        if (el) el.replaceChildren();
    });
    const entrada = campoDeEntrada();
    const status = document.getElementById('lbl-status');
    if (typeof window.__axioFotoRaciocinio === 'function') window.__axioFotoRaciocinio();
    cenas[chave] = {
        nos,
        rolagem,
        col3: qualColuna3Aberta(),
        texto: entrada ? entrada.value : '',
        status: status ? { html: status.innerHTML, bloqueio: status.dataset.antesBloqueio } : null,
        statusErro: !!window.lastStatusError,
        agentes: window.__axioEstadoDosAgentes && typeof window.__axioEstadoDosAgentes.ler === 'function'
            ? window.__axioEstadoDosAgentes.ler() : null,
        elementos: fotoDosElementos(),
        estado: fotoDoEstado(),
        turno: lerEstadoDoTurno(),
        abas: Array.isArray(state.openTabs) ? [...state.openTabs] : [],
        abaAtiva: state.abaAtiva || '',
        atual: state.currentFile || '',
        preview: state.previewTabPath || '',
        colunas2: fotoDasColunas2(),
        arvore: { cwd: state.currentCwdRel || '', render: state.explorerRenderPath },
        vista: state.currentView,
        vistaDeTrabalho: state.vistaDeTrabalho,
        logs: Array.isArray(window.sessionLogsData) ? [...window.sessionLogsData] : [],
    };
}

function aplicarVistaDaCena(cena) {
    if (cena && (cena.vistaDeTrabalho === 'editor' || cena.vistaDeTrabalho === 'preview')) {
        state.vistaDeTrabalho = cena.vistaDeTrabalho;
    }
    const vista = cena && ['chat', 'editor', 'preview'].includes(cena.vista) ? cena.vista : 'chat';
    if (vista !== state.currentView) setView(vista);
}

function trocarFicheiroDoEditor() {
    const alvo = state.currentFile || '';
    const area = typeof window.__axioAreaAtiva === 'function' ? window.__axioAreaAtiva() : '';
    if (alvo && alvo === state.ficheiroNoEditor && area === state.areaDoFicheiroNoEditor) return;
    if (state.diffMode) {
        import('./diff.js')
            .then(mod => { if (typeof mod.exitDiffMode === 'function') mod.exitDiffMode(true); })
            .then(() => abrirFicheiroDaArea(alvo))
            .catch(() => {});
        return;
    }
    abrirFicheiroDaArea(alvo);
}

function abrirFicheiroDaArea(alvo) {
    if (alvo) {
        import('./editor.js')
            .then(mod => (typeof mod.loadFileIntoEditor === 'function' ? mod.loadFileIntoEditor(alvo, { manterVista: true }) : null))
            .catch(() => {});
        return;
    }
    if (!state.ficheiroNoEditor) return;
    if (state.editor) {
        state.suppressAutoSave = true;
        state.editor.setModel(null);
        state.suppressAutoSave = false;
    }
    state.currentFileIsImage = false;
    state.ficheiroNoEditor = null;
    state.areaDoFicheiroNoEditor = '';
    import('./editor.js')
        .then(mod => (typeof mod.hideEditorImage === 'function' ? mod.hideEditorImage() : null))
        .catch(() => {});
}

function restaurarCena(chave) {
    const cena = cenas[chave];
    if (cena) {
        fecharTodasAsColunas3();
        reabrirColuna3(cena.col3);
    }
    ELEMENTOS_DA_CENA.forEach(id => {
        const el = document.getElementById(id);
        if (!el) return;
        el.replaceChildren(...((cena && cena.nos && cena.nos[id]) || []));
    });
    if (cena && cena.rolagem) {
        const reporRolagem = () => {
            ELEMENTOS_DA_CENA.forEach(id => {
                const el = document.getElementById(id);
                if (el) aplicarRolagem(el, cena.rolagem[id]);
            });
        };
        reporRolagem();
        requestAnimationFrame(reporRolagem);
        setTimeout(reporRolagem, 80);
    }
    aplicarEstado(cena ? cena.estado : null);
    renderImagePreviews();
    aplicarEstadoDoTurno(cena ? cena.turno : null);
    if (cena && cena.turnoPendente) {
        chatState.currentTurnId = cena.turnoPendente;
        chatState.isGenerating = true;
        window.currentRoundStartedAt = Date.now();
        delete cena.turnoPendente;
    }
    aplicarElementos(cena ? cena.elementos : null);
    if (window._statusClearTimeout) {
        clearTimeout(window._statusClearTimeout);
        window._statusClearTimeout = null;
    }
    window.lastStatusError = false;
    const statusEl = document.getElementById('lbl-status');
    if (statusEl) {
        delete statusEl.dataset.antesBloqueio;
        statusEl.textContent = chatState.isGenerating ? '' : (window.__axioReinicioPendente || 'Aguardando instrução');
    }
    window.sessionLogsData = cena && cena.logs ? [...cena.logs] : [];
    const reencaixarCards = window.__axioReencaixarCardsDoTurno;
    if (typeof reencaixarCards === 'function') reencaixarCards();
    const mostrarTerminal = window.__axioMostrarTerminalDaArea;
    if (typeof mostrarTerminal === 'function') mostrarTerminal(chave);
    const sincronizarTerminal = window.__axioSincronizarTerminalDaArea;
    if (typeof sincronizarTerminal === 'function') sincronizarTerminal(chave);
    const entrada = campoDeEntrada();
    const area = areaDe(chave);
    const rascunho = cena ? (cena.texto || '') : (area ? (area.rascunho || '') : '');
    if (entrada) {
        entrada.value = rascunho;
        entrada.dispatchEvent(new Event('input', { bubbles: true }));
    }
    state.openTabs = cena ? [...cena.abas] : [];
    state.abaAtiva = cena ? cena.abaAtiva : '';
    state.currentFile = cena ? cena.atual : '';
    state.previewTabPath = cena ? (cena.preview || null) : null;
    restaurarAbasDoPreview(null);
    aplicarColunas2(cena ? cena.colunas2 : null);
    state.currentCwdRel = cena && cena.arvore ? (cena.arvore.cwd || '') : '';
    state.explorerRenderPath = cena && cena.arvore ? cena.arvore.render : null;
    const aplicarRaciocinio = window.__axioAplicarRaciocinio;
    if (typeof aplicarRaciocinio === 'function') aplicarRaciocinio();
    const agentes = window.__axioEstadoDosAgentes;
    if (agentes && typeof agentes.por === 'function') agentes.por(cena ? cena.agentes : null);
    const repintarContexto = window.__axioRepintarContexto;
    if (typeof repintarContexto === 'function') repintarContexto();
    const wv = window.WorkspaceView;
    if (wv && typeof wv.renderTabs === 'function') wv.renderTabs();
    trocarFicheiroDoEditor();
    aplicarVistaDaCena(cena);
    setTimeout(atualizarSetasDasAbas, 30);
}

function aplicarPastaDaArea(chave) {
    const area = areaDe(chave);
    definirPastaDaArea(area ? area.pasta : '');
}

function pastaDoBackend(area) {
    return fetch('/api/env_info', { __area: area })
        .then(r => (r.ok ? r.json() : null))
        .then(d => (d && d.folder) || '')
        .catch(() => '');
}

async function garantirPastaNoBackend(chave) {
    const area = areaDe(chave);
    if (!area) return false;
    const querida = area.pasta;
    const atual = await pastaDoBackend(chave);
    if (normalizar(querida) === normalizar(atual)) return false;
    if (!querida) {
        if (atual && chave === PRINCIPAL) {
            area.pasta = atual;
            area.nome = basename(atual);
            guardar();
        }
        return false;
    }
    try {
        const resposta = await fetch('/api/set_folder', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ folder: querida }),
            __area: chave,
        });
        return resposta.ok;
    } catch (e) {
        return false;
    }
}

function arvoreNaPasta(chave) {
    const area = areaDe(chave);
    const querida = normalizar(area ? area.pasta : '');
    return !!querida && querida === normalizar(state.rootPath || '');
}

function recarregarVista(semLimparCache) {
    const wv = window.WorkspaceView;
    if (wv && typeof wv.reloadExplorer === 'function') wv.reloadExplorer(!semLimparCache);
    if (wv && typeof wv.loadVenvName === 'function') wv.loadVenvName();
}

function aplicarArea(chave) {
    aplicandoCena = true;
    ativa = chave;
    guardar();
    const ponte = ponteElectron();
    if (ponte) ponte.send('raciocinio:area', chave);
    try {
        desenhar();
        restaurarCena(chave);
    } finally {
        aplicandoCena = false;
        filtrarSSE(chatState.eventSource);
    }
    document.dispatchEvent(new CustomEvent('workspace:mudou', { detail: { chave } }));
    if (window.WorkspaceView && typeof window.WorkspaceView.fitTerminal === 'function') {
        requestAnimationFrame(() => window.WorkspaceView.fitTerminal());
    }
    despacharPendentes(chave);
    atualizarAreaEmSegundoPlano(chave);
}

async function atualizarAreaEmSegundoPlano(chave) {
    let mudou = false;
    try {
        mudou = await garantirPastaNoBackend(chave);
    } catch (e) {
        mudou = false;
    }
    if (ativa !== chave) return;
    aplicarPastaDaArea(chave);
    if (mudou || !arvoreNaPasta(chave)) recarregarVista(true);
    import('../chat/projeto_notas.js')
        .then(mod => (typeof mod.recarregarNotasDaArea === 'function' ? mod.recarregarNotasDaArea(chave) : null))
        .catch(() => {});
    if (state.trashOpen) {
        import('./editor.js')
            .then(mod => (typeof mod.loadTrash === 'function' ? mod.loadTrash(true) : null))
            .catch(() => {});
    }
    chatState.sessionHistoryLoaded = false;
    if (chatState.isShowingSessionHistory) {
        import('../chat/historico/painel.js')
            .then(mod => (typeof mod.loadSessionHistoryList === 'function' ? mod.loadSessionHistoryList({ silent: true }) : null))
            .catch(() => {});
    }
}

async function trocarPara(chave) {
    if (!chave || chave === ativa || emTroca) return;
    emTroca = true;
    try {
        guardarCena(ativa);
        await aplicarArea(chave);
    } finally {
        emTroca = false;
    }
}

async function definirPasta(chave, pasta) {
    const area = areaDe(chave);
    if (!area || !pasta) return false;
    if (pastaNoTemporario(pasta)) {
        const aviso = document.getElementById('lbl-status');
        if (aviso) aviso.textContent = 'Essa pasta é temporária do sistema. Escolha a pasta do projeto.';
        return false;
    }
    let ok = false;
    try {
        const resposta = await fetch('/api/set_folder', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ folder: pasta }),
            __area: chave,
        });
        ok = resposta.ok;
    } catch (e) {
        ok = false;
    }
    if (!ok) {
        desenhar();
        return false;
    }
    area.pasta = pasta;
    area.nome = basename(pasta);
    guardar();
    desenhar();
    if (chave === ativa) {
        aplicarPastaDaArea(chave);
        recarregarVista();
    }
    return true;
}

async function escolherPastaDaArea() {
    const ponte = ponteElectron();
    if (!ponte) return;
    let pasta = '';
    try {
        pasta = await ponte.invoke('select-folder', areaDe(ativa) ? areaDe(ativa).pasta : '');
    } catch (e) {
        return;
    }
    if (pasta) await definirPasta(ativa, pasta);
}

function posicionarMenuDaPasta(menu, x, y) {
    menu.style.left = Math.min(x, window.innerWidth - 264) + 'px';
    menu.style.top = Math.min(y, window.innerHeight - 96) + 'px';
    menu.classList.add('menu-open');
}

function fecharMenuDaPasta() {
    const menu = document.getElementById('folder-context-menu');
    if (menu) menu.classList.remove('menu-open');
}

function abrirMenuDaPastaNoBotao() {
    const botao = document.getElementById('btn-select-folder');
    const menu = document.getElementById('folder-context-menu');
    if (!botao || !menu) return;
    const desanexar = document.getElementById('folder-ctx-desanexar');
    const area = areaDe(ativa);
    if (desanexar) desanexar.disabled = !(area && area.pasta);
    const caixa = botao.getBoundingClientRect();
    posicionarMenuDaPasta(menu, caixa.right + 8, caixa.top);
}

function ligarMenuDaPasta() {
    const botao = document.getElementById('btn-select-folder');
    const menu = document.getElementById('folder-context-menu');
    if (!botao || !menu) return;
    const desanexar = document.getElementById('folder-ctx-desanexar');
    botao.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        abrirMenuDaPastaNoBotao();
    });
    document.addEventListener('click', (e) => {
        if (e.target.closest('#folder-context-menu')) return;
        fecharMenuDaPasta();
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') fecharMenuDaPasta();
    });
    document.addEventListener('scroll', fecharMenuDaPasta, true);
    const escolher = document.getElementById('folder-ctx-escolher');
    if (escolher) {
        escolher.addEventListener('click', async () => {
            fecharMenuDaPasta();
            await escolherPastaDaArea();
        });
    }
    if (desanexar) {
        desanexar.addEventListener('click', async () => {
            fecharMenuDaPasta();
            await desanexarPastaDaArea();
        });
    }
}

function limparAbasDoEditor() {
    state.openTabs = [];
    state.currentFile = '';
    state.abaAtiva = '';
    const wv = window.WorkspaceView;
    if (wv && typeof wv.renderTabs === 'function') wv.renderTabs();
}

async function desanexarPastaDaArea() {
    const chave = ativa;
    const area = areaDe(chave);
    if (!area || !area.pasta) return;
    let resposta = null;
    try {
        resposta = await fetch('/api/desanexar_pasta', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({}),
            __area: chave,
        });
    } catch (e) {
        resposta = null;
    }
    if (!resposta || !resposta.ok) {
        const aviso = document.getElementById('lbl-status');
        if (aviso) aviso.textContent = 'Nao foi possivel desanexar a pasta.';
        return;
    }
    area.pasta = '';
    area.nome = '';
    guardar();
    desenhar();
    if (chave !== ativa) return;
    aplicarPastaDaArea(chave);
    limparAbasDoEditor();
    restaurarAbasDoPreview({ abas: [], ativa: '', fechadas: [], seq: state.previewAbaSeq || 0 });
    document.dispatchEvent(new CustomEvent('pasta:mudou'));
    recarregarVista(true);
    const status = document.getElementById('lbl-status');
    if (status) status.textContent = 'Pasta do projeto desanexada. Abra outra quando quiser trabalhar.';
}

async function respeitarDesanexado() {
    let dados = null;
    try {
        const r = await fetch('/api/env_info', { __area: ativa });
        dados = r.ok ? await r.json() : null;
    } catch (e) {
        dados = null;
    }
    if (!dados || dados.pasta_anexada !== false) return false;
    let mudou = false;
    areas.forEach(a => {
        if (!a.pasta) return;
        a.pasta = '';
        a.nome = '';
        mudou = true;
    });
    if (mudou) guardar();
    desenhar();
    aplicarPastaDaArea(ativa);
    return true;
}

async function novoWorkspace() {
    if (emTroca) return;
    const chave = 'ws' + Date.now().toString(36);
    emTroca = true;
    try {
        guardarCena(ativa);
        areas.push({ chave, nome: '', pasta: '' });
        await aplicarArea(chave);
    } finally {
        emTroca = false;
    }
    await escolherPastaDaArea();
}

async function fecharAreaDeVez(chave, indice) {
    try {
        await fetch('/api/workspaces/fechar', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ chave }),
        });
    } catch (e) {
        return;
    }
    const eraAtiva = chave === ativa;
    areas.splice(indice, 1);
    delete cenas[chave];
    delete pendentes[chave];
    limparAbasDaArea(chave);
    document.dispatchEvent(new CustomEvent('workspace:fechada', { detail: { chave } }));
    if (!eraAtiva) {
        guardar();
        desenhar();
        return;
    }
    guardarCena('');
    delete cenas[''];
    const destino = areas[Math.min(indice, areas.length - 1)].chave;
    await aplicarArea(destino);
}

async function fecharArea(chave) {
    const indice = areas.findIndex(a => a.chave === chave);
    if (indice < 0 || areas.length <= 1) return;
    const nome = nomeDaArea(areaDe(chave));
    let perguntar = null;
    try {
        const mod = await import('../chat/ui.js');
        perguntar = mod.showConfirm || null;
    } catch (e) {
        perguntar = null;
    }
    if (typeof perguntar !== 'function') {
        await fecharAreaDeVez(chave, indice);
        return;
    }
    perguntar(`Fechar a área "${nome}"?`, 'Fechar', () => { fecharAreaDeVez(chave, indice); });
}

window.__axioGuardarLogNaArea = function (chave, grupo) {
    const cena = cenas[chave];
    if (!cena) return;
    if (!Array.isArray(cena.logs)) cena.logs = [];
    cena.logs.push(grupo);
};

function filtrarSSE(fonte) {
    if (!fonte || typeof fonte.onmessage !== 'function') return false;
    if (fonte.onmessage.__axioWrapper) return true;
    const base = fonte.onmessage;
    fonte.__axioBase = base;
    const embrulho = (evento) => {
        let dados = null;
        try {
            dados = JSON.parse(evento.data);
        } catch (e) {
            dados = null;
        }
        if (dados && !dados.workspace && TIPOS_GLOBAIS.has(dados.type)) return base.call(fonte, evento);
        const dono = (dados && dados.workspace) || '';
        if (!dono) return undefined;
        if (dono === ativa && !aplicandoCena) return base.call(fonte, evento);
        if (!pendentes[dono]) pendentes[dono] = [];
        pendentes[dono].push(evento.data);
        return undefined;
    };
    embrulho.__axioWrapper = true;
    fonte.onmessage = embrulho;
    return true;
}

function despacharPendentes(chave) {
    const fila = pendentes[chave];
    if (!fila || !fila.length) return;
    delete pendentes[chave];
    const fonte = chatState.eventSource;
    const base = fonte && fonte.__axioBase;
    if (!base) return;
    for (let i = 0; i < fila.length; i++) {
        if (ativa !== chave || aplicandoCena) {
            pendentes[chave] = fila.slice(i).concat(pendentes[chave] || []);
            return;
        }
        base.call(fonte, { data: fila[i] });
    }
}

function ligarMenuDasAbas() {
    const lista = document.getElementById('editor-tabs');
    const menu = document.getElementById('tabs-context-menu');
    if (!lista || !menu) return;
    lista.addEventListener('contextmenu', (e) => {
        const aba = e.target.closest('.editor-tab');
        if (!aba) return;
        e.preventDefault();
        menu.style.left = Math.min(e.clientX, window.innerWidth - 190) + 'px';
        menu.style.top = Math.min(e.clientY, window.innerHeight - 60) + 'px';
        menu.classList.add('aberto');
    });
    document.addEventListener('click', (e) => {
        if (e.target.closest('#tabs-context-menu')) return;
        menu.classList.remove('aberto');
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') menu.classList.remove('aberto');
    });
    document.addEventListener('scroll', () => menu.classList.remove('aberto'), true);
    menu.querySelector('[data-acao="fechar-todas"]').addEventListener('click', async () => {
        menu.classList.remove('aberto');
        const mod = await import('./editor.js');
        const caminhos = [...(state.openTabs || [])];
        for (const caminho of caminhos) {
            try {
                if (typeof mod.closeTab === 'function') {
                    await mod.closeTab(caminho);
                } else {
                    state.openTabs = [];
                    state.currentFile = '';
                    state.abaAtiva = '';
                    if (typeof mod.renderTabs === 'function') mod.renderTabs();
                    break;
                }
            } catch (e) {
                continue;
            }
        }
        setTimeout(atualizarSetasDasAbas, 30);
    });
}

function ligarObservadorDasAbas() {
    const lista = document.getElementById('editor-tabs');
    if (!lista || typeof MutationObserver !== 'function') return;
    const observador = new MutationObserver(() => atualizarSetasDasAbas());
    observador.observe(lista, { childList: true });
    lista.addEventListener('scroll', atualizarSetasDasAbas, { passive: true });
}

function ligarObservadorDaPasta() {
    const rotulo = document.getElementById('lbl-folder');
    if (!rotulo || typeof MutationObserver !== 'function') return;
    const observador = new MutationObserver(() => {
        const pasta = (rotulo.textContent || '').trim();
        if (pasta === (rotulo.dataset.pastaAplicada || '')) return;
        const area = areaDe(ativa);
        if (!area || pasta === area.pasta) return;
        area.pasta = pasta;
        area.nome = pasta ? basename(pasta) : area.nome;
        guardar();
        desenhar();
    });
    observador.observe(rotulo, { childList: true, characterData: true, subtree: true });
}

function interceptarPastaForaDoPrincipal() {
    document.addEventListener('click', (e) => {
        if (ativa === PRINCIPAL) return;
        if (!e.target.closest('#btn-select-folder')) return;
        e.stopImmediatePropagation();
        e.preventDefault();
        abrirMenuDaPastaNoBotao();
    }, true);
}

function ligarRascunho() {
    const entrada = campoDeEntrada();
    if (!entrada) return;
    entrada.addEventListener('input', () => {
        const area = areaDe(ativa);
        if (!area) return;
        area.rascunho = entrada.value;
    });
}

async function reidratarPastaDaAreaAtiva() {
    const chave = ativa;
    const area = areaDe(chave);
    if (!area || !area.pasta) return;
    await garantirPastaNoBackend(chave);
    if (ativa !== chave) return;
    aplicarPastaDaArea(chave);
    if (!arvoreNaPasta(chave)) recarregarVista(true);
}

async function reidratarAreasAbertas() {
    const outras = areas.filter(a => a && a.chave && a.chave !== ativa && a.pasta);
    for (const area of outras) {
        try {
            await garantirPastaNoBackend(area.chave);
        } catch (e) {
            continue;
        }
    }
}

function iniciar() {
    lerGuardado();
    instalarFetch();
    TITULOS_DE_ARQUIVO.forEach(id => {
        const el = document.getElementById(id);
        if (el) TEXTO_INICIAL_DOS_TITULOS[id] = el.textContent || '';
    });
    const principal = areaDe(PRINCIPAL);
    if (principal && !principal.pasta) {
        const viva = pastaViva();
        if (viva) {
            principal.pasta = viva;
            principal.nome = basename(viva);
            guardar();
        }
    }
    desenhar();
    aplicarPastaDaArea(ativa);
    const novo = document.getElementById('btn-novo-workspace');
    if (novo) novo.addEventListener('click', novoWorkspace);
    const antes = document.getElementById('btn-ws-anterior');
    const depois = document.getElementById('btn-ws-seguinte');
    const listaAreas = document.getElementById('ws-abas');
    if (antes) antes.addEventListener('click', () => rolarLista(listaAreas, -1));
    if (depois) depois.addEventListener('click', () => rolarLista(listaAreas, 1));
    if (listaAreas) listaAreas.addEventListener('scroll', atualizarSetasDosWorkspaces, { passive: true });
    if (listaAreas) tornarAbasArrastaveis(listaAreas, reordenarAreas, { seletor: '.ws-aba', excluir: '.ws-aba-fechar' });
    window.addEventListener('resize', () => {
        atualizarSetasDosWorkspaces();
        atualizarSetasDasAbas();
    });
    const listaAbas = document.getElementById('editor-tabs');
    const tabsAntes = document.getElementById('btn-tabs-anterior');
    const tabsDepois = document.getElementById('btn-tabs-seguinte');
    if (tabsAntes) tabsAntes.addEventListener('click', () => rolarLista(listaAbas, -1));
    if (tabsDepois) tabsDepois.addEventListener('click', () => rolarLista(listaAbas, 1));
    ligarObservadorDasAbas();
    ligarObservadorDaPasta();
    ligarMenuDasAbas();
    ligarMenuDaPasta();
    interceptarPastaForaDoPrincipal();
    ligarRascunho();
    window.__axioFiltrarSSE = filtrarSSE;
    atualizarAgentesDasAreas();
    setInterval(atualizarAgentesDasAreas, 2000);
    window.__axioAreaAtiva = () => ativa;
    window.__axioTipoGlobal = (tipo) => TIPOS_GLOBAIS.has(tipo);
    window.__axioMarcarTurnoDaArea = marcarTurnoDaArea;
    const areaDoRaciocinio = ponteElectron();
    if (areaDoRaciocinio) areaDoRaciocinio.send('raciocinio:area', ativa);
    let tentativas = 0;
    const relogio = setInterval(() => {
        tentativas += 1;
        if (filtrarSSE(chatState.eventSource) || tentativas > 40) clearInterval(relogio);
    }, 250);
    respeitarDesanexado().then(async desanexado => {
        if (desanexado) {
            copiaDaListaPronta = true;
            enviarListaAoBackend();
            return;
        }
        const restaurado = await restaurarDoBackend();
        if (restaurado !== null) {
            copiaDaListaPronta = true;
            enviarListaAoBackend();
        }
        reidratarPastaDaAreaAtiva();
        reidratarAreasAbertas();
    });
}

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', iniciar);
} else {
    iniciar();
}
