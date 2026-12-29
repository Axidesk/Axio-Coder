import { findExplorerRow, loadTrash, openFileInEditor, pinPreview, updateExplorerToolbar } from './editor.js';
import { appendLine, basename, enterDir, pintarCaminho, updateExplorerPath } from './terminal.js';
import { aplicarDockDeProjeto, applyTabsVisibility, layoutAllEditors } from './workspace.js';
import { atualizarSugestoes } from './terminal_cards.js';
import { state } from './state.js';
import { abreNoViewer } from './familia_ficheiro.js';
import { alternarOcultos, aoMudarOcultos, mostrandoOcultos } from '/js/pastas_ocultas.js';

const VALIDADE_DA_LISTA_MS = 6000;
const MAX_PASTAS_LISTADAS = 24;
const INTENCAO_DE_HOVER_MS = 90;
const PREFIXO_ARVORE = '@arvore';
const SVG_OLHO_RISCADO = '<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>';
const SVG_OLHO_ABERTO = '<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>';
const listasDePastas = new Map();
const listasEmVoo = new Map();
let prefetchTimer = null;
let prefetchAgendado = null;
let observadorDeLargura = null;
let dadosDaArvore = null;

function listaGuardada(chave) {
    const guardada = listasDePastas.get(chave);
    if (!guardada) return null;
    if (Date.now() - guardada.ts > VALIDADE_DA_LISTA_MS) {
        listasDePastas.delete(chave);
        return null;
    }
    listasDePastas.delete(chave);
    listasDePastas.set(chave, guardada);
    return guardada.dados;
}

function guardarLista(chave, dados) {
    listasDePastas.delete(chave);
    listasDePastas.set(chave, { dados: dados, ts: Date.now() });
    while (listasDePastas.size > MAX_PASTAS_LISTADAS) {
        listasDePastas.delete(listasDePastas.keys().next().value);
    }
}

function projetoDaArvore() {
    const rotulo = document.getElementById('lbl-folder');
    return rotulo ? String(rotulo.textContent || '').trim().toLowerCase() : '';
}

function chaveDaLista(caminho) {
    const area = window.__axioAreaAtiva ? window.__axioAreaAtiva() : projetoDaArvore();
    return area + '::' + (caminho || '');
}

function pedirLista(caminho) {
    const chave = chaveDaLista(caminho);
    const pedido = fetch(state.API + '/api/explorer?path=' + encodeURIComponent(caminho))
        .then(r => r.json())
        .then(data => {
            if (!data.sem_raiz && !data.error) guardarLista(chave, data);
            return data;
        });
    listasEmVoo.set(chave, pedido);
    const largar = () => listasEmVoo.delete(chave);
    pedido.then(largar, largar);
    return pedido;
}

export function animateViewTransition(viewName, previousView, targetView, viewport, inClass, outClass, duration) {
    if (state.viewTimers[viewName]) {
        clearTimeout(state.viewTimers[viewName]);
        state.viewTimers[viewName] = null;
    }

    if (previousView === viewName && targetView !== viewName) {
        viewport.classList.remove(inClass);
        viewport.classList.add(outClass);
        state.viewTimers[viewName] = setTimeout(() => {
            viewport.classList.add('hidden');
            viewport.classList.remove('flex');
            viewport.classList.remove(outClass);
            state.viewTimers[viewName] = null;
        }, duration);
    } else {
        viewport.classList.toggle('hidden', targetView !== viewName);
        if (targetView === viewName) {
            viewport.classList.add('flex');
            viewport.classList.remove(outClass);
            viewport.classList.remove(inClass);
            void viewport.offsetWidth;
            viewport.classList.add(inClass);
        } else {
            viewport.classList.remove('flex');
        }
    }
}
export const VISTAS_DE_TRABALHO = ['editor', 'preview'];

export function setView(name) {
    const previousView = state.currentView;
    if (previousView === name) return;
    if (VISTAS_DE_TRABALHO.includes(name)) state.vistaDeTrabalho = name;
    aplicarVista(name, previousView);
}

export function alternarDoc() {
    setView(state.currentView === 'chat' ? state.vistaDeTrabalho : 'chat');
}

export function fecharPreview() {
    setView('editor');
}

function aplicarVista(name, previousView) {
    if (!name || name === state.currentView) return;
    state.currentView = name;

    if (name === 'editor') {
        if (window.axioUnfadeFindWidget) window.axioUnfadeFindWidget();
    } else {
        if (window.axioFadeFindWidget) window.axioFadeFindWidget();
    }

    animateViewTransition('preview', previousView, name, state.previewView, 'preview-fade-in', 'preview-fade-out', 200);

    animateViewTransition('chat', previousView, name, state.chatView, 'chat-fade-in', 'chat-fade-out', 200);

    animateViewTransition('editor', previousView, name, state.editorView, 'editor-slide-up', 'editor-slide-down', 300);

    const blue = 'text-[var(--azul-acao)]';
    const gray = 'text-[var(--text-suave)]';
    if (state.btnEditor) {
        state.btnEditor.classList.toggle('sidebar-active', VISTAS_DE_TRABALHO.includes(name));
    }
    if (state.btnPreview) {
        state.btnPreview.classList.remove(blue, 'text-[var(--text-branco)]', gray);
        state.btnPreview.classList.add(name === 'preview' ? blue : gray);
    }

    if (VISTAS_DE_TRABALHO.includes(name) && state.wsTopBar) state.wsTopBar.classList.remove('hidden');
    applyTabsVisibility();

    if (name === 'editor') layoutAllEditors();

    window.dispatchEvent(new CustomEvent('axio-view-change', { detail: { view: name, anterior: previousView } }));
}

export function garantirVistaVisivel(name) {
    const vista = name || state.vistaDeTrabalho;
    if (!VISTAS_DE_TRABALHO.includes(vista)) return;
    if (state.currentView !== vista) {
        setView(vista);
        return;
    }
    const viewport = vista === 'preview' ? state.previewView : state.editorView;
    if (!viewport) return;
    if (state.viewTimers[vista]) {
        clearTimeout(state.viewTimers[vista]);
        state.viewTimers[vista] = null;
    }
    viewport.classList.remove('hidden');
    viewport.classList.add('flex');
    viewport.classList.remove('editor-slide-down', 'preview-fade-out');
    applyTabsVisibility();
    if (vista === 'editor') layoutAllEditors();
}

export function loadExplorerOnce() {
    if (!state.explorerLoaded) {
        state.explorerLoaded = true;
        state.explorerReadyPromise = loadExplorer();
        loadTrash();
    }
}
export function reloadExplorer(limparCache = true) {
    state.explorerLoaded = true;
    if (limparCache) listasDePastas.clear();
    return loadExplorer();
}

function pintarBotaoDeOcultos() {
    const botao = state.btnExplorerOcultos;
    if (!botao) return;
    const mostrando = mostrandoOcultos();
    botao.innerHTML = mostrando ? SVG_OLHO_ABERTO : SVG_OLHO_RISCADO;
    botao.classList.toggle('ativo', mostrando);
    botao.title = mostrando
        ? 'Ocultar pastas e ficheiros ocultos'
        : 'Mostrar pastas e ficheiros ocultos';
}

export function ligarBotaoDeOcultos() {
    if (!state.btnExplorerOcultos) return;
    state.btnExplorerOcultos.addEventListener('click', () => {
        alternarPastasOcultas();
    });
    aoMudarOcultos(pintarBotaoDeOcultos);
    pintarBotaoDeOcultos();
    aplicarOlhoNaArvore();
}

export function alternarPastasOcultas() {
    alternarOcultos();
    aplicarOlhoNaArvore();
}

function aplicarOlhoNaArvore() {
    if (!state.explorerTree) return;
    state.explorerTree.classList.toggle('mostra-ocultos', mostrandoOcultos());
}

export function esquecerListasDaArvore() {
    listasDePastas.clear();
}

export function prefetchPasta(caminho) {
    if (caminho === undefined || caminho === null) return;
    const chave = chaveDaLista(caminho);
    if (listaGuardada(chave) || listasEmVoo.has(chave)) return;
    pedirLista(caminho).catch(() => {});
}
export function ligarPrefetchDePastas() {
    const arvore = state.explorerTree;
    if (!arvore || arvore.dataset.prefetch === '1') return;
    arvore.dataset.prefetch = '1';
    arvore.addEventListener('mouseover', (e) => {
        const row = e.target && e.target.closest ? e.target.closest('.explorer-row') : null;
        if (row && row.dataset.tipo === 'dir') agendarPrefetch(row.dataset.path);
        else cancelarPrefetch();
    });
    arvore.addEventListener('mouseleave', cancelarPrefetch);
}
function agendarPrefetch(chave) {
    if (prefetchTimer && prefetchAgendado === chave) return;
    cancelarPrefetch();
    prefetchAgendado = chave;
    prefetchTimer = setTimeout(() => {
        prefetchTimer = null;
        prefetchPasta(chave);
    }, INTENCAO_DE_HOVER_MS);
}
function cancelarPrefetch() {
    if (!prefetchTimer) return;
    clearTimeout(prefetchTimer);
    prefetchTimer = null;
    prefetchAgendado = null;
}
export async function loadExplorer(path) {
    const queryPath = path !== undefined ? path : caminhoDaArvore();
    const guardada = listaGuardada(chaveDaLista(queryPath));
    if (guardada) {
        renderExplorer(guardada);
        return;
    }
    state.wsStatus.textContent = 'explorador: carregando...';
    try {
        const data = await pedirLista(queryPath);
        if (data.sem_raiz) {
            renderEmptyExplorer();
            return;
        }
        if (data.error && queryPath) return loadExplorer('');
        if (data.error) {
            appendLine('[explorer] ' + data.error, 'term-err');
            state.wsStatus.textContent = 'explorador: erro';
            renderEmptyExplorer();
            return;
        }
        renderExplorer(data);
    } catch (e) {
        appendLine('[explorer] erro: ' + e.message, 'term-err');
        state.wsStatus.textContent = 'explorador: erro';
        if (queryPath) return loadExplorer('');
        renderEmptyExplorer();
    }
}
function preencherLista(ul, entries, raiz) {
    const anteriores = new Map();
    Array.from(ul.children).forEach(li => {
        const row = li.querySelector('.explorer-row');
        if (row) anteriores.set(row.dataset.path, li);
    });
    const novos = [];
    entries.forEach(entry => {
        const existente = anteriores.get(entry.path);
        if (existente) {
            anteriores.delete(entry.path);
            existente.classList.add('explorer-item-estatico');
            ul.appendChild(existente);
        } else {
            const li = renderEntry(entry, raiz);
            ul.appendChild(li);
            novos.push(li);
        }
    });
    anteriores.forEach(li => li.remove());
    return novos;
}
function montarLista(entries) {
    const ul = document.createElement('ul');
    (entries || []).forEach(e => ul.appendChild(renderEntry(e)));
    return ul;
}
export function renderExplorer(data) {
    aplicarDockDeProjeto(data.agrupada, data.root || '');
    state.rootPath = data.root || '';
    state.currentCwd = data.cwd || '';
    state.currentCwdRel = data.path || '';
    state.anexoRaizAtual = data.anexo_raiz || '';
    state.wsStatus.textContent = 'explorador: ' + (basename(data.root) || 'raiz');
    dadosDaArvore = data;
    updateExplorerPath(data);


    const caminho = data.path || '';
    const trocouPasta = state.explorerRenderPath !== caminho;
    state.explorerRenderPath = caminho;

    if (modoColunas()) {
        renderColunasExplorer(data, trocouPasta);
    } else {
        let ul = state.explorerTree.querySelector(':scope > ul');
        if (trocouPasta || !ul) {
            state.explorerTree.innerHTML = '';
            ul = document.createElement('ul');
            state.explorerTree.appendChild(ul);
        }
        const novos = preencherLista(ul, data.entries);
        if (novos.length) staggerExplorerItems(trocouPasta ? ul : novos);
    }

    atualizarMigalhaDaArvore();
    atualizarCaminhoDaArvore();
    highlightSelection();
    applyErrorMarkers();
    atualizarSugestoes(caminho);
    aplicarOlhoNaArvore();
}
export function renderEmptyExplorer() {
    state.explorerTree.innerHTML = '';
    state.explorerRenderPath = null;
    state.currentCwdRel = '';
    state.anexoRaizAtual = '';
    state.rootPath = '';
    dadosDaArvore = null;
    if (state.explorerPath) state.explorerPath.textContent = 'nenhuma pasta selecionada';
    state.wsStatus.textContent = 'explorador: nenhuma pasta selecionada';
}
export function renderEntry(entry, raiz) {
    const li = document.createElement('li');
    li.className = 'explorer-item';
    const row = document.createElement('div');
    row.className = 'explorer-row';
    row.title = entry.path;
    row.dataset.path = entry.path;
    row.dataset.tipo = entry.tipo;
    if (raiz) row.dataset.raiz = '1';
    if (entry.oculto) row.classList.add('explorer-oculto');
    if (entry.anexada) {
        row.classList.add('explorer-anexada');
        row.dataset.anexada = '1';
    }
    if (entry.tipo === 'grupo') {
        return renderGrupo(entry, li, row);
    }
    if (entry.tipo === 'dir') {
        const rotulo = entry.anexada ? 'Anexado' : entry.nome;
        row.innerHTML = state.ICON_FOLDER + '<span>' + rotulo + '</span>';
        row.classList.add('explorer-dir');
        li.appendChild(row);
        const childContainer = document.createElement('div');
        childContainer.className = 'explorer-children hidden';
        li.appendChild(childContainer);
        row.addEventListener('click', () => {
            selectEntry(entry.path, 'dir');
            if (modoColunas()) abrirColunaDePasta(entry.path, row);
            else enterDir(entry.path);
        });
    } else {
        row.innerHTML = state.ICON_FILE + '<span>' + entry.nome + '</span>';
        row.classList.add('explorer-file');
        row.addEventListener('click', () => openFile(entry.path, row));
        row.addEventListener('dblclick', () => {
            selectEntry(entry.path, 'file');
            pinPreview(entry.path);
        });
        li.appendChild(row);
    }
    return li;
}
function renderGrupo(entry, li, row) {
    const nivel = entry.nivel || 'grupo';
    row.innerHTML = state.ICON_FOLDER + '<span>' + entry.nome + '</span>';
    row.classList.add('explorer-dir', 'explorer-grupo', 'explorer-' + nivel);
    row.title = entry.detalhe ? entry.nome + ' - ' + entry.detalhe : entry.nome;
    li.appendChild(row);
    const raiz = row.dataset.raiz === '1';
    if (modoColunas() && !raiz) {
        row.addEventListener('click', () => abrirColunaDePasta(entry.path, row));
        return li;
    }
    const childContainer = document.createElement('div');
    childContainer.className = 'explorer-children hidden';
    li.appendChild(childContainer);
    const manterAberta = raiz && modoColunas();
    row.addEventListener('click', () => {
        if (manterAberta && row.classList.contains('explorer-aberto')) return;
        alternarGrupo(entry.path, row, childContainer);
    });
    if (raiz) alternarGrupo(entry.path, row, childContainer);
    return li;
}

function alternarGrupo(path, row, container) {
    if (row.classList.contains('explorer-aberto')) {
        row.classList.remove('explorer-aberto');
        container.classList.add('hidden');
        atualizarMigalhaDaArvore();
        atualizarCaminhoDaArvore();
        return;
    }
    row.classList.add('explorer-aberto');
    if (container.dataset.loaded === '1') {
        container.classList.remove('hidden');
        atualizarMigalhaDaArvore();
        atualizarCaminhoDaArvore();
        return;
    }
    loadDirChildren(path, container);
}

export function staggerExplorerItems(container) {
    const items = typeof container.querySelectorAll === 'function'
        ? container.querySelectorAll('.explorer-item')
        : container;
    const step = 0.006;
    const max = 0.12;
    for (let i = 0; i < items.length; i++) {
        items[i].style.animationDelay = Math.min(i * step, max) + 's';
    }
}
export async function loadDirChildren(path, container) {
    container.innerHTML = '<div class="explorer-loading">carregando...</div>';
    container.classList.remove('hidden');
    const data = await pedirLista(path).catch(() => null);
    if (!data || data.sem_raiz) {
        container.innerHTML = '';
        return false;
    }
    if (data.error) {
        container.innerHTML = '<div class="explorer-loading term-err">' + data.error + '</div>';
        return false;
    }
    container.innerHTML = '';
    const ul = montarLista(data.entries);
    container.appendChild(ul);
    staggerExplorerItems(ul);
    container.dataset.loaded = '1';
    atualizarMigalhaDaArvore();
    atualizarCaminhoDaArvore();
    highlightSelection();
    applyErrorMarkers();
    return data;
}
function modoColunas() {
    return !!state.explorerTree && state.explorerTree.classList.contains('files-colunas');
}
function caminhoDaArvore() {
    if (modoColunas()) return state.explorerRenderPath || '';
    return state.currentCwdRel || '';
}
function irParaCrumb(row, casca) {
    if (!row) return;
    const path = row.dataset.path || '';
    if (casca) {
        const coluna = row.closest('.explorer-coluna');
        if (coluna) limparColunasDepois(casca, coluna);
        if (path && !path.startsWith(PREFIXO_ARVORE)) enterDir(path, false);
    }
    fecharDentroDaRow(row);
    atualizarCaminhoDaArvore();
}
function linhasDoCaminho(casca) {
    const linhas = [];
    casca.querySelectorAll('.explorer-row').forEach(row => {
        if (row.dataset.raiz === '1') return;
        if (row.closest('.explorer-children.hidden')) return;
        if (!row.classList.contains('explorer-coluna-acesa') && !row.classList.contains('explorer-aberto')) return;
        linhas.push(row);
    });
    return linhas;
}
function irParaRaiz(casca) {
    const coluna = casca.firstElementChild;
    if (coluna) {
        limparColunasDepois(casca, coluna);
        coluna.querySelectorAll('.explorer-row').forEach(r => {
            if (r.dataset.raiz === '1') return;
            fecharDentroDaRow(r, true);
        });
    }
    const path = state.rootPath || '';
    if (path && !path.startsWith(PREFIXO_ARVORE)) enterDir(path, false);
    atualizarCaminhoDaArvore();
}
function caminhoDasColunas(casca) {
    const linhas = linhasDoCaminho(casca);
    if (!linhas.length) return [];
    const itens = [];
    const raiz = linhaDaRaizDaColuna(casca);
    if (raiz) {
        itens.push({
            texto: nomeDaPasta(raiz, state.rootPath),
            titulo: state.rootPath || '',
            clicar: () => irParaCrumb(raiz, casca)
        });
    } else if (state.rootPath) {
        itens.push({
            texto: basename(state.rootPath),
            titulo: state.rootPath,
            clicar: () => irParaRaiz(casca)
        });
    }
    linhas.forEach(row => {
        itens.push({
            texto: nomeDaPasta(row, row.dataset.path),
            titulo: row.dataset.path || '',
            clicar: () => irParaCrumb(row, casca)
        });
    });
    return itens;
}
function caminhoDosAbertos(arvore) {
    const linhas = arvore.querySelectorAll('.explorer-row.explorer-aberto');
    let funda = null;
    for (let i = 0; i < linhas.length; i++) {
        if (!linhas[i].closest('.explorer-children.hidden')) funda = linhas[i];
    }
    if (!funda) return [];
    const rows = [];
    let atual = funda;
    while (atual) {
        rows.unshift(atual);
        const li = atual.closest('.explorer-item');
        const pai = li && li.parentElement ? li.parentElement.closest('.explorer-item') : null;
        atual = pai ? pai.querySelector(':scope > .explorer-row') : null;
    }
    if (rows.length < 2) return [];
    return rows.map(row => ({
        texto: nomeDaPasta(row, row.dataset.path),
        titulo: row.dataset.path || '',
        clicar: () => irParaCrumb(row, null)
    }));
}
export function atualizarCaminhoDaArvore() {
    if (!state.explorerPath || !state.explorerTree) return;
    const casca = state.explorerTree.querySelector(':scope > .explorer-colunas');
    const itens = casca ? caminhoDasColunas(casca) : caminhoDosAbertos(state.explorerTree);
    if (itens.length) {
        pintarCaminho(itens);
        return;
    }
    if (dadosDaArvore) updateExplorerPath(dadosDaArvore);
}
function garantirCascaColunas() {
    let casca = state.explorerTree.querySelector(':scope > .explorer-colunas');
    if (!casca) {
        state.explorerTree.innerHTML = '';
        casca = document.createElement('div');
        casca.className = 'explorer-colunas';
        state.explorerTree.appendChild(casca);
    }
    return casca;
}
function criarColuna(path) {
    const coluna = document.createElement('div');
    coluna.className = 'explorer-coluna';
    coluna.dataset.path = path || '';
    return coluna;
}
function tituloDaColuna(nome, caminho) {
    const titulo = document.createElement('div');
    titulo.className = 'explorer-coluna-titulo';
    titulo.textContent = nome;
    titulo.title = caminho || nome;
    return titulo;
}

function limparColunasDepois(casca, coluna) {
    let el = coluna ? coluna.nextElementSibling : casca.firstElementChild;
    while (el) {
        const proximo = el.nextElementSibling;
        el.remove();
        el = proximo;
    }
}
function renderColunasExplorer(data, trocouPasta) {
    const casca = garantirCascaColunas();
    if (trocouPasta) limparColunasDepois(casca, null);
    let coluna = casca.firstElementChild;
    if (!coluna) {
        coluna = criarColuna(data.path);
        casca.appendChild(coluna);
    }
    coluna.dataset.path = data.path || '';
    let ul = coluna.querySelector(':scope > ul');
    if (!ul) {
        ul = document.createElement('ul');
        coluna.appendChild(ul);
    }
    const novos = preencherLista(ul, data.entries, !!data.agrupada);
    if (novos.length) staggerExplorerItems(trocouPasta ? ul : novos);
    ajustarLimiteDeColunas(casca);
    vigiarLarguraDasColunas();
}
async function abrirColunaDePasta(path, row) {
    const coluna = row.closest('.explorer-coluna');
    if (!coluna) return;
    const casca = coluna.parentElement;
    if (!casca || !casca.classList.contains('explorer-colunas')) return;
    const expandida = filhosInlineAbertos(row);
    const jaAberta = !!coluna.nextElementSibling && coluna.nextElementSibling.dataset.path === path;
    limparColunasDepois(casca, coluna);
    coluna.querySelectorAll('.explorer-coluna-acesa').forEach(r => r.classList.remove('explorer-coluna-acesa'));
    if (expandida) {
        expandida.classList.add('hidden');
        row.classList.remove('explorer-aberto');
        atualizarCaminhoDaArvore();
        return;
    }
    if (jaAberta) {
        atualizarCaminhoDaArvore();
        return;
    }
    const dados = await pedirLista(path).catch(() => null);
    if (!dados || dados.sem_raiz || dados.error) return;
    fecharInlineDaColuna(coluna, row);
    const lista = montarLista(dados.entries);
    if (filhosSaoPastas(dados.entries)) {
        const container = containerDeFilhos(row);
        container.innerHTML = '';
        container.appendChild(lista);
        container.classList.remove('hidden');
        container.dataset.loaded = '1';
        row.classList.add('explorer-aberto');
    } else {
        row.classList.add('explorer-coluna-acesa');
        const nova = criarColuna(path);
        nova.appendChild(tituloDaColuna(nomeDaPasta(row, path), path));
        nova.appendChild(lista);
        casca.appendChild(nova);
        ajustarLimiteDeColunas(casca);
    }
    staggerExplorerItems(lista);
    atualizarMigalhaDaArvore();
    highlightSelection();
    applyErrorMarkers();
    if (!path.startsWith(PREFIXO_ARVORE)) {
        state.currentCwdRel = dados.path || '';
        dadosDaArvore = dados;
        updateExplorerPath(dados);
        enterDir(path, false);
    }
    atualizarCaminhoDaArvore();
}
function nomeDaPasta(row, path) {
    const rotulo = row.querySelector('span');
    const texto = rotulo ? (rotulo.textContent || '').trim() : '';
    return texto || basename(path);
}
function pastasPresas(arvore) {
    const topo = arvore.getBoundingClientRect().top;
    const linhas = arvore.querySelectorAll('.explorer-row.explorer-aberto');
    let funda = null;
    for (let i = 0; i < linhas.length; i++) {
        const row = linhas[i];
        if (row.closest('.explorer-children.hidden')) continue;
        if (row.getBoundingClientRect().top < topo) funda = row;
    }
    const cadeia = [];
    let atual = funda;
    while (atual && cadeia.length < 4) {
        cadeia.unshift(nomeDaPasta(atual, atual.dataset.path));
        const li = atual.closest('.explorer-item');
        const pai = li && li.parentElement ? li.parentElement.closest('.explorer-item') : null;
        atual = pai ? pai.querySelector(':scope > .explorer-row') : null;
    }
    return cadeia;
}
export function atualizarMigalhaDaArvore() {
    const faixa = state.explorerMigalha;
    const arvore = state.explorerTree;
    if (!faixa || !arvore) return;
    if (modoColunas()) {
        faixa.classList.remove('visivel');
        return;
    }
    const cadeia = pastasPresas(arvore);
    if (!cadeia.length) {
        faixa.classList.remove('visivel');
        return;
    }
    faixa.style.left = arvore.offsetLeft + 'px';
    faixa.style.width = arvore.clientWidth + 'px';
    faixa.textContent = '';
    cadeia.forEach(function (nome, i) {
        if (i) {
            const separador = document.createElement('span');
            separador.className = 'explorer-migalha-sep';
            separador.textContent = '›';
            faixa.appendChild(separador);
        }
        const parte = document.createElement('span');
        parte.className = 'explorer-migalha-nome';
        parte.textContent = nome;
        faixa.appendChild(parte);
    });
    faixa.classList.add('visivel');
}
function ligarMigalhaDaArvore() {
    const arvore = state.explorerTree;
    if (!arvore || arvore.dataset.migalha === '1') return;
    arvore.dataset.migalha = '1';
    arvore.addEventListener('scroll', atualizarMigalhaDaArvore, { passive: true });
    window.addEventListener('resize', atualizarMigalhaDaArvore);
}
function larguraDaColuna(casca) {
    const medida = parseFloat(getComputedStyle(casca).getPropertyValue('--coluna-largura'));
    return medida > 0 ? medida : 210;
}
function maximoDeColunas(casca) {
    const largura = casca.clientWidth;
    if (!largura) return 0;
    return Math.max(2, Math.floor(largura / larguraDaColuna(casca)));
}
function ajustarLimiteDeColunas(casca) {
    if (!casca) return;
    const maximo = maximoDeColunas(casca);
    if (!maximo) return;
    let voltas = 0;
    while (casca.children.length > maximo && voltas++ < 40) {
        if (!absorverColuna(casca.lastElementChild)) break;
    }
    atualizarCaminhoDaArvore();
}
function containerDeFilhos(row) {
    const li = row.closest('.explorer-item');
    if (!li) return null;
    let container = li.querySelector(':scope > .explorer-children');
    if (!container) {
        container = document.createElement('div');
        container.className = 'explorer-children hidden';
        li.appendChild(container);
    }
    return container;
}
function filhosInlineAbertos(row) {
    const li = row.closest('.explorer-item');
    if (!li) return null;
    const container = li.querySelector(':scope > .explorer-children');
    if (!container || container.classList.contains('hidden')) return null;
    return container;
}
function fecharInlineDaColuna(coluna, row) {
    if (!coluna || !row) return;
    const li = row.closest('.explorer-item');
    const ul = li ? li.parentElement : null;
    if (!ul) return;
    ul.querySelectorAll(':scope > .explorer-item > .explorer-children').forEach(container => {
        const irmao = container.parentElement;
        const irmaoRow = irmao ? irmao.querySelector(':scope > .explorer-row') : null;
        if (!irmaoRow || irmaoRow === row || irmaoRow.dataset.raiz === '1') return;
        container.classList.add('hidden');
        irmaoRow.classList.remove('explorer-aberto');
    });
}
function fecharDentroDaRow(row, incluirPropria) {
    const li = row ? row.closest('.explorer-item') : null;
    if (!li) return;
    li.querySelectorAll('.explorer-row.explorer-coluna-acesa').forEach(r => {
        if (r !== row || incluirPropria) r.classList.remove('explorer-coluna-acesa');
    });
    li.querySelectorAll('.explorer-row.explorer-aberto').forEach(r => {
        if (r === row && !incluirPropria) return;
        r.classList.remove('explorer-aberto');
        const item = r.closest('.explorer-item');
        const container = item ? item.querySelector(':scope > .explorer-children') : null;
        if (container) container.classList.add('hidden');
    });
}
function linhaDaColuna(coluna, path) {
    if (!coluna || !path) return null;
    const linhas = coluna.querySelectorAll('.explorer-row');
    for (let i = 0; i < linhas.length; i++) {
        if (linhas[i].dataset.path === path) return linhas[i];
    }
    return null;
}
function linhaDaRaizDaColuna(casca) {
    return casca ? casca.querySelector('.explorer-row[data-raiz="1"]') : null;
}
function filhosSaoPastas(entries) {
    if (!entries || !entries.length) return false;
    return entries.every(e => e.tipo === 'dir' || e.tipo === 'grupo');
}
function absorverColuna(coluna) {
    if (!coluna || !coluna.parentElement) return false;
    const irmaos = Array.from(coluna.parentElement.children);
    const indice = irmaos.indexOf(coluna);
    if (indice < 1) return false;
    const ul = coluna.querySelector(':scope > ul');
    const row = ul ? linhaDaColuna(irmaos[indice - 1], coluna.dataset.path) : null;
    if (!row) return false;
    const container = containerDeFilhos(row);
    if (!container) return false;
    container.innerHTML = '';
    container.appendChild(ul);
    container.classList.remove('hidden');
    container.dataset.loaded = '1';
    row.classList.add('explorer-aberto');
    coluna.remove();
    return true;
}
function vigiarLarguraDasColunas() {
    if (observadorDeLargura || typeof ResizeObserver !== 'function' || !state.explorerTree) return;
    observadorDeLargura = new ResizeObserver(() => {
        ajustarLimiteDeColunas(state.explorerTree.querySelector(':scope > .explorer-colunas'));
    });
    observadorDeLargura.observe(state.explorerTree);
}
export function openFile(path, row) {
    if (!row) row = findExplorerRow(path);
    selectEntry(path, 'file');
    if (abreNoViewer(path) || /\.(html?|php5?|phtml)$/i.test(path)) {
        pinPreview(path);
        window.dispatchEvent(new CustomEvent('axio-preview-open', { detail: { path: path } }));
        abrirCodigoDoPreview(path);
        return;
    }
    if (!state.monaco) {
        state.pendingFile = path;
        state.pendingLogMode = false;
        state.pendingSnippet = null;
        setView('editor');
        state.wsStatus.textContent = 'editor: carregando...';
        anunciarArquivoAberto(path);
        return;
    }
    openFileInEditor(path, { preview: true }).then(() => anunciarArquivoAberto(path));
}
function anunciarArquivoAberto(path) {
    window.dispatchEvent(new CustomEvent('axio-editor-file-open', { detail: { path: path } }));
}
function abrirCodigoDoPreview(path) {
    openFileInEditor(path, { preview: true, manterVista: true }).then(() => anunciarArquivoAberto(path));
}
export function selectEntry(path, tipo) {
    state.selectedPath = path;
    state.selectedEntryType = tipo || 'file';
    state.trashSelectedId = null;
    state.trashSelectedName = null;
    document.querySelectorAll('.trash-item').forEach(el => el.classList.remove('trash-item-selected'));
    highlightSelection();
    updateExplorerToolbar();
}
export function highlightSelection() {
    document.querySelectorAll('.explorer-file').forEach(r => r.classList.remove('explorer-selected'));
    document.querySelectorAll('.explorer-dir').forEach(r => r.classList.remove('explorer-dir-selected'));
    if (!state.selectedPath) return;
    const row = findExplorerRow(state.selectedPath);
    if (!row) return;
    if (state.selectedEntryType === 'dir') {
        row.classList.add('explorer-dir-selected');
    } else {
        row.classList.add('explorer-selected');
    }
}
export function deselectEntry() {
    state.selectedPath = null;
    state.selectedEntryType = null;
    highlightSelection();
    updateExplorerToolbar();
}
export function currentDir() {
    return state.currentCwdRel || '';
}
export function getLanguage(path) {
    const ext = (path.split('.').pop() || '').toLowerCase();
    const map = {
        py: 'python', js: 'javascript', mjs: 'javascript', cjs: 'javascript',
        ts: 'typescript', tsx: 'typescript', jsx: 'javascript',
        html: 'html', htm: 'html', css: 'css', scss: 'scss', less: 'less',
        json: 'json', md: 'markdown', cpp: 'cpp', cc: 'cpp', h: 'cpp', hpp: 'cpp',
        c: 'c', sh: 'shell', bash: 'shell', sql: 'sql', yaml: 'yaml', yml: 'yaml',
        xml: 'xml', java: 'java', cs: 'csharp', go: 'go', rs: 'rust', php: 'php',
        rb: 'ruby', swift: 'swift', kt: 'kotlin', lua: 'lua', r: 'r'
    };
    return map[ext] || 'plaintext';
}
export const errorMarkerFiles = new Set();

export function refreshErrorMarkers() {
    if (!state.editor || !state.monaco || !state.currentFile) return;
    const model = state.editor.getModel();
    if (!model) return;
    const markers = state.monaco.editor.getModelMarkers({ resource: model.uri });
    const hasError = markers.some(m => m.severity === state.monaco.MarkerSeverity.Error);
    if (hasError) {
        errorMarkerFiles.add(state.currentFile);
    } else {
        errorMarkerFiles.delete(state.currentFile);
    }
    applyErrorMarkers();
}
export function applyErrorMarkers() {
    if (!state.explorerTree || typeof findExplorerRow !== 'function') return;
    state.explorerTree.querySelectorAll('.explorer-error').forEach(el => el.classList.remove('explorer-error'));
    errorMarkerFiles.forEach(path => {
        const row = findExplorerRow(path);
        if (row) row.classList.add('explorer-error');
        const segs = path.split('/');
        segs.pop();
        let acc = '';
        for (let i = 0; i < segs.length; i++) {
            acc = acc ? acc + '/' + segs[i] : segs[i];
            const dirRow = findExplorerRow(acc);
            if (dirRow) dirRow.classList.add('explorer-error');
        }
    });
}

loadExplorerOnce();
ligarPrefetchDePastas();
ligarBotaoDeOcultos();
ligarMigalhaDaArvore();
window.addEventListener('axio-explorer-layout', () => { loadExplorer(); });
