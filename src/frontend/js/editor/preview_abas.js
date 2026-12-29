import { state } from './state.js';
import { nomeDe } from './familia_ficheiro.js';
import { ordenarPorChaves, tornarAbasArrastaveis } from './arrastar_abas.js';

const PAGINA_INICIAL = 'https://www.google.com/';
const MAX_FECHADAS = 8;
const LIMITE_ABAS_SOLTAS = 3;
const ABAS_POR_AREA = 'axio-preview-por-area';
const ABAS_ANTIGAS_POR_PASTA = 'axio-abas-do-preview';
const LARGURA_DO_MENU = 250;
const ALTURA_DO_MENU = 130;
const SVG_PINO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 17v5"/><path d="M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>';

const SVG_INCOGNITO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 12.5a2.5 2.5 0 1 0 5 0h-5z"/><path d="M13.5 12.5a2.5 2.5 0 1 0 5 0h-5z"/><path d="M10.5 12.5h3"/><path d="M4 12l1.5-5.5a2 2 0 0 1 1.9-1.5h9.2a2 2 0 0 1 1.9 1.5L20 12"/></svg>';

let aoTrocarDeAba = null;
let aoMudarAbas = null;
let abaDoMenu = null;
let alvoPedido = '';
let quandoPedido = 0;
const ESPERA_DO_PEDIDO = 2500;

export function definirAoTrocarDeAba(fn) {
    aoTrocarDeAba = fn;
}

export function definirAoMudarAbas(fn) {
    aoMudarAbas = fn;
}

function avisarMudancaDeAbas() {
    if (!aoMudarAbas) return;
    aoMudarAbas({
        area: chaveDaArea(),
        ativa: state.previewAbaAtiva || '',
        abas: state.previewAbas.map((aba) => ({ id: aba.id, tipo: aba.tipo, alvo: aba.alvo, anon: aba.anon || '' })),
    });
}

export function abaAtiva() {
    return state.previewAbas.find((aba) => aba.id === state.previewAbaAtiva) || null;
}

export function enderecoDaAbaAtiva() {
    const aba = abaAtiva();
    return aba ? aba.alvo : '';
}

function pastaDoProjetoAtual() {
    const alvo = document.querySelector('[data-pasta-aplicada]');
    return alvo ? String(alvo.dataset.pastaAplicada || '') : '';
}

function chaveDaArea() {
    try {
        const viva = window.__axioAreaAtiva;
        if (typeof viva === 'function') return String(viva() || '') || 'principal';
    } catch (erro) {
        return '';
    }
    return '';
}

function lerAbasDeTodas() {
    try {
        return JSON.parse(localStorage.getItem(ABAS_POR_AREA) || '{}') || {};
    } catch (erro) {
        return {};
    }
}

function gravarAbasDeTodas(tudo) {
    try {
        localStorage.setItem(ABAS_POR_AREA, JSON.stringify(tudo));
    } catch (erro) {
        return;
    }
}

export function abasGuardadasDaArea(chave) {
    const dona = chave || chaveDaArea();
    if (!dona) return null;
    const guardado = lerAbasDeTodas()[dona];
    return guardado && Array.isArray(guardado.abas) ? guardado : null;
}

export function limparAbasDaArea(chave) {
    const dona = chave || chaveDaArea();
    if (!dona) return;
    const tudo = lerAbasDeTodas();
    if (!(dona in tudo)) return;
    delete tudo[dona];
    gravarAbasDeTodas(tudo);
}

export function guardarAbaNaArea(chave, tipo, alvo) {
    const dona = String(chave || '').trim();
    const texto = String(alvo || '').trim();
    if (!dona || !texto) return null;
    const tudo = lerAbasDeTodas();
    const guardado = tudo[dona] && Array.isArray(tudo[dona].abas) ? tudo[dona] : { abas: [], ativaIndex: 0, fechadas: [], seq: 0 };
    const nome = tipo === 'web' ? nomeDaAbaWeb(texto) : (nomeDe(texto) || 'Ficheiro');
    const casa = (aba) => aba.tipo === tipo
        && (mesmaAbaDe(aba, texto) || (tipo === 'web' && mesmoSiteWeb(aba.alvo, texto)));
    const jaAberta = guardado.abas.find(casa);
    if (jaAberta) jaAberta.alvo = alvoLimpo(texto);
    else guardado.abas.push({ tipo: tipo, alvo: alvoLimpo(texto), fixada: false, nome: nome });
    guardado.ativaIndex = Math.max(0, guardado.abas.findIndex(casa));
    tudo[dona] = guardado;
    gravarAbasDeTodas(tudo);
    return guardado;
}

function gravarAbasDaArea() {
    const dona = chaveDaArea();
    if (!dona) return;
    const tudo = lerAbasDeTodas();
    tudo[dona] = {
        abas: state.previewAbas.map((aba) => ({ tipo: aba.tipo, alvo: alvoLimpo(aba.alvo), fixada: !!aba.fixada, nome: aba.nome, anon: aba.anon || '', favicon: aba.favicon || '', faviconDe: aba.faviconDe || '' })),
        ativaIndex: Math.max(0, state.previewAbas.findIndex((aba) => aba.id === state.previewAbaAtiva)),
        fechadas: state.previewAbasFechadas.map((item) => ({ tipo: item.tipo, alvo: item.alvo, fixada: !!item.fixada, nome: item.nome })),
        seq: state.previewAbaSeq || 0,
    };
    gravarAbasDeTodas(tudo);
}

const HISTORICO_POR_PROJETO = 'axio-historico-preview';
const MAX_HISTORICO = 40;
let ultimoNoHistorico = '';

function alvoLimpo(alvo) {
    return String(alvo || '').replace(/[?&]zx=\d+/g, '').replace(/[?&]$/, '');
}

function pedirAlvo(alvo) {
    alvoPedido = String(alvo || '').trim();
    quandoPedido = Date.now();
}

function pedidoAindaVale(url) {
    if (!alvoPedido) return true;
    if (mesmaChave(url, alvoPedido)) {
        alvoPedido = '';
        return true;
    }
    if (Date.now() - quandoPedido < ESPERA_DO_PEDIDO) return false;
    alvoPedido = '';
    return true;
}

function lerHistorico() {
    try {
        return JSON.parse(localStorage.getItem(HISTORICO_POR_PROJETO) || '{}') || {};
    } catch (erro) {
        return {};
    }
}

function gravarHistorico(tudo) {
    try {
        localStorage.setItem(HISTORICO_POR_PROJETO, JSON.stringify(tudo));
    } catch (erro) {
        return;
    }
}

function registarNoHistorico(aba) {
    const pasta = pastaDoProjetoAtual();
    if (!pasta || !aba || !aba.alvo) return;
    const alvo = alvoLimpo(aba.alvo);
    const marca = aba.tipo + '|' + alvo;
    if (marca === ultimoNoHistorico) return;
    ultimoNoHistorico = marca;
    const tudo = lerHistorico();
    const chave = pasta.toLowerCase();
    const lista = Array.isArray(tudo[chave]) ? tudo[chave] : [];
    const semRepetido = lista.filter((item) => !(alvoLimpo(item.alvo) === alvo && item.tipo === aba.tipo));
    const tituloDaqui = alvoLimpo(aba.tituloDe) === alvo ? String(aba.titulo || '') : '';
    semRepetido.unshift({
        tipo: aba.tipo,
        alvo,
        nome: aba.nome || alvo,
        titulo: tituloDaqui,
        quando: Date.now()
    });
    tudo[chave] = semRepetido.slice(0, MAX_HISTORICO);
    gravarHistorico(tudo);
}

function atualizarTituloNoHistorico(alvo, tipo, titulo) {
    const pasta = pastaDoProjetoAtual();
    if (!pasta || !titulo) return;
    const tudo = lerHistorico();
    const chave = pasta.toLowerCase();
    const lista = Array.isArray(tudo[chave]) ? tudo[chave] : [];
    const limpo = alvoLimpo(alvo);
    for (const item of lista) {
        if (item.tipo !== tipo || alvoLimpo(item.alvo) !== limpo) continue;
        if (item.titulo === titulo) return;
        item.titulo = titulo;
        gravarHistorico(tudo);
        return;
    }
}

function listaDoHistorico() {
    const pasta = pastaDoProjetoAtual();
    if (!pasta) return [];
    const lista = lerHistorico()[pasta.toLowerCase()];
    return Array.isArray(lista) ? lista : [];
}

function tituloDoItem(item) {
    const texto = String((item && (item.titulo || item.nome)) || '').trim();
    return texto || String((item && item.alvo) || '');
}

function chaveDoDia(quando) {
    const data = new Date(quando);
    if (isNaN(data.getTime())) return '0000-00-00';
    return data.getFullYear() + '-' + String(data.getMonth() + 1).padStart(2, '0') + '-' + String(data.getDate()).padStart(2, '0');
}

function rotuloDoDia(chave) {
    if (chave === '0000-00-00') return 'Sem data';
    const [ano, mes, dia] = chave.split('-').map(Number);
    const data = new Date(ano, mes - 1, dia);
    const hoje = new Date();
    hoje.setHours(0, 0, 0, 0);
    const dias = Math.round((hoje - data) / 86400000);
    const longo = data.toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
    if (dias === 0) return 'Hoje — ' + longo;
    if (dias === 1) return 'Ontem — ' + longo;
    return longo.charAt(0).toUpperCase() + longo.slice(1);
}

const SVG_ARQUIVO = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3v5h5"/><path d="M19 8v11a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7z"/></svg>';

function iconeDoItem(item) {
    const caixa = document.createElement('span');
    caixa.className = 'ph-icone';
    const host = item.tipo === 'web' ? nomeDaAbaWeb(item.alvo) : '';
    if (!host) {
        caixa.innerHTML = SVG_ARQUIVO;
        return caixa;
    }
    const imagem = document.createElement('img');
    imagem.width = 18;
    imagem.height = 18;
    imagem.alt = '';
    imagem.src = 'https://www.google.com/s2/favicons?domain=' + encodeURIComponent(host) + '&sz=32';
    imagem.addEventListener('error', () => caixa.replaceChildren(document.createTextNode(host.charAt(0).toUpperCase())));
    caixa.appendChild(imagem);
    return caixa;
}

function linhaDoHistorico(item) {
    const linha = document.createElement('button');
    linha.type = 'button';
    linha.className = 'ph-linha';
    linha.title = item.alvo;
    const hora = document.createElement('span');
    hora.className = 'ph-hora';
    const quando = new Date(item.quando);
    hora.textContent = isNaN(quando.getTime()) ? '' : quando.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    const texto = document.createElement('span');
    texto.className = 'ph-texto';
    const nome = document.createElement('span');
    nome.className = 'ph-nome';
    nome.textContent = tituloDoItem(item);
    const dominio = document.createElement('span');
    dominio.className = 'ph-dominio';
    dominio.textContent = item.tipo === 'web' ? nomeDaAbaWeb(item.alvo) : 'arquivo do projeto';
    texto.append(nome, dominio);
    linha.append(hora, iconeDoItem(item), texto);
    linha.addEventListener('click', () => {
        esconderHistorico();
        if (item.tipo === 'web') abrirAbaWeb(item.alvo);
        else abrirAbaDeFicheiro(item.alvo);
    });
    return linha;
}

export function pintarHistorico(filtro) {
    const lista = state.previewHistoricoLista;
    if (!lista) return;
    const busca = String(filtro || '').trim().toLowerCase();
    const itens = listaDoHistorico().filter((item) => {
        if (!busca) return true;
        return [tituloDoItem(item), item.alvo, nomeDaAbaWeb(item.alvo)].join(' ').toLowerCase().includes(busca);
    });
    lista.replaceChildren();
    if (!itens.length) {
        const vazio = document.createElement('div');
        vazio.className = 'ph-vazio';
        vazio.textContent = busca ? 'Nenhuma página encontrada.' : 'Nada visitado neste projeto ainda.';
        lista.appendChild(vazio);
        return;
    }
    const grupos = new Map();
    for (const item of itens) {
        const chave = chaveDoDia(item.quando);
        if (!grupos.has(chave)) grupos.set(chave, []);
        grupos.get(chave).push(item);
    }
    for (const [chave, doDia] of grupos) {
        const grupo = document.createElement('div');
        grupo.className = 'ph-grupo';
        const titulo = document.createElement('div');
        titulo.className = 'ph-grupo-titulo';
        titulo.textContent = rotuloDoDia(chave);
        grupo.appendChild(titulo);
        for (const item of doDia) grupo.appendChild(linhaDoHistorico(item));
        lista.appendChild(grupo);
    }
}

export function esconderHistorico() {
    if (!state.previewHistoricoAberto) return;
    state.previewHistoricoAberto = false;
    if (state.previewHistoricoPagina) state.previewHistoricoPagina.classList.remove('aberto');
    window.dispatchEvent(new Event('axio-preview-historico'));
}

export function alternarHistorico() {
    if (state.previewHistoricoAberto) {
        esconderHistorico();
        return;
    }
    state.previewHistoricoAberto = true;
    if (state.previewHistoricoBusca) state.previewHistoricoBusca.value = '';
    pintarHistorico('');
    if (state.previewVazio) state.previewVazio.classList.add('hidden');
    if (state.previewHistoricoPagina) state.previewHistoricoPagina.classList.add('aberto');
    window.dispatchEvent(new Event('axio-preview-historico'));
    if (state.previewHistoricoBusca) state.previewHistoricoBusca.focus();
}

function ordenarAbas() {
    state.previewAbas.sort((a, b) => (b.fixada ? 1 : 0) - (a.fixada ? 1 : 0));
}

function guardarFechada(aba) {
    state.previewAbasFechadas.push({ tipo: aba.tipo, alvo: aba.alvo, fixada: !!aba.fixada });
    if (state.previewAbasFechadas.length > MAX_FECHADAS) state.previewAbasFechadas.shift();
}

function mesmaChave(a, b) {
    const limpar = (valor) => String(valor || '').trim().replace(/[\\/]+$/, '').replace(/\//g, '\\').toLowerCase();
    return limpar(a) === limpar(b);
}

function mesmoEnderecoWeb(a, b) {
    try {
        const x = new URL(a);
        const y = new URL(b);
        const semBarra = (caminho) => caminho.replace(/\/+$/, '');
        const consulta = (u) => String(u.search || '').replace(/[?&]zx=\d+/g, '').replace(/[?&]$/, '');
        return x.origin === y.origin
            && semBarra(x.pathname) === semBarra(y.pathname)
            && consulta(x) === consulta(y)
            && String(x.hash || '') === String(y.hash || '');
    } catch (erro) {
        return mesmaChave(a, b);
    }
}

function siteComparavel(url) {
    try {
        const alvo = new URL(url);
        if (alvo.protocol !== 'http:' && alvo.protocol !== 'https:') return '';
        const host = (alvo.hostname || '').toLowerCase();
        if (!host || /^[\d.]+$/.test(host)) return host;
        const partes = host.replace(/^www\./, '').split('.');
        if (partes.length <= 2) return partes.join('.');
        const segundo = partes[partes.length - 2];
        const tld = partes[partes.length - 1];
        if (['com', 'net', 'org', 'gov', 'edu', 'co', 'ind', 'ac'].includes(segundo) && tld.length === 2) {
            return partes.slice(-3).join('.');
        }
        return partes.slice(-2).join('.');
    } catch (erro) {
        return '';
    }
}

function mesmoSiteWeb(a, b) {
    const x = siteComparavel(a);
    const y = siteComparavel(b);
    return !!x && x === y;
}

function mesmaAbaDe(aba, alvo) {
    if (aba.anon) return false;
    return aba.tipo === 'web' ? mesmoEnderecoWeb(aba.alvo, alvo) : mesmaChave(aba.alvo, alvo);
}

function nomeDaAbaWeb(url) {
    try {
        const alvo = new URL(url);
        if (alvo.protocol === 'file:') {
            const partes = decodeURIComponent(alvo.pathname).split('/').filter(Boolean);
            return partes.pop() || url;
        }
        return (alvo.host || url).replace(/^www\./, '');
    } catch (erro) {
        return url;
    }
}

function criar(tipo, alvo, fixada, anon) {
    const aba = {
        id: 'paba-' + (++state.previewAbaSeq),
        tipo,
        alvo,
        fixada: !!fixada,
        anon: anon || '',
        titulo: '',
        tituloDe: '',
        favicon: '',
        faviconDe: '',
        nome: tipo === 'web' ? nomeDaAbaWeb(alvo) : (nomeDe(alvo) || 'Ficheiro')
    };
    state.previewAbas.push(aba);
    ordenarAbas();
    return aba;
}

function pintarEndereco() {
    if (!state.previewAddress) return;
    if (document.activeElement === state.previewAddress) return;
    state.previewAddress.value = enderecoDaAbaAtiva();
}

function enderecoDoFavicon(aba) {
    const alvo = String(aba.alvo || '');
    if (aba.favicon && alvoLimpo(aba.faviconDe) === alvoLimpo(alvo)) return aba.favicon;
    if (aba.anon) return '';
    try {
        const url = new URL(alvo);
        if (!/^https?:$/.test(url.protocol)) return '';
        const host = url.hostname.replace(/^www\./, '');
        if (!host || !host.includes('.')) return '';
        return 'https://www.google.com/s2/favicons?domain=' + encodeURIComponent(host) + '&sz=32';
    } catch (erro) {
        return '';
    }
}

function montarBotao(aba) {
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = 'preview-tab';
    botao.dataset.aba = aba.id;
    botao.setAttribute('role', 'tab');
    const nome = document.createElement('span');
    nome.className = 'preview-tab-nome';
    nome.textContent = aba.nome;
    const fechar = document.createElement('span');
    fechar.className = 'preview-tab-x';
    fechar.textContent = '×';
    fechar.title = 'Fechar';
    const pino = document.createElement('span');
    pino.className = 'preview-tab-pino';
    pino.innerHTML = SVG_PINO;
    const anonimo = document.createElement('span');
    anonimo.className = 'preview-tab-anon';
    anonimo.innerHTML = SVG_INCOGNITO;
    const favicon = document.createElement('img');
    favicon.className = 'preview-tab-favicon';
    favicon.alt = '';
    favicon.width = 14;
    favicon.height = 14;
    favicon.draggable = false;
    favicon.addEventListener('error', () => { favicon.style.visibility = 'hidden'; });
    botao.append(pino, anonimo, favicon, nome, fechar);
    botao.addEventListener('click', (evento) => {
        if (evento.target === fechar) {
            fecharAba(aba.id);
            return;
        }
        ativar(aba.id);
    });
    botao.addEventListener('contextmenu', (evento) => {
        evento.preventDefault();
        abrirMenuDaAba(aba, evento.clientX, evento.clientY);
    });
    return botao;
}

function botaoDaAba(id) {
    return Array.from(state.previewTabs.children)
        .find((elemento) => elemento.dataset && elemento.dataset.aba === id) || null;
}

function pintar() {
    if (!state.previewTabs) return;
    for (const botao of Array.from(state.previewTabs.querySelectorAll('.preview-tab'))) {
        if (!state.previewAbas.some((aba) => aba.id === botao.dataset.aba)) botao.remove();
    }
    for (const aba of state.previewAbas) {
        let botao = botaoDaAba(aba.id);
        if (!botao) botao = montarBotao(aba);
        botao.classList.toggle('preview-tab-ativa', aba.id === state.previewAbaAtiva);
        botao.classList.toggle('preview-tab-fixada', !!aba.fixada);
        botao.classList.toggle('preview-tab-so-favicon', !!aba.fixada && aba.tipo === 'web' && !!enderecoDoFavicon(aba));
        botao.classList.toggle('preview-tab-anonima', !!aba.anon);
        botao.title = aba.alvo;
        const nome = botao.querySelector('.preview-tab-nome');
        if (nome.textContent !== aba.nome) nome.textContent = aba.nome;
        const favicon = botao.querySelector('.preview-tab-favicon');
        if (favicon) {
            const endereco = aba.tipo === 'web' ? enderecoDoFavicon(aba) : '';
            if (!endereco) {
                favicon.style.display = 'none';
            } else {
                favicon.style.display = '';
                if (favicon.dataset.endereco !== endereco) {
                    favicon.dataset.endereco = endereco;
                    favicon.style.visibility = '';
                    favicon.src = endereco;
                }
            }
        }
        state.previewTabs.appendChild(botao);
    }
    pintarEndereco();
    gravarAbasDaArea();
    registarNoHistorico(abaAtiva());
    avisarMudancaDeAbas();
}

let arranqueFeito = false;

export function observarAreaDoPreview() {
    let tentativas = 0;
    const passo = setInterval(() => {
        tentativas += 1;
        const dona = chaveDaArea();
        if (dona) {
            clearInterval(passo);
            if (!arranqueFeito) {
                arranqueFeito = true;
                restaurarAbasDoPreview(null);
            }
            return;
        }
        if (tentativas > 200) clearInterval(passo);
    }, 100);
}

let previewSujo = false;

export function marcarPreviewSujo(valor) {
    previewSujo = !!valor;
}

export function previewPrecisaRecarregar() {
    return previewSujo;
}

export function restaurarAbasDoPreview(foto) {
    const origem = foto && Array.isArray(foto.abas) ? foto : (abasGuardadasDaArea() || { abas: [] });
    state.previewAbas = origem.abas.map((item) => ({
        id: 'paba-' + (++state.previewAbaSeq),
        tipo: item.tipo === 'web' ? 'web' : 'ficheiro',
        alvo: item.alvo,
        fixada: !!item.fixada,
        anon: item.anon || '',
        favicon: item.favicon || '',
        faviconDe: item.faviconDe || '',
        nome: item.nome || (item.tipo === 'web' ? nomeDaAbaWeb(item.alvo) : (nomeDe(item.alvo) || 'Ficheiro')),
    }));
    state.previewAbasFechadas = Array.isArray(origem.fechadas)
        ? origem.fechadas.map((item) => ({ tipo: item.tipo, alvo: item.alvo, fixada: !!item.fixada, nome: item.nome }))
        : [];
    if (origem.seq > state.previewAbaSeq) state.previewAbaSeq = origem.seq;
    const indice = Number.isInteger(origem.ativaIndex) ? origem.ativaIndex : 0;
    const escolhida = state.previewAbas[indice] || state.previewAbas[0] || null;
    state.previewAbaAtiva = escolhida ? escolhida.id : '';
    if (escolhida && escolhida.tipo === 'web') pedirAlvo(escolhida.alvo);
    pintar();
    previewSujo = true;
    return abaAtiva();
}

function focar(id, avisar) {
    const aba = state.previewAbas.find((a) => a.id === id);
    if (!aba) return null;
    const mudou = state.previewAbaAtiva !== id;
    state.previewAbaAtiva = id;
    if (mudou) pedirAlvo(aba.alvo);
    pintar();
    if (mudou && avisar && aoTrocarDeAba) aoTrocarDeAba(aba);
    return aba;
}

function ativar(id) {
    return focar(id, true);
}

export function ativarAlvoJaCarregado(alvo, tipo, aoReaproveitar) {
    const texto = String(alvo || '').trim();
    if (!texto) return null;
    pedirAlvo(texto);
    let existente = state.previewAbas.find((aba) => aba.tipo === tipo && mesmaAbaDe(aba, texto));
    let doMesmoSite = false;
    if (!existente && tipo === 'web') {
        existente = state.previewAbas.find((aba) => aba.tipo === 'web' && !aba.anon && mesmoSiteWeb(aba.alvo, texto));
        doMesmoSite = !!existente;
    }
    const aba = existente || criar(tipo, texto);
    const trocou = !mesmaChave(aba.alvo, texto);
    if (trocou) {
        aba.titulo = '';
        aba.tituloDe = '';
        aba.favicon = '';
        aba.faviconDe = '';
    }
    aba.alvo = texto;
    aba.nome = tipo === 'web' ? nomeDaAbaWeb(texto) : (nomeDe(texto) || aba.nome);
    const resultado = focar(aba.id, false);
    if (doMesmoSite && trocou && typeof aoReaproveitar === 'function') aoReaproveitar(aba);
    return resultado;
}

function reordenar(ordem) {
    ordenarPorChaves(state.previewAbas, ordem, (aba) => aba.id);
    ordenarAbas();
    pintar();
}

export function abrirAbaDeFicheiro(caminho) {
    const alvo = String(caminho || '').trim();
    if (!alvo) return null;
    const existente = state.previewAbas.find((aba) => aba.tipo === 'ficheiro' && mesmaChave(aba.alvo, alvo));
    if (existente) {
        existente.alvo = alvo;
        existente.nome = nomeDe(alvo) || existente.nome;
        return ativar(existente.id);
    }
    return ativar(criar('ficheiro', alvo).id);
}

export function abrirAbaWeb(url, mesmaAba) {
    const alvo = String(url || '').trim();
    if (!alvo) return null;
    const ativa = abaAtiva();
    pedirAlvo(alvo);
    const jaAberta = state.previewAbas.find((aba) => mesmaAbaDe(aba, alvo));
    if (jaAberta) {
        return ativar(jaAberta.id);
    }
    if (ativa && !ativa.fixada && (mesmaAba || ativa.tipo === 'web')) {
        ativa.tipo = 'web';
        if (!mesmaChave(alvo, ativa.alvo)) {
            ativa.titulo = '';
            ativa.tituloDe = '';
            ativa.favicon = '';
            ativa.faviconDe = '';
        }
        ativa.alvo = alvo;
        ativa.nome = nomeDaAbaWeb(alvo);
        pintar();
        if (aoTrocarDeAba) aoTrocarDeAba(ativa);
        limparAbasRepetidas();
        return ativa;
    }
    const nova = ativar(criar('web', alvo).id);
    limparAbasRepetidas();
    return nova;
}

export function novaAba() {
    pedirAlvo(PAGINA_INICIAL);
    return ativar(criar('web', PAGINA_INICIAL).id);
}

export function novaAbaAnonima() {
    const anon = 'a' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
    pedirAlvo(PAGINA_INICIAL);
    const aba = criar('web', PAGINA_INICIAL, false, anon);
    aba.nome = 'Anônima';
    return ativar(aba.id);
}

export function listarAbasDoPreview() {
    return state.previewAbas.map((aba) => ({
        id: aba.id,
        tipo: aba.tipo,
        alvo: aba.alvo,
        nome: aba.nome,
        fixada: !!aba.fixada,
        anon: !!aba.anon,
        favicon: !!aba.favicon,
        ativa: aba.id === state.previewAbaAtiva
    }));
}

export function limparAbasRepetidas() {
    const mantidas = [];
    const remover = [];
    state.previewAbas.forEach((aba) => {
        if (aba.anon) {
            mantidas.push(aba);
            return;
        }
        const indice = mantidas.findIndex((outra) => outra.tipo === aba.tipo && mesmaAbaDe(outra, aba.alvo));
        if (indice === -1) {
            mantidas.push(aba);
            return;
        }
        const gemea = mantidas[indice];
        if (gemea.fixada && !aba.fixada) {
            remover.push(aba);
            return;
        }
        if (aba.fixada && !gemea.fixada) {
            remover.push(gemea);
            mantidas[indice] = aba;
            return;
        }
        if (aba.id === state.previewAbaAtiva) {
            remover.push(gemea);
            mantidas[indice] = aba;
            return;
        }
        remover.push(aba);
    });
    const soltas = mantidas.filter((aba) => !aba.fixada && aba.tipo === 'web' && !aba.anon);
    if (soltas.length > LIMITE_ABAS_SOLTAS) {
        soltas.slice(0, soltas.length - LIMITE_ABAS_SOLTAS).forEach((aba) => {
            if (aba.id !== state.previewAbaAtiva) remover.push(aba);
        });
    }
    if (!remover.length) return 0;
    remover.forEach((aba) => {
        const indice = state.previewAbas.indexOf(aba);
        if (indice !== -1) state.previewAbas.splice(indice, 1);
    });
    if (!state.previewAbas.some((aba) => aba.id === state.previewAbaAtiva)) {
        const ultima = state.previewAbas[state.previewAbas.length - 1];
        state.previewAbaAtiva = ultima ? ultima.id : null;
    }
    pintar();
    if (aoTrocarDeAba) aoTrocarDeAba(abaAtiva());
    return remover.length;
}

export function fecharAba(id) {
    const indice = state.previewAbas.findIndex((aba) => aba.id === id);
    if (indice === -1) return;
    const eraAtiva = state.previewAbaAtiva === id;
    const fora = state.previewAbas[indice];
    state.previewAbas.splice(indice, 1);
    if (fora.anon) {
        if (typeof window !== 'undefined' && typeof CustomEvent === 'function') {
            window.dispatchEvent(new CustomEvent('axio-preview-anonima-fechada', { detail: { anon: fora.anon } }));
        }
    } else {
        guardarFechada(fora);
    }
    if (eraAtiva) {
        const vizinha = state.previewAbas[indice - 1] || state.previewAbas[0] || null;
        state.previewAbaAtiva = vizinha ? vizinha.id : null;
    }
    pintar();
    if (aoTrocarDeAba) aoTrocarDeAba(abaAtiva());
}

export function escolherAba(termo) {
    const texto = String(termo || '').trim();
    if (!texto) return null;
    const alvo = texto.toLowerCase();
    const aba = state.previewAbas.find((outra) => outra.id === texto)
        || state.previewAbas.find((outra) => String(outra.nome || '').toLowerCase() === alvo)
        || state.previewAbas.find((outra) => String(outra.alvo || '').toLowerCase().includes(alvo));
    if (!aba) return null;
    return ativar(aba.id);
}

export function fecharAbaPorTermo(termo) {
    const texto = String(termo || '').trim();
    const alvo = texto.toLowerCase();
    let aba = (!texto || alvo === 'ativa') ? abaAtiva() : null;
    if (!aba && texto) {
        aba = state.previewAbas.find((outra) => outra.id === texto)
            || state.previewAbas.find((outra) => String(outra.nome || '').toLowerCase() === alvo)
            || state.previewAbas.find((outra) => String(outra.alvo || '').toLowerCase().includes(alvo))
            || null;
    }
    if (!aba) return null;
    const copia = { id: aba.id, nome: aba.nome, alvo: aba.alvo, tipo: aba.tipo };
    fecharAba(aba.id);
    return copia;
}

function abrirMenuDaAba(aba, x, y) {
    if (!state.previewTabMenu) return;
    abaDoMenu = aba;
    if (state.previewCtxReabrir) state.previewCtxReabrir.disabled = !state.previewAbasFechadas.length;
    if (state.previewCtxFixar) state.previewCtxFixar.disabled = !aba;
    if (state.previewCtxFechar) state.previewCtxFechar.disabled = !aba;
    if (aba && state.previewCtxFixarRotulo) {
        state.previewCtxFixarRotulo.textContent = aba.fixada ? 'Desafixar a aba' : 'Fixar a aba';
    }
    state.previewTabMenu.style.left = Math.max(8, Math.min(x, window.innerWidth - LARGURA_DO_MENU)) + 'px';
    state.previewTabMenu.style.top = Math.max(8, Math.min(y, window.innerHeight - ALTURA_DO_MENU)) + 'px';
    state.previewTabMenu.classList.add('menu-open');
}

function fecharMenuDaAba() {
    if (state.previewTabMenu) state.previewTabMenu.classList.remove('menu-open');
    abaDoMenu = null;
}

function reabrirFechada() {
    const guardada = state.previewAbasFechadas.pop();
    if (!guardada) return null;
    const existente = state.previewAbas.find((aba) => aba.tipo === guardada.tipo && mesmaAbaDe(aba, guardada.alvo));
    const aba = existente || criar(guardada.tipo, guardada.alvo, guardada.fixada);
    if (guardada.fixada && !aba.fixada) {
        aba.fixada = true;
        ordenarAbas();
    }
    return ativar(aba.id);
}

function alternarFixada(aba) {
    aba.fixada = !aba.fixada;
    ordenarAbas();
    pintar();
}

export function sincronizarEndereco(url, titulo, favicon) {
    const aba = abaAtiva();
    if (!aba || aba.tipo !== 'web') return;
    const alvo = String(url || '').trim();
    if (!alvo) return;
    if (!pedidoAindaVale(alvo) && !mesmaChave(alvo, aba.alvo)) return;
    if (!mesmaChave(alvo, aba.alvo)) {
        aba.alvo = alvo;
        aba.nome = nomeDaAbaWeb(alvo);
        aba.titulo = '';
        aba.tituloDe = '';
        aba.favicon = '';
        aba.faviconDe = '';
        pintar();
    }
    const icone = String(favicon || '').trim();
    if (icone && (icone !== aba.favicon || alvoLimpo(aba.faviconDe) !== alvoLimpo(aba.alvo))) {
        aba.favicon = icone;
        aba.faviconDe = aba.alvo;
        pintar();
    }
    const novo = String(titulo || '').trim();
    if (!novo || novo === aba.titulo) return;
    aba.titulo = novo;
    aba.tituloDe = aba.alvo;
    atualizarTituloNoHistorico(aba.alvo, 'web', novo);
}

if (state.previewHistoricoBusca) {
    state.previewHistoricoBusca.addEventListener('input', () => {
        if (state.previewHistoricoAberto) pintarHistorico(state.previewHistoricoBusca.value);
    });
}

if (state.previewHistoricoPagina) {
    const fechar = document.getElementById('preview-historico-fechar');
    if (fechar) fechar.addEventListener('click', () => esconderHistorico());
    const limpar = document.getElementById('preview-historico-limpar');
    if (limpar) {
        limpar.addEventListener('click', () => {
            const pasta = pastaDoProjetoAtual();
            if (!pasta) return;
            const tudo = lerHistorico();
            delete tudo[pasta.toLowerCase()];
            gravarHistorico(tudo);
            ultimoNoHistorico = '';
            pintarHistorico('');
        });
    }
}

if (state.previewNova) {
    state.previewNova.addEventListener('click', () => novaAba());
}

if (state.previewTabs) {
    tornarAbasArrastaveis(state.previewTabs, reordenar, {
        seletor: '.preview-tab',
        excluir: '.preview-tab-x, input'
    });
}

if (state.previewCtxReabrir) {
    state.previewCtxReabrir.addEventListener('click', () => {
        fecharMenuDaAba();
        reabrirFechada();
    });
}

if (state.previewCtxFixar) {
    state.previewCtxFixar.addEventListener('click', () => {
        const aba = abaDoMenu;
        fecharMenuDaAba();
        if (aba) alternarFixada(aba);
    });
}

if (state.previewCtxFechar) {
    state.previewCtxFechar.addEventListener('click', () => {
        const aba = abaDoMenu;
        fecharMenuDaAba();
        if (aba) fecharAba(aba.id);
    });
}

if (state.previewCtxAnonima) {
    state.previewCtxAnonima.addEventListener('click', () => {
        fecharMenuDaAba();
        novaAbaAnonima();
    });
}

if (state.previewTabs) {
    state.previewTabs.addEventListener('contextmenu', (evento) => {
        if (evento.target && evento.target.closest && evento.target.closest('.preview-tab')) return;
        evento.preventDefault();
        abrirMenuDaAba(null, evento.clientX, evento.clientY);
    });
}

document.addEventListener('click', (evento) => {
    if (state.previewTabMenu && state.previewTabMenu.contains(evento.target)) return;
    fecharMenuDaAba();
});

document.addEventListener('keydown', (evento) => {
    if (evento.key === 'Escape') fecharMenuDaAba();
});

try {
    localStorage.removeItem(ABAS_ANTIGAS_POR_PASTA);
} catch (erro) {}
