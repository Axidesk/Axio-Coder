import { showAlert } from './ui.js';
import { closeSettingsModal, mostrarAbaSettings, openSettingsModal } from './settings.js';
import { abrirAbaWeb, fecharAba, listarAbasDoPreview } from '../editor/preview_abas.js';
import { pedirEmCache } from './precarga.js';
import { SVG_SETA_MENU } from './icones.js';
import { fecharMenus } from './mcp.js';

let _ultimo = null;
let _assinatura = '';
let _pintada = '';
let _vigia = null;
let _abrindo = false;
let _aba = 'disponivel';
let _conexao = null;
let _seqGradiente = 0;

const CAMINHO_INSTAGRAM = 'M7.0301.084c-1.2768.0602-2.1487.264-2.911.5634-.7888.3075-1.4575.72-2.1228 1.3877-.6652.6677-1.075 1.3368-1.3802 2.127-.2954.7638-.4956 1.6365-.552 2.914-.0564 1.2775-.0689 1.6882-.0626 4.947.0062 3.2586.0206 3.6671.0825 4.9473.061 1.2765.264 2.1482.5635 2.9107.308.7889.72 1.4573 1.388 2.1228.6679.6655 1.3365 1.0743 2.1285 1.38.7632.295 1.6361.4961 2.9134.552 1.2773.056 1.6884.069 4.9462.0627 3.2578-.0062 3.668-.0207 4.9478-.0814 1.28-.0607 2.147-.2652 2.9098-.5633.7889-.3086 1.4578-.72 2.1228-1.3881.665-.6682 1.0745-1.3378 1.3795-2.1284.2957-.7632.4966-1.636.552-2.9124.056-1.2809.0692-1.6898.063-4.948-.0063-3.2583-.021-3.6668-.0817-4.9465-.0607-1.2797-.264-2.1487-.5633-2.9117-.3084-.7889-.72-1.4568-1.3876-2.1228C21.2982 1.33 20.628.9208 19.8378.6165 19.074.321 18.2017.1197 16.9244.0645 15.6471.0093 15.236-.005 11.977.0014 8.718.0076 8.31.0215 7.0301.0839m.1402 21.6932c-1.17-.0509-1.8053-.2453-2.2287-.408-.5606-.216-.96-.4771-1.3819-.895-.422-.4178-.6811-.8186-.9-1.378-.1644-.4234-.3624-1.058-.4171-2.228-.0595-1.2645-.072-1.6442-.079-4.848-.007-3.2037.0053-3.583.0607-4.848.05-1.169.2456-1.805.408-2.2282.216-.5613.4762-.96.895-1.3816.4188-.4217.8184-.6814 1.3783-.9003.423-.1651 1.0575-.3614 2.227-.4171 1.2655-.06 1.6447-.072 4.848-.079 3.2033-.007 3.5835.005 4.8495.0608 1.169.0508 1.8053.2445 2.228.408.5608.216.96.4754 1.3816.895.4217.4194.6816.8176.9005 1.3787.1653.4217.3617 1.056.4169 2.2263.0602 1.2655.0739 1.645.0796 4.848.0058 3.203-.0055 3.5834-.061 4.848-.051 1.17-.245 1.8055-.408 2.2294-.216.5604-.4763.96-.8954 1.3814-.419.4215-.8181.6811-1.3783.9-.4224.1649-1.0577.3617-2.2262.4174-1.2656.0595-1.6448.072-4.8493.079-3.2045.007-3.5825-.006-4.848-.0608M16.953 5.5864A1.44 1.44 0 1 0 18.39 4.144a1.44 1.44 0 0 0-1.437 1.4424M5.8385 12.012c.0067 3.4032 2.7706 6.1557 6.173 6.1493 3.4026-.0065 6.157-2.7701 6.1506-6.1733-.0065-3.4032-2.771-6.1565-6.174-6.1498-3.403.0067-6.156 2.771-6.1496 6.1738M8 12.0077a4 4 0 1 1 4.008 3.9921A3.9996 3.9996 0 0 1 8 12.0077';
const CAMINHO_TIKTOK = 'M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z';
const CAMINHO_DRIVE = 'M12.01 1.485c-2.082 0-3.754.02-3.743.047.01.02 1.708 3.001 3.774 6.62l3.76 6.574h3.76c2.081 0 3.753-.02 3.742-.047-.005-.02-1.708-3.001-3.775-6.62l-3.76-6.574zm-4.76 1.73a789.828 789.861 0 0 0-3.63 6.319L0 15.868l1.89 3.298 1.885 3.297 3.62-6.335 3.618-6.33-1.88-3.287C8.1 4.704 7.255 3.22 7.25 3.214zm2.259 12.653-.203.348c-.114.198-.96 1.672-1.88 3.287a423.93 423.948 0 0 1-1.698 2.97c-.01.026 3.24.042 7.222.042h7.244l1.796-3.157c.992-1.734 1.85-3.23 1.906-3.323l.104-.167h-7.249z';

const SVG = {
    youtube: () => '<svg viewBox="0 0 24 24"><path fill="#FF0033" d="M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814z"/><path fill="#fff" d="M9.545 15.568V8.432L15.818 12l-6.273 3.568z"/></svg>',
    instagram: () => {
        const id = 'ig' + (++_seqGradiente);
        return '<svg viewBox="0 0 24 24"><defs><linearGradient id="' + id + '" x1="0" y1="1" x2="1" y2="0">'
            + '<stop offset="0" stop-color="#FEDA75"/><stop offset=".3" stop-color="#FA7E1E"/>'
            + '<stop offset=".55" stop-color="#D62976"/><stop offset=".8" stop-color="#962FBF"/>'
            + '<stop offset="1" stop-color="#4F5BD5"/></linearGradient></defs>'
            + '<rect width="24" height="24" rx="6" fill="url(#' + id + ')"/>'
            + '<g transform="translate(3 3) scale(.75)"><path fill="#fff" d="' + CAMINHO_INSTAGRAM + '"/></g></svg>';
    },
    tiktok: () => '<svg viewBox="0 0 24 24">'
        + '<g transform="translate(-.5 -.4)"><path fill="#25F4EE" d="' + CAMINHO_TIKTOK + '"/></g>'
        + '<g transform="translate(.5 .4)"><path fill="#FE2C55" d="' + CAMINHO_TIKTOK + '"/></g>'
        + '<path fill="#fff" d="' + CAMINHO_TIKTOK + '"/></svg>',
    gmail: () => '<svg viewBox="0 0 24 24"><path fill="#EA4335" d="M24 5.457v13.909c0 .904-.732 1.636-1.636 1.636h-3.819V11.73L12 16.64l-6.545-4.91v9.273H1.636A1.636 1.636 0 0 1 0 19.366V5.457c0-2.023 2.309-3.178 3.927-1.964L5.455 4.64 12 9.548l6.545-4.91 1.528-1.145C21.69 2.28 24 3.434 24 5.457z"/></svg>',
    agenda: () => '<svg viewBox="0 0 24 24" fill="none" stroke="#4285F4" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15" rx="3"/><path d="M8 3.2v3.4M16 3.2v3.4M3.5 10h17"/></svg>',
    drive: () => '<svg viewBox="0 0 24 24"><path fill="#FBBC04" d="' + CAMINHO_DRIVE + '"/></svg>'
};

function novo(tag, classe, texto) {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (texto !== undefined && texto !== null) el.textContent = texto;
    return el;
}

function svgDe(id) {
    return SVG[id] ? SVG[id]() : '';
}

function iconeDe(id, classe) {
    const caixa = novo('span', classe || 'conectores-icone');
    caixa.dataset.rede = id;
    caixa.innerHTML = svgDe(id);
    return caixa;
}

function conexaoEmCurso() {
    return _conexao;
}

function pararDeAcompanhar() {
    if (_conexao && _conexao.timer) clearTimeout(_conexao.timer);
}

function fecharAbaDoLogin() {
    const id = _conexao && _conexao.abaId;
    if (!id) return;
    try {
        const aba = listarAbasDoPreview().find((a) => a.id === id);
        if (!aba) return;
        const alvo = String(aba.alvo || '');
        const nosso = alvo.indexOf('127.0.0.1') >= 0 || alvo.indexOf('/oauth/') >= 0
            || alvo.indexOf('facebook.com') >= 0 || alvo.indexOf('accounts.google.com') >= 0;
        if (nosso) fecharAba(id);
    } catch (e) {}
}

function prepararModal(c, titulo, sub) {
    const modal = document.getElementById('conectores-modal');
    if (!modal) return null;
    const icone = document.getElementById('conectores-modal-icone');
    if (icone) {
        icone.dataset.rede = c.id;
        icone.innerHTML = svgDe(c.id);
    }
    const tituloEl = document.getElementById('conectores-modal-titulo');
    if (tituloEl) tituloEl.textContent = titulo || c.nome;
    const subEl = document.getElementById('conectores-modal-sub');
    if (subEl) subEl.textContent = sub || '';
    return modal;
}

function mostraCorpo(c, aviso, detalhe) {
    const modal = prepararModal(c, c.nome, 'Conexão');
    if (!modal) return;
    const feito = document.getElementById('conectores-modal-feito');
    const corpo = document.getElementById('conectores-modal-corpo');
    if (feito) feito.classList.add('hidden');
    if (corpo) corpo.classList.remove('hidden');
    const avisoEl = document.getElementById('conectores-modal-aviso');
    if (avisoEl) avisoEl.textContent = aviso;
    const detalheEl = document.getElementById('conectores-modal-detalhe');
    if (detalheEl) detalheEl.textContent = detalhe;
    modal.classList.add('aberto');
}

function mostraFeito(c, ok, titulo, texto) {
    const modal = prepararModal(c, c.nome, ok ? 'Conectado' : 'Sem conexão');
    if (!modal) return;
    const corpo = document.getElementById('conectores-modal-corpo');
    const feito = document.getElementById('conectores-modal-feito');
    if (corpo) corpo.classList.add('hidden');
    if (!feito) return;
    feito.classList.remove('hidden');
    const check = document.getElementById('conectores-modal-check');
    if (check) check.classList.toggle('erro', !ok);
    document.getElementById('conectores-modal-feito-titulo').textContent = titulo;
    document.getElementById('conectores-modal-feito-texto').textContent = texto;
    modal.classList.add('aberto');
}

function irParaConfiguracoes() {
    if (window.WorkspaceView && typeof window.WorkspaceView.setView === 'function') {
        window.WorkspaceView.setView('chat');
    }
    openSettingsModal();
    mostrarAbaSettings('conectores');
}

function esperar(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
}

async function concluirConexao(c) {
    pararDeAcompanhar();
    fecharAbaDoLogin();
    _conexao = null;
    irParaConfiguracoes();
    mostraCorpo(c, 'A ligar ao Axio…', 'Concluindo a autorização do ' + c.nome + '.');
    await Promise.all([carregarConectores(true), esperar(700)]);
    const atual = _ultimo && Array.isArray(_ultimo.conectores)
        ? _ultimo.conectores.find((x) => x.id === c.id) : null;
    let texto = 'O Axio já pode publicar por esta conta.';
    if (atual) {
        const partes = [];
        if (atual.conta) partes.push(atual.conta);
        if (atual.detalhe) partes.push(atual.detalhe);
        if (partes.length) texto = partes.join(' · ');
    }
    mostraFeito(c, true, c.nome + ' conectado', texto);
}

function falharConexao(c, erro) {
    pararDeAcompanhar();
    fecharAbaDoLogin();
    _conexao = null;
    irParaConfiguracoes();
    mostraFeito(c, false, 'Não foi possível conectar', erro || 'Tente de novo.');
}

function fecharModalDeConexao() {
    const modal = document.getElementById('conectores-modal');
    if (modal) modal.classList.remove('aberto');
}

function mostrandoFeito() {
    const feito = document.getElementById('conectores-modal-feito');
    return !!feito && !feito.classList.contains('hidden');
}

function acompanharConexao(id, c) {
    const fim = Date.now() + 5 * 60 * 1000;
    const passo = async () => {
        const conexao = conexaoEmCurso();
        if (!conexao || conexao.id !== id) return;
        if (conexao.abaId && !listarAbasDoPreview().some((a) => a.id === conexao.abaId)) {
            fetch('/api/conectores/' + encodeURIComponent(id) + '/cancelar', { method: 'POST' }).catch(() => {});
            pararDeAcompanhar();
            _conexao = null;
            return;
        }
        try {
            const resp = await fetch('/api/conectores/' + encodeURIComponent(id) + '/resultado');
            const dados = await resp.json();
            if (dados.estado === 'ok') {
                concluirConexao(c);
                return;
            }
            if (dados.estado === 'erro') {
                falharConexao(c, dados.erro);
                return;
            }
        } catch (e) {}
        if (Date.now() > fim) {
            fetch('/api/conectores/' + encodeURIComponent(id) + '/cancelar', { method: 'POST' }).catch(() => {});
            pararDeAcompanhar();
            _conexao = null;
            return;
        }
        conexao.timer = setTimeout(passo, 500);
    };
    conexaoEmCurso().timer = setTimeout(passo, 400);
}

async function iniciarConexao(id, botao) {
    if (_abrindo || _conexao) return;
    _abrindo = true;
    const rotulo = botao.textContent;
    botao.disabled = true;
    botao.textContent = 'Abrindo…';
    try {
        const resp = await fetch('/api/conectores/' + encodeURIComponent(id) + '/conectar', { method: 'POST' });
        const dados = await resp.json();
        if (!resp.ok || !dados.ok) throw new Error((dados && dados.erro) || 'falha ao iniciar o login');
        const c = ((_ultimo && _ultimo.conectores) || []).find((x) => x.id === id) || { id: id, nome: id };
        const aba = abrirAbaWeb(dados.url);
        if (window.WorkspaceView && typeof window.WorkspaceView.setView === 'function') {
            window.WorkspaceView.setView('preview');
        }
        closeSettingsModal();
        botao.disabled = false;
        botao.textContent = rotulo;
        _conexao = { id: id, nome: c.nome, timer: null, botao: botao, abaId: aba && aba.id };
        acompanharConexao(id, c);
    } catch (erro) {
        showAlert('Não consegui iniciar a conexão: ' + erro.message);
        botao.disabled = false;
        botao.textContent = rotulo;
    } finally {
        _abrindo = false;
    }
}

const DETALHE_DESCONECTADO = {
    youtube: 'Canal não conectado',
    instagram: 'Conta não conectada'
};

function marcarDesconectadoNaLista(id) {
    if (!_ultimo || !Array.isArray(_ultimo.conectores)) return;
    const alvo = _ultimo.conectores.find((x) => x.id === id);
    if (!alvo) return;
    alvo.conectado = false;
    alvo.conta = '';
    alvo.detalhe = DETALHE_DESCONECTADO[id] || 'Não conectado';
}

async function desconectar(id, botao) {
    if (_abrindo) return;
    _abrindo = true;
    if (botao) botao.disabled = true;
    const antes = _ultimo ? JSON.parse(JSON.stringify(_ultimo)) : null;
    marcarDesconectadoNaLista(id);
    _aba = 'disponivel';
    if (_ultimo) pintar(_ultimo);
    try {
        const resp = await fetch('/api/conectores/' + encodeURIComponent(id) + '/desconectar', { method: 'POST' });
        const dados = await resp.json();
        if (!resp.ok || !dados.ok) throw new Error((dados && dados.erro) || 'falha ao desconectar');
        if (dados.dados && dados.dados.ok) {
            _assinatura = JSON.stringify(dados.dados);
            _ultimo = dados.dados;
            pintar(dados.dados);
        } else {
            await carregarConectores();
        }
    } catch (erro) {
        if (antes) {
            _ultimo = antes;
            _assinatura = JSON.stringify(antes);
            pintar(antes);
        }
        showAlert('Não consegui desconectar: ' + erro.message);
    } finally {
        _abrindo = false;
    }
}

function botaoDeConectar(c) {
    if (c.conectado) {
        const caixa = novo('div', 'conectores-acoes');
        const botao = novo('button', 'conectores-botao mcp-menu-botao');
        botao.type = 'button';
        botao.title = 'Opções da conexão';
        botao.dataset.menu = c.id;
        botao.appendChild(novo('span', 'conectores-rotulo', 'Conectado'));
        const seta = novo('span', 'mcp-menu-seta');
        seta.innerHTML = SVG_SETA_MENU;
        botao.appendChild(seta);
        const menu = novo('div', 'mcp-menu hidden');
        const opcao = novo('button', 'mcp-menu-item perigo', 'Desconectar');
        opcao.type = 'button';
        opcao.dataset.desconectar = c.id;
        menu.appendChild(opcao);
        caixa.appendChild(botao);
        caixa.appendChild(menu);
        return caixa;
    }
    const botao = novo('button', 'conectores-botao', 'Conectar');
    botao.type = 'button';
    botao.title = 'Abre o login da plataforma e guarda o token no Axio';
    botao.addEventListener('click', () => iniciarConexao(c.id, botao));
    return botao;
}

function linhaDoConector(c) {
    const linha = novo('div', 'conectores-linha');
    linha.dataset.conector = c.id;
    linha.appendChild(iconeDe(c.id));
    const texto = novo('div', 'skills-texto');
    texto.appendChild(novo('div', 'skills-nome', c.nome));
    const partes = [];
    if (c.conectado && c.conta) partes.push(c.conta);
    if (c.detalhe) partes.push(c.detalhe);
    texto.appendChild(novo('div', 'skills-descricao', partes.join(' · ')));
    linha.appendChild(texto);
    const lado = novo('div', 'conectores-lado');
    if (!c.conectado && !c.pode_conectar) {
        const pendente = novo('span', 'conectores-selo pendente', 'Pendente');
        if (c.nota) pendente.title = c.nota;
        lado.appendChild(pendente);
    }
    if (c.pode_conectar) lado.appendChild(botaoDeConectar(c));
    linha.appendChild(lado);
    return linha;
}

function cartaoDeDestaque(c) {
    const cartao = novo('div', 'conectores-cartao' + (c.conectado ? ' conectado' : ''));
    cartao.dataset.conector = c.id;
    cartao.appendChild(iconeDe(c.id, 'conectores-cartao-icone'));
    const corpo = novo('div', 'conectores-cartao-corpo');
    corpo.appendChild(novo('div', 'conectores-cartao-nome', c.nome));
    corpo.appendChild(novo('div', 'conectores-cartao-desc', c.descricao || ''));
    const pe = novo('div', 'conectores-cartao-pe');
    if (c.conectado) {
        if (c.conta) pe.appendChild(novo('span', 'conectores-cartao-conta', c.conta));
    } else if (!c.pode_conectar) {
        const pendente = novo('span', 'conectores-selo pendente', 'Pendente');
        if (c.nota) pendente.title = c.nota;
        pe.appendChild(pendente);
    } else {
        pe.appendChild(botaoDeConectar(c));
    }
    corpo.appendChild(pe);
    cartao.appendChild(corpo);
    return cartao;
}

function agruparPorCategoria(lista) {
    const grupos = new Map();
    for (const c of lista) {
        const chave = c.categoria || 'Outros';
        if (!grupos.has(chave)) grupos.set(chave, []);
        grupos.get(chave).push(c);
    }
    return grupos;
}

function atualizarAbas() {
    for (const b of document.querySelectorAll('.conectores-aba[data-aba]')) {
        b.classList.toggle('ativa', (b.dataset.aba || 'disponivel') === _aba);
    }
}

function secaoDeLinhas(alvo, titulo, itens) {
    alvo.appendChild(novo('div', 'settings-secao', titulo));
    const lista = novo('div', 'conectores-lista');
    for (const c of itens) lista.appendChild(linhaDoConector(c));
    alvo.appendChild(lista);
}

function pintar(dados) {
    _pintada = JSON.stringify(dados);
    const alvo = document.getElementById('conectores-conteudo');
    if (!alvo) return;
    alvo.innerHTML = '';
    atualizarAbas();
    if (!dados || !dados.ok) {
        alvo.appendChild(novo('div', 'dados-vazio', 'Não consegui ler os conectores.'));
        return;
    }
    const todos = dados.conectores || [];
    if (_aba === 'conectado') {
        const conectados = todos.filter((c) => c.conectado);
        if (!conectados.length) {
            alvo.appendChild(novo('div', 'dados-vazio', 'Nenhum conector conectado ainda.'));
            return;
        }
        for (const [categoria, itens] of agruparPorCategoria(conectados)) {
            secaoDeLinhas(alvo, categoria, itens);
        }
        return;
    }
    const destaques = todos.filter((c) => c.destaque);
    if (destaques.length) {
        alvo.appendChild(novo('div', 'settings-secao', 'Em destaque'));
        const grade = novo('div', 'conectores-cartoes');
        for (const c of destaques) grade.appendChild(cartaoDeDestaque(c));
        alvo.appendChild(grade);
    }
    const outros = todos.filter((c) => !c.destaque && !c.conectado);
    for (const [categoria, itens] of agruparPorCategoria(outros)) {
        secaoDeLinhas(alvo, categoria, itens);
    }
}

document.addEventListener('click', (evento) => {
    const alvo = evento.target;
    if (!alvo || !alvo.closest) return;
    const botao = alvo.closest('.conectores-aba[data-aba]');
    if (botao) {
        const aba = botao.dataset.aba === 'conectado' ? 'conectado' : 'disponivel';
        if (aba === _aba) return;
        _aba = aba;
        atualizarAbas();
        if (_ultimo) pintar(_ultimo);
        return;
    }
    const botaoMenu = alvo.closest('[data-menu]');
    if (botaoMenu) {
        const caixa = botaoMenu.parentElement;
        const menu = caixa ? caixa.querySelector('.mcp-menu') : null;
        if (!menu) return;
        const estavaFechado = menu.classList.contains('hidden');
        fecharMenus();
        menu.classList.toggle('hidden', !estavaFechado);
        botaoMenu.classList.toggle('aberto', estavaFechado);
        if (estavaFechado) {
            menu.classList.remove('cima');
            const area = document.querySelector('[data-settings-panel="conectores"]');
            if (area && menu.getBoundingClientRect().bottom > area.getBoundingClientRect().bottom) {
                menu.classList.add('cima');
            }
        }
        return;
    }
    const opcaoDesconectar = alvo.closest('[data-desconectar]');
    if (opcaoDesconectar) {
        fecharMenus();
        desconectar(opcaoDesconectar.dataset.desconectar, null);
        return;
    }
    if (!alvo.closest('.conectores-acoes') && !alvo.closest('.mcp-menu-botao') && !alvo.closest('.mcp-menu')) fecharMenus();
    if (alvo.closest('#conectores-modal-x') || alvo.closest('#conectores-modal-ok')) {
        fecharModalDeConexao();
        return;
    }
    if (alvo.id === 'conectores-modal' && mostrandoFeito()) {
        fecharModalDeConexao();
    }
});

document.addEventListener('keydown', (evento) => {
    if (evento.key !== 'Escape') return;
    const modal = document.getElementById('conectores-modal');
    if (modal && modal.classList.contains('aberto')) fecharModalDeConexao();
});

function painelVisivel() {
    const painel = document.querySelector('[data-settings-panel="conectores"]');
    if (!painel || painel.classList.contains('hidden')) return false;
    const caixa = painel.getBoundingClientRect();
    return caixa.width > 0 && caixa.height > 0;
}

function vigiarConectores() {
    if (_vigia) return;
    _vigia = setInterval(() => {
        if (!painelVisivel()) {
            clearInterval(_vigia);
            _vigia = null;
            return;
        }
        carregarConectores();
    }, 3000);
}

window.addEventListener('focus', () => {
    if (painelVisivel()) carregarConectores(true);
});

document.addEventListener('visibilitychange', () => {
    if (!document.hidden && painelVisivel()) carregarConectores(true);
});

export async function carregarConectores(forcar = false) {
    vigiarConectores();
    if (_ultimo && _pintada !== _assinatura) pintar(_ultimo);
    try {
        const resp = await fetch('/api/conectores' + (forcar ? '?forcar=1' : ''));
        const dados = await resp.json();
        const assinatura = JSON.stringify(dados);
        if (assinatura === _assinatura) return;
        _assinatura = assinatura;
        _ultimo = dados;
        pintar(dados);
    } catch (erro) {
        if (!_ultimo) pintar(null);
    }
}

export function precarregarConectores() {
    return pedirEmCache('/api/conectores')
        .then((dados) => {
            _ultimo = dados;
            _assinatura = JSON.stringify(dados);
        });
}
