import { openClearContextPopup, showAlert, showConfirm } from './ui.js';
import { contar } from './texto.js';
import { svgDaLixeira } from './icones.js';
import { trocarVista } from './troca_suave.js';

const ICONE_DO_MODELO = {
    deepseek: '/icons/deepseek.png',
    gemini: '/icons/nano-banana.png',
};

const CHAVE_DO_CACHE = 'axio-uso-dados';

function lerCacheLocal() {
    try {
        const guardado = localStorage.getItem(CHAVE_DO_CACHE);
        return guardado ? JSON.parse(guardado) : null;
    } catch (e) {
        return null;
    }
}

function guardarCacheLocal(dados) {
    try {
        localStorage.setItem(CHAVE_DO_CACHE, JSON.stringify(dados));
    } catch (e) {
        return;
    }
}

let _assinatura = '';
let _ultimo = lerCacheLocal();
let _vigia = null;

export function linhaBase(classe) {
    const linha = document.createElement('div');
    linha.className = 'dados-linha' + (classe ? ' ' + classe : '');
    return linha;
}

export function textoSemCaixa(linha, nome, detalhe) {
    const caixa = document.createElement('div');
    caixa.className = 'skills-texto';
    const n = document.createElement('div');
    n.className = 'skills-nome';
    n.textContent = nome;
    caixa.appendChild(n);
    let d = null;
    if (detalhe) {
        d = document.createElement('div');
        d.className = 'skills-descricao';
        d.textContent = detalhe;
        caixa.appendChild(d);
    }
    linha.appendChild(caixa);
    return d;
}

function abrirLocal(caminho, selecionar) {
    if (!caminho) return;
    fetch('/api/abrir_caminho', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ caminho, selecionar: !!selecionar }),
    }).catch(() => {});
}

function clicavel(el, caminho, selecionar, dica) {
    if (!el || !caminho) return;
    el.classList.add('dados-clicavel');
    if (dica) el.title = dica;
    el.addEventListener('click', (e) => {
        e.stopPropagation();
        abrirLocal(caminho, selecionar);
    });
}

function botaoLixeira(titulo) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'skills-acao';
    b.title = titulo;
    b.innerHTML = svgDaLixeira();
    return b;
}

function emMil(n) {
    const v = Number(n) || 0;
    if (v >= 1000) return (v / 1000).toFixed(1).replace('.', ',') + ' mil';
    return String(v);
}

function formatarTokens(n) {
    return emMil(n) + ' tokens';
}

async function gravarOpcaoDeUsoDados(chave, valor) {
    const resp = await fetch('/api/uso_dados/preferencia', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chave, valor }),
    });
    const r = await resp.json();
    if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
    return r;
}

function aplicarDados(dados) {
    _ultimo = dados;
    pintar(dados);
}

function linhaDoModelo(m, hist) {
    const bloco = document.createElement('div');
    bloco.className = 'dados-modelo';

    const topo = document.createElement('div');
    topo.className = 'dados-modelo-topo';
    const icone = document.createElement('span');
    icone.className = 'dados-modelo-icone';
    const imagem = document.createElement('img');
    imagem.src = ICONE_DO_MODELO[m.id] || '';
    imagem.alt = '';
    icone.appendChild(imagem);
    topo.appendChild(icone);
    const caixa = document.createElement('div');
    caixa.className = 'skills-texto';
    const nome = document.createElement('div');
    nome.className = 'skills-nome';
    nome.textContent = m.nome;
    caixa.appendChild(nome);
    const detalhe = document.createElement('div');
    detalhe.className = 'skills-descricao';
    textoDoHistoricoDoModelo(detalhe, m, hist);
    caixa.appendChild(detalhe);
    topo.appendChild(caixa);
    bloco.appendChild(topo);

    const controle = document.createElement('div');
    controle.className = 'dados-controle';
    const slide = document.createElement('input');
    slide.type = 'range';
    slide.className = 'dados-slide';
    slide.min = String(m.min);
    slide.max = String(m.max);
    slide.step = '1000';
    slide.value = String(m.teto);
    const tituloDoSlide = `Teto do histórico no ${m.nome}: ${formatarTokens(m.min)} a ${formatarTokens(m.max)}`;
    slide.title = tituloDoSlide;
    const pintarPreenchimento = () => {
        const min = Number(slide.min);
        const max = Number(slide.max);
        const pct = max > min ? ((Number(slide.value) - min) / (max - min)) * 100 : 0;
        slide.style.setProperty('--pct', pct.toFixed(2) + '%');
    };
    pintarPreenchimento();
    const valor = document.createElement('span');
    valor.className = 'dados-valor';
    const tetoEl = document.createElement('span');
    tetoEl.className = 'dados-valor-teto';
    valor.appendChild(tetoEl);
    const pintarValor = (teto, comReserva) => {
        tetoEl.textContent = formatarTokens(teto);
        tetoEl.removeAttribute('title');
        slide.title = tituloDoSlide;
        if (!comReserva || teto <= 0) return;
        const reservado = Number(m.reservado) || 0;
        if (reservado <= 0) return;
        const reserva = Math.round((reservado / teto) * 100) + '% reservado pelo sistema ('
            + formatarTokens(reservado) + ')';
        tetoEl.title = reserva;
        slide.title = tituloDoSlide + ' - ' + reserva;
    };
    pintarValor(m.teto, true);
    slide.addEventListener('input', () => {
        pintarPreenchimento();
        pintarValor(Number(slide.value), false);
    });
    slide.addEventListener('change', async () => {
        const alvo = Number(slide.value);
        try {
            aplicarDados(await gravarOpcaoDeUsoDados(m.chave, alvo));
        } catch (e) {
            slide.value = String(m.teto);
            pintarPreenchimento();
            pintarValor(m.teto, true);
            showAlert('Não consegui gravar: ' + e.message);
        }
    });
    controle.appendChild(slide);
    controle.appendChild(valor);
    bloco.appendChild(controle);
    return bloco;
}

function textoDoHistoricoDoModelo(alvo, m, hist) {
    const h = m.historico || {};
    const mensagens = h.mensagens != null ? h.mensagens : (hist ? hist.mensagens : 0);
    const total = h.mensagens_total != null ? h.mensagens_total : mensagens;
    const resumidas = Math.max(0, total - mensagens);
    const tokensResumo = Number(h.tokens_resumo) || 0;
    const tokensTotal = Number(h.total != null ? h.total : (hist ? hist.tokens : h.tokens)) || 0;
    const conversas = Number(h.conversas != null ? h.conversas : (hist && hist.conversas)) || 0;

    const contador = document.createElement('div');
    contador.className = 'dados-modelo-contador';
    if (h.no_teto && resumidas > 0 && tokensResumo > 0) {
        const inteiras = document.createElement('span');
        inteiras.textContent = contar(mensagens, 'mensagem', 'mensagens');
        const antigas = document.createElement('span');
        antigas.textContent = resumidas + ' (resumo)';
        antigas.title = formatarTokens(tokensResumo);
        contador.append(inteiras, document.createTextNode(' + '), antigas);
    } else {
        contador.textContent = contar(mensagens, 'mensagem', 'mensagens');
    }
    alvo.appendChild(contador);

    const info = document.createElement('div');
    info.className = 'dados-modelo-info';
    const linhaDoTotal = document.createElement('div');
    linhaDoTotal.textContent = (conversas > 0
        ? 'total de ' + contar(conversas, 'conversa guardada', 'conversas guardadas') + ' - '
        : '') + formatarTokens(tokensTotal);
    info.appendChild(linhaDoTotal);
    const linhaDasMensagens = document.createElement('div');
    linhaDasMensagens.textContent = contar(total, 'mensagem guardada', 'mensagens guardadas')
        + (tokensResumo > 0 ? ' · ' + formatarTokens(tokensResumo) + ' em resumo' : '');
    info.appendChild(linhaDasMensagens);
    alvo.appendChild(info);
}

function baloesDosModelos(hist, modelos) {
    const lado = document.createElement('div');
    lado.className = 'dados-modelos';
    for (const m of (modelos || [])) lado.appendChild(linhaDoModelo(m, hist));
    return lado;
}

const CORES_DO_MAPA = {
    historico: '#90a015',
    ferramentas: '#a78bfa',
    instrucoes: '#60a5fa',
    glossario: '#f59e0b',
    preferencias_globais: '#34d399',
    preferencias_projeto: '#22d3ee',
    conhecimento: '#f472b6',
    skills: '#fb923c',
    mcps: '#94a3b8',
    estrutura: '#2dd4bf',
    ambiente: '#eab308',
    sessao: '#64748b',
};

function formatarNumero(n) {
    return Math.round(Number(n) || 0).toLocaleString('pt-BR');
}

function numeroComVirgula(n) {
    return String(n == null ? 0 : n).replace('.', ',');
}

function cartaoDoMapa(mapa) {
    const bloco = document.createElement('div');
    bloco.className = 'dados-mapa';
    if (!mapa || !mapa.pronto) {
        const espera = document.createElement('div');
        espera.className = 'dados-vazio';
        espera.textContent = 'A medir a memória de contexto...';
        bloco.appendChild(espera);
        return bloco;
    }
    const nomeDoModelo = (mapa.modelo && mapa.modelo.nome) || '';
    const cabecalho = document.createElement('div');
    cabecalho.className = 'dados-mapa-cabecalho';
    const titulo = document.createElement('div');
    titulo.className = 'settings-secao';
    titulo.textContent = 'Memória de contexto';
    const total = document.createElement('div');
    total.className = 'dados-mapa-total';
    total.textContent = emMil(mapa.total) + ' tokens por chamada' + (nomeDoModelo ? ' · ' + nomeDoModelo : '');
    total.title = formatarNumero(mapa.total) + ' tokens em cada chamada (instruções + ferramentas + histórico da conversa).';
    cabecalho.append(titulo, total);
    bloco.appendChild(cabecalho);

    const fita = document.createElement('div');
    fita.className = 'dados-mapa-fita';
    const legenda = document.createElement('div');
    legenda.className = 'dados-mapa-legenda';
    for (const c of (mapa.categorias || [])) {
        const cor = CORES_DO_MAPA[c.chave] || '#94a3b8';
        const fatia = document.createElement('span');
        fatia.className = 'dados-mapa-fatia';
        fatia.style.width = Math.max(0, Number(c.pct) || 0) + '%';
        fatia.style.background = cor;
        fatia.title = c.nome + ': ' + formatarNumero(c.tokens) + ' tokens (' + numeroComVirgula(c.pct) + '%)';
        fita.appendChild(fatia);

        const item = document.createElement('div');
        item.className = 'dados-mapa-item';
        const ponto = document.createElement('span');
        ponto.className = 'dados-mapa-ponto';
        ponto.style.background = cor;
        const nome = document.createElement('span');
        nome.className = 'dados-mapa-nome';
        nome.textContent = c.nome;
        const valor = document.createElement('span');
        valor.className = 'dados-mapa-valor';
        valor.textContent = emMil(c.tokens) + ' · ' + numeroComVirgula(c.pct) + '%';
        valor.title = formatarNumero(c.tokens) + ' tokens';
        item.append(ponto, nome, valor);
        legenda.appendChild(item);
    }
    bloco.appendChild(fita);
    bloco.appendChild(legenda);

    const hist = mapa.historico || {};
    const reserva = document.createElement('div');
    reserva.className = 'dados-mapa-reserva';
    reserva.textContent = 'Teto do histórico' + (nomeDoModelo ? ' (' + nomeDoModelo + ')' : '')
        + ': ' + formatarNumero(mapa.teto_do_historico) + ' tokens · '
        + formatarNumero(hist.usado) + ' usados · '
        + formatarNumero(hist.reservado) + ' reservados pelo sistema ('
        + numeroComVirgula(hist.reservado_pct) + '%)';
    bloco.appendChild(reserva);
    return bloco;
}

function linhaDaPasta(p) {
    const linha = linhaBase();
    const detalhe = p.ficheiros
        ? `${contar(p.ficheiros, 'arquivo', 'arquivos')} · ${String(p.mb).replace('.', ',')} MB`
        : 'vazio';
    const detalhePasta = textoSemCaixa(linha, p.rotulo, detalhe);
    clicavel(detalhePasta, p.caminho, false, p.descricao);
    const lixo = botaoLixeira('Apagar o conteúdo de ' + p.rotulo.toLowerCase());
    lixo.disabled = !p.ficheiros;
    lixo.addEventListener('click', () => {
        showConfirm(`Apagar ${p.rotulo.toLowerCase()} (${detalhe})?`, 'Apagar', async () => {
            lixo.disabled = true;
            try {
                const resp = await fetch('/api/uso_dados/limpar', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ pasta: p.chave }),
                });
                const r = await resp.json();
                if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao limpar');
                await carregarUsoDados(true);
            } catch (e) {
                showAlert('Não consegui limpar: ' + e.message);
            } finally {
                lixo.disabled = false;
            }
        });
    });
    linha.appendChild(lixo);
    return linha;
}

function pintar(dados) {
    _assinatura = JSON.stringify(dados);
    _ultimo = dados;
    if (dados && dados.ok) guardarCacheLocal(dados);
    const contexto = document.getElementById('dados-contexto');
    const caches = document.getElementById('dados-caches');
    if (!contexto || !caches) return;
    contexto.innerHTML = '';
    caches.innerHTML = '';
    if (!dados || !dados.ok) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Não consegui ler o uso de dados.';
        contexto.appendChild(vazio);
        return;
    }
    contexto.appendChild(baloesDosModelos(dados.historico, dados.modelos));
    if (dados.mapa) contexto.appendChild(cartaoDoMapa(dados.mapa));
    for (const p of [...(dados.pastas || []), ...(dados.pastas_globais || [])]) {
        caches.appendChild(linhaDaPasta(p));
    }
}

function mostrarAbaDeDados(alvo) {
    const escolhida = ['historico', 'cache'].includes(alvo) ? alvo : 'historico';
    document.querySelectorAll('[data-dados-aba]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.dadosAba === escolhida);
    });
    const vistas = ['historico', 'cache'].map((nome) => document.getElementById('dados-vista-' + nome));
    trocarVista(vistas, document.getElementById('dados-vista-' + escolhida));
}

document.querySelectorAll('[data-dados-aba]').forEach((botao) => {
    botao.addEventListener('click', () => mostrarAbaDeDados(botao.dataset.dadosAba));
});

const botaoLimparHistorico = document.getElementById('dados-historico-limpar');
if (botaoLimparHistorico) {
    botaoLimparHistorico.innerHTML = svgDaLixeira();
    botaoLimparHistorico.addEventListener('click', () => openClearContextPopup());
}

function painelVisivel() {
    const painel = document.querySelector('[data-settings-panel="dados"]');
    if (!painel || painel.classList.contains('hidden')) return false;
    const caixa = painel.getBoundingClientRect();
    return caixa.width > 0 && caixa.height > 0;
}

function campoEmEdicao() {
    const ativo = document.activeElement;
    if (!ativo || !ativo.closest || !ativo.closest('#dados-contexto')) return false;
    return ativo.tagName === 'INPUT' && ativo.type !== 'checkbox';
}

function vigiarUsoDados() {
    if (_vigia) return;
    _vigia = setInterval(() => {
        if (!painelVisivel()) {
            clearInterval(_vigia);
            _vigia = null;
            return;
        }
        if (campoEmEdicao()) return;
        carregarUsoDados();
    }, 2000);
}

window.addEventListener('focus', () => {
    if (painelVisivel() && !campoEmEdicao()) carregarUsoDados();
});

window.addEventListener('contexto-apagado', () => {
    if (painelVisivel()) carregarUsoDados(true);
});

document.addEventListener('visibilitychange', () => {
    if (!document.hidden && painelVisivel() && !campoEmEdicao()) carregarUsoDados();
});

export async function carregarUsoDados(forcar = false) {
    vigiarUsoDados();
    if (!forcar && _ultimo && JSON.stringify(_ultimo) !== _assinatura) pintar(_ultimo);
    try {
        const resp = await fetch('/api/uso_dados');
        const dados = await resp.json();
        _ultimo = dados;
        const assinatura = JSON.stringify(dados);
        if (!forcar && assinatura === _assinatura) return;
        pintar(dados);
    } catch (e) {
        if (!_assinatura && !_ultimo) pintar(null);
    }
}

export function precarregarUsoDados() {
    return fetch('/api/uso_dados')
        .then((resp) => resp.json())
        .then((dados) => {
            if (!dados || !dados.ok) return;
            _ultimo = dados;
            guardarCacheLocal(dados);
        });
}
