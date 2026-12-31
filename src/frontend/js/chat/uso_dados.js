import { esconderIconTooltip, mostrarIconTooltip, openClearContextPopup, showAlert, showConfirm } from './ui.js';
import { contar, formatarTamanhoEmKb } from './texto.js';
import { svgDaLixeira } from './icones.js';
import { escapeHtml } from './escape.js';
import { formatMessage } from './markdown.js';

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
    sistema: '#2dd4bf',
};

const PALETA_DO_MAPA = ['#c084fc', '#4ade80', '#fbbf24', '#38bdf8', '#f87171', '#a3e635', '#e879f9', '#67e8f9'];

function formatarNumero(n) {
    return Math.round(Number(n) || 0).toLocaleString('pt-BR');
}

function numeroComVirgula(n) {
    return String(n == null ? 0 : n).replace('.', ',');
}

let _categoriaDoMapaAberta = '';
let _detalheDoMapaIniciado = false;

function _hslDeHex(hex) {
    const h = String(hex || '').replace('#', '');
    if (h.length !== 6) return [210, 45];
    const r = parseInt(h.slice(0, 2), 16) / 255;
    const g = parseInt(h.slice(2, 4), 16) / 255;
    const b = parseInt(h.slice(4, 6), 16) / 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
    const l = (max + min) / 2;
    const s = d === 0 ? 0 : d / (1 - Math.abs(2 * l - 1));
    let matiz = 0;
    if (d !== 0) {
        if (max === r) matiz = ((g - b) / d) % 6;
        else if (max === g) matiz = (b - r) / d + 2;
        else matiz = (r - g) / d + 4;
        matiz *= 60;
        if (matiz < 0) matiz += 360;
    }
    return [Math.round(matiz), Math.round(s * 100)];
}

function tomDaCor(base, indice, total) {
    if (indice === 0) return base;
    const [h, s] = _hslDeHex(base);
    const passo = total <= 2 ? 12 : Math.min(8, 32 / (total - 1));
    const l = Math.max(28, 58 - passo * indice);
    return `hsl(${h} ${Math.min(88, Math.max(30, s))}% ${Math.round(l)}%)`;
}

function corDaCategoria(chave, usadas) {
    const fixa = CORES_DO_MAPA[chave];
    if (fixa) {
        usadas.add(fixa);
        return fixa;
    }
    const livre = PALETA_DO_MAPA.find((cor) => !usadas.has(cor))
        || PALETA_DO_MAPA[usadas.size % PALETA_DO_MAPA.length];
    usadas.add(livre);
    return livre;
}

function _pctDe(tokens, total) {
    const p = total ? (Number(tokens) * 100) / total : 0;
    return p.toFixed(1).replace('.', ',') + '%';
}

function _caminhoDaFatia(cx, cy, r, inicio, fim) {
    const x1 = cx + r * Math.cos(inicio), y1 = cy + r * Math.sin(inicio);
    const x2 = cx + r * Math.cos(fim), y2 = cy + r * Math.sin(fim);
    const grande = (fim - inicio) > Math.PI ? 1 : 0;
    return `M ${cx} ${cy} L ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 ${grande} 1 ${x2.toFixed(2)} ${y2.toFixed(2)} Z`;
}

function _medidaDoRotulo(fracao, raio) {
    const sen = fracao <= 0.5 ? Math.sin(fracao * Math.PI) : 1;
    const dentro = (raio * sen) / (1 + sen);
    return {
        fonte: Math.min(24, dentro * 0.5),
        distancia: sen > 0.0001 ? dentro / sen : raio * 0.5,
    };
}

function _pizza(itens, total, opcoes) {
    const svgNS = 'http://www.w3.org/2000/svg';
    const conf = opcoes || {};
    const svg = document.createElementNS(svgNS, 'svg');
    svg.setAttribute('viewBox', '0 0 200 200');
    svg.setAttribute('width', conf.tamanho || 196);
    svg.setAttribute('height', conf.tamanho || 196);
    svg.classList.add('dados-pizza');
    const cx = 100, cy = 100, r = 92;
    const soma = Number(total) || itens.reduce((a, i) => a + (Number(i.tokens) || 0), 0) || 1;
    const grupoDasFatias = document.createElementNS(svgNS, 'g');
    grupoDasFatias.setAttribute('class', 'dados-fatias');
    const grupoDosRotulos = document.createElementNS(svgNS, 'g');
    grupoDosRotulos.setAttribute('class', 'dados-rotulos');
    const rotulos = [];
    let angulo = -Math.PI / 2;
    itens.forEach((item) => {
        const fracao = Math.max(0, Number(item.tokens) || 0) / soma;
        if (fracao <= 0) return;
        const cor = item.cor || '#94a3b8';
        let el = null;
        if (fracao >= 0.9995) {
            el = document.createElementNS(svgNS, 'circle');
            el.setAttribute('cx', cx);
            el.setAttribute('cy', cy);
            el.setAttribute('r', r);
        } else {
            const fim = angulo + fracao * Math.PI * 2;
            el = document.createElementNS(svgNS, 'path');
            el.setAttribute('d', _caminhoDaFatia(cx, cy, r, angulo, fim));
            if (conf.rotulos) {
                const medida = _medidaDoRotulo(fracao, r);
                if (medida.fonte >= 9) {
                    const meio = angulo + fracao * Math.PI;
                    rotulos.push({
                        x: cx + Math.cos(meio) * medida.distancia,
                        y: cy + Math.sin(meio) * medida.distancia,
                        texto: (fracao * 100).toFixed(1).replace('.', ',') + '%',
                        fonte: medida.fonte,
                        chave: item.chave || '',
                    });
                }
            }
            angulo = fim;
        }
        el.setAttribute('fill', cor);
        el.setAttribute('stroke', cor);
        el.setAttribute('stroke-width', '1');
        el.classList.add('dados-fatia');
        if (item.chave) el.setAttribute('data-chave', item.chave);
        if (conf.aoClicar) {
            el.classList.add('dados-fatia-clicavel');
            el.addEventListener('click', () => conf.aoClicar(item));
        }
        if (conf.dica) {
            el.addEventListener('mouseenter', () => {
                el.classList.add('acesa');
                mostrarIconTooltip(el, conf.dica(item), true);
            });
            el.addEventListener('mouseleave', () => {
                el.classList.remove('acesa');
                esconderIconTooltip();
            });
        }
        grupoDasFatias.appendChild(el);
    });
    rotulos.forEach((rotulo) => {
        const texto = document.createElementNS(svgNS, 'text');
        texto.setAttribute('x', rotulo.x.toFixed(1));
        texto.setAttribute('y', rotulo.y.toFixed(1));
        texto.setAttribute('text-anchor', 'middle');
        texto.setAttribute('dominant-baseline', 'central');
        texto.setAttribute('font-size', rotulo.fonte.toFixed(1));
        texto.setAttribute('fill', '#ffffff');
        texto.classList.add('dados-fatia-rotulo');
        if (rotulo.chave) texto.setAttribute('data-chave', rotulo.chave);
        texto.textContent = rotulo.texto;
        grupoDosRotulos.appendChild(texto);
    });
    svg.appendChild(grupoDasFatias);
    svg.appendChild(grupoDosRotulos);
    return svg;
}

function _fita(itens, total, opcoes) {
    const conf = opcoes || {};
    const caixa = document.createElement('div');
    caixa.className = 'dados-fita';
    const barra = document.createElement('div');
    barra.className = 'dados-fita-barra';
    const soma = Number(total) || itens.reduce((a, i) => a + (Number(i.tokens) || 0), 0) || 1;
    itens.forEach((item) => {
        const fracao = Math.max(0, Number(item.tokens) || 0) / soma;
        if (fracao <= 0) return;
        const parte = document.createElement('span');
        parte.className = 'dados-fita-parte';
        parte.style.flex = '0 0 ' + (fracao * 100).toFixed(3) + '%';
        parte.style.background = item.cor || '#94a3b8';
        const rotulo = document.createElement('span');
        rotulo.className = 'dados-fita-rotulo';
        rotulo.textContent = _pctDe(item.tokens, soma);
        parte.appendChild(rotulo);
        if (conf.dica) {
            parte.addEventListener('mouseenter', () => {
                parte.classList.add('acesa');
                mostrarIconTooltip(parte, conf.dica(item), true);
            });
            parte.addEventListener('mouseleave', () => {
                parte.classList.remove('acesa');
                esconderIconTooltip();
            });
        }
        barra.appendChild(parte);
    });
    caixa.appendChild(barra);
    return caixa;
}

function ajustarRotulosDaFita(caixa) {
    if (!caixa) return;
    caixa.querySelectorAll('.dados-fita-parte').forEach((parte) => {
        const rotulo = parte.querySelector('.dados-fita-rotulo');
        if (!rotulo) return;
        rotulo.hidden = false;
        if (!parte.clientWidth) return;
        rotulo.hidden = (parte.clientWidth - rotulo.scrollWidth) < 8;
    });
}

const COR_DA_RESERVA = '#64748b';

function _agruparDetalhes(categoria, limite) {
    const base = categoria.cor || CORES_DO_MAPA[categoria.chave] || '#94a3b8';
    const partes = (categoria.detalhes || [])
        .filter((d) => Number(d.tokens) > 0)
        .map((d) => ({ nome: String(d.nome || ''), tokens: Number(d.tokens) || 0, reserva: !!d.reserva }))
        .sort((a, b) => (Number(a.reserva) - Number(b.reserva)) || (b.tokens - a.tokens));
    if (!partes.length) return [];
    const maximo = Math.max(0, Number(limite) || 0);
    let lista = partes;
    if (maximo > 0 && partes.length > maximo) {
        const n = Math.max(0, maximo - 1);
        const resto = partes.slice(n).reduce((a, d) => a + d.tokens, 0);
        lista = partes.slice(0, n);
        lista.push({ nome: `Outras ${partes.length - n}`, tokens: resto });
    }
    return lista.map((d, i) => ({
        ...d,
        cor: d.reserva ? COR_DA_RESERVA : tomDaCor(base, i, lista.length),
    }));
}

function preencherContadorDoMapa(mapa) {
    const contador = document.querySelector('[data-contador="contexto"]');
    if (!contador) return;
    if (!mapa || !mapa.pronto) {
        contador.textContent = '';
        contador.removeAttribute('title');
        return;
    }
    const nomeDoModelo = (mapa.modelo && mapa.modelo.nome) || '';
    contador.textContent = emMil(mapa.total) + ' tokens por chamada' + (nomeDoModelo ? ' · ' + nomeDoModelo : '');
    contador.title = formatarNumero(mapa.total) + ' tokens em cada chamada (instruções + ferramentas + histórico da conversa).';
}

function cartaoDoMapa(mapa) {
    const bloco = document.createElement('div');
    bloco.className = 'dados-mapa';
    preencherContadorDoMapa(mapa);
    if (!mapa || !mapa.pronto) {
        const espera = document.createElement('div');
        espera.className = 'dados-vazio';
        espera.textContent = 'A medir a memória de contexto...';
        bloco.appendChild(espera);
        return bloco;
    }
    const nomeDoModelo = (mapa.modelo && mapa.modelo.nome) || '';

    const usadas = new Set();
    const categorias = (mapa.categorias || []).map((c) => ({ ...c, cor: corDaCategoria(c.chave, usadas) }));
    const totalGeral = Number(mapa.total) || categorias.reduce((a, c) => a + (Number(c.tokens) || 0), 0) || 1;
    if (!_detalheDoMapaIniciado) {
        const maior = categorias.slice().sort((a, b) => (Number(b.tokens) || 0) - (Number(a.tokens) || 0))[0];
        _categoriaDoMapaAberta = maior ? maior.chave : '';
        _detalheDoMapaIniciado = true;
    }

    const legenda = document.createElement('div');
    legenda.className = 'dados-mapa-legenda principal';
    const detalhe = document.createElement('div');
    detalhe.className = 'dados-mapa-detalhe';
    detalhe.hidden = true;

    function marcarAtiva() {
        legenda.querySelectorAll('.dados-mapa-item').forEach((el) => {
            el.classList.toggle('ativa', el.dataset.chave === _categoriaDoMapaAberta);
        });
        const svg = corpo.querySelector('.dados-pizza');
        if (!svg) return;
        const grupoDasFatias = svg.querySelector('.dados-fatias');
        const grupoDosRotulos = svg.querySelector('.dados-rotulos');
        const escolhida = _categoriaDoMapaAberta
            ? svg.querySelector('.dados-fatia[data-chave="' + _categoriaDoMapaAberta + '"]')
            : null;
        svg.classList.toggle('com-ativa', !!escolhida);
        svg.querySelectorAll('.dados-fatia.ativa').forEach((el) => el.classList.remove('ativa'));
        svg.querySelectorAll('.dados-fatia-rotulo.ativa').forEach((el) => el.classList.remove('ativa'));
        if (!escolhida) return;
        if (grupoDasFatias && grupoDasFatias.lastElementChild !== escolhida) {
            grupoDasFatias.appendChild(escolhida);
            void escolhida.getBoundingClientRect();
        }
        escolhida.classList.add('ativa');
        const rotulo = svg.querySelector('.dados-fatia-rotulo[data-chave="' + _categoriaDoMapaAberta + '"]');
        if (!rotulo) return;
        if (grupoDosRotulos && grupoDosRotulos.lastElementChild !== rotulo) {
            grupoDosRotulos.appendChild(rotulo);
            void rotulo.getBoundingClientRect();
        }
        rotulo.classList.add('ativa');
    }

    let limiteDeItens = 0;

    function desenharDetalhe() {
        detalhe.innerHTML = '';
        const categoria = categorias.find((c) => c.chave === _categoriaDoMapaAberta);
        if (!categoria) {
            detalhe.hidden = true;
            return;
        }
        detalhe.hidden = false;
        const topo = document.createElement('div');
        topo.className = 'dados-mapa-detalhe-topo';
        const nome = document.createElement('div');
        nome.className = 'settings-secao';
        nome.textContent = categoria.nome;
        const fechar = document.createElement('button');
        fechar.type = 'button';
        fechar.className = 'dados-mapa-fechar';
        fechar.textContent = 'Fechar';
        fechar.addEventListener('click', () => {
            _categoriaDoMapaAberta = '';
            desenharDetalhe();
            marcarAtiva();
        });
        topo.append(nome, fechar);
        detalhe.appendChild(topo);

        const partes = _agruparDetalhes(categoria, limiteDeItens);
        if (!partes.length) {
            const vazio = document.createElement('div');
            vazio.className = 'dados-mapa-reserva';
            vazio.textContent = 'Sem detalhe para esta categoria.';
            detalhe.appendChild(vazio);
            return;
        }
        const totalCat = partes.reduce((a, p) => a + p.tokens, 0) || Number(categoria.tokens) || 1;
        const corpoDetalhe = document.createElement('div');
        corpoDetalhe.className = 'dados-mapa-detalhe-corpo';
        corpoDetalhe.appendChild(_fita(partes, totalCat, {
            dica: (i) => formatarTokens(i.tokens),
        }));
        const legendaDetalhe = document.createElement('div');
        legendaDetalhe.className = 'dados-mapa-legenda detalhe';
        partes.forEach((parte) => {
            const item = document.createElement('div');
            item.className = 'dados-mapa-item';
            const ponto = document.createElement('span');
            ponto.className = 'dados-mapa-ponto';
            ponto.style.background = parte.cor;
            const rotulo = document.createElement('span');
            rotulo.className = 'dados-mapa-nome';
            rotulo.textContent = parte.nome;
            item.append(ponto, rotulo);
            item.addEventListener('mouseenter', () => mostrarIconTooltip(item, formatarTokens(parte.tokens), true));
            item.addEventListener('mouseleave', esconderIconTooltip);
            legendaDetalhe.appendChild(item);
        });
        corpoDetalhe.appendChild(legendaDetalhe);
        detalhe.appendChild(corpoDetalhe);
        requestAnimationFrame(() => ajustarRotulosDaFita(detalhe));

        if (categoria.chave === 'historico' && mapa.teto_do_historico) {
            const h = mapa.historico || {};
            const teto = document.createElement('div');
            teto.className = 'dados-mapa-reserva';
            teto.textContent = 'Teto do histórico' + (nomeDoModelo ? ' (' + nomeDoModelo + ')' : '')
                + ': ' + formatarNumero(mapa.teto_do_historico) + ' tokens · '
                + formatarNumero(h.usado) + ' usados · '
                + formatarNumero(h.reservado) + ' reservados pelo sistema ('
                + numeroComVirgula(h.reservado_pct) + '%)';
            detalhe.appendChild(teto);
        }
    }

    function abrirDetalhe(categoria) {
        const abrindo = _categoriaDoMapaAberta !== categoria.chave;
        _categoriaDoMapaAberta = abrindo ? categoria.chave : '';
        limiteDeItens = 0;
        desenharDetalhe();
        marcarAtiva();
        if (abrindo) requestAnimationFrame(ajustarDetalheAoPainel);
    }

    function ajustarDetalheAoPainel() {
        if (detalhe.hidden || !_categoriaDoMapaAberta) return;
        const painel = ['memorias', 'dados']
            .map((nome) => document.querySelector('[data-settings-panel="' + nome + '"]'))
            .find((el) => el && !el.classList.contains('hidden') && el.getBoundingClientRect().height > 0);
        if (!painel) return;
        const caixa = painel.getBoundingClientRect();
        if (!caixa.height) return;
        const cartao = detalhe.closest('.dados-mapa');
        const folga = (parseFloat(getComputedStyle(painel).paddingBottom) || 0)
            + (cartao ? (parseFloat(getComputedStyle(cartao).paddingBottom) || 0) : 0);
        const limite = caixa.bottom - folga - 1;
        for (let volta = 0; volta < 24; volta += 1) {
            const atual = detalhe.getBoundingClientRect();
            const excesso = atual.bottom - limite;
            if (excesso <= 0.5) break;
            const item = detalhe.querySelector('.dados-mapa-legenda .dados-mapa-item');
            const alturaDaLinha = (item ? item.getBoundingClientRect().height : 28) + 2;
            const cortar = Math.max(1, Math.ceil(excesso / alturaDaLinha)) * 4;
            const categoria = categorias.find((c) => c.chave === _categoriaDoMapaAberta);
            const total = ((categoria && categoria.detalhes) || []).filter((d) => Number(d.tokens) > 0).length;
            const visiveis = Math.min(total, limiteDeItens > 0 ? limiteDeItens : total);
            const novo = Math.max(1, visiveis - cortar);
            if (limiteDeItens > 0 && novo >= limiteDeItens) break;
            limiteDeItens = novo;
            desenharDetalhe();
        }
        ajustarRotulosDaFita(detalhe);
    }

    const corpo = document.createElement('div');
    corpo.className = 'dados-mapa-corpo';
    corpo.appendChild(_pizza(categorias, totalGeral, {
        tamanho: 240,
        rotulos: true,
        aoClicar: abrirDetalhe,
        dica: (c) => formatarTokens(c.tokens),
    }));

    categorias.forEach((c) => {
        const item = document.createElement('button');
        item.type = 'button';
        item.className = 'dados-mapa-item';
        item.dataset.chave = c.chave;
        const ponto = document.createElement('span');
        ponto.className = 'dados-mapa-ponto';
        ponto.style.background = c.cor;
        const nome = document.createElement('span');
        nome.className = 'dados-mapa-nome';
        nome.textContent = c.nome;
        item.append(ponto, nome);
        item.addEventListener('click', () => abrirDetalhe(c));
        item.addEventListener('mouseenter', () => mostrarIconTooltip(item, formatarTokens(c.tokens), true));
        item.addEventListener('mouseleave', esconderIconTooltip);
        legenda.appendChild(item);
    });
    corpo.appendChild(legenda);
    bloco.appendChild(corpo);

    bloco.appendChild(detalhe);
    bloco.ajustarDetalhe = ajustarDetalheAoPainel;
    desenharDetalhe();
    marcarAtiva();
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

let _historicoAberto = '';
let _historicoCorpo = null;
let _historicoCorpoDe = '';
let _historicoAssinatura = '';
let _historicoEmEdicao = false;

function pintarArquivosDoHistorico(alvo, arquivos) {
    const contador = document.querySelector('[data-contador="arquivos_historico"]');
    const todosKb = arquivos.reduce((a, f) => a + (Number(f.kb) || 0), 0);
    if (contador) contador.textContent = arquivos.length
        ? contar(arquivos.length, 'tarefa', 'tarefas') + ' · ' + formatarTamanhoEmKb(todosKb)
        : '';
    if (!arquivos.length) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Nenhuma conversa guardada.';
        alvo.appendChild(vazio);
        return;
    }
    const assinatura = arquivos.map((f) => [f.chave, f.de, f.ate, f.kb, f.commit, f.titulo].join(':')).join(',');
    if (assinatura !== _historicoAssinatura) {
        _historicoAssinatura = assinatura;
        _historicoCorpo = null;
        _historicoCorpoDe = '';
    }
    const cartao = document.createElement('div');
    cartao.className = 'dados-cartao';
    const lista = document.createElement('div');
    lista.className = 'dados-notas';
    lista.innerHTML = arquivos.map((f) => {
        const partes = [];
        if (f.titulo) partes.push(String(f.titulo));
        partes.push(contar(Number(f.mensagens) || 0, 'mensagem', 'mensagens'));
        if (f.commit) partes.push('commit ' + String(f.commit));
        if (Number(f.kb) > 0) partes.push(formatarTamanhoEmKb(f.kb));
        const meta = escapeHtml(partes.join(' · '));
        return '<div class="dados-nota-caixa" data-chave="' + escapeHtml(String(f.chave || '')) + '"'
            + ' data-de="' + escapeHtml(String(f.de ?? '')) + '"'
            + ' data-ate="' + escapeHtml(String(f.ate ?? '')) + '"'
            + ' data-nome="' + escapeHtml(String(f.nome || '')) + '"'
            + ' data-titulo="' + escapeHtml(String(f.titulo || '')) + '"'
            + ' data-commit="' + escapeHtml(String(f.commit || '')) + '"'
            + (f.atual ? ' data-atual="1"' : '') + '>'
            + '<div class="dados-nota">'
            + '<div class="dados-nota-nome">' + escapeHtml(String(f.nome || f.chave || '')) + '</div>'
            + '<div class="dados-nota-meta">' + meta + '</div>'
            + '</div></div>';
    }).join('');
    lista.addEventListener('click', (e) => {
        const caixa = e.target.closest('.dados-nota-caixa');
        if (!caixa) return;
        if (_historicoEmEdicao) return;
        if (e.target.closest('.dados-nota-clip')) return;
        if (_historicoAberto === caixa.dataset.chave) fecharHistoricoNaCaixa(caixa);
        else abrirHistoricoNaCaixa(caixa);
    });
    cartao.appendChild(lista);
    alvo.appendChild(cartao);
    if (_historicoAberto) {
        const caixa = lista.querySelector('.dados-nota-caixa[data-chave="' + _historicoAberto + '"]');
        if (caixa) abrirHistoricoNaCaixa(caixa);
    }
}

function corpoDaCaixaDoHistorico(caixa) {
    let clip = caixa.querySelector('.dados-nota-clip');
    if (clip) return clip.querySelector('.dados-nota-corpo');
    clip = document.createElement('div');
    clip.className = 'dados-nota-clip';
    const interno = document.createElement('div');
    interno.className = 'dados-nota-inner';
    const corpo = document.createElement('div');
    corpo.className = 'dados-nota-corpo dados-historico-corpo';
    interno.appendChild(corpo);
    clip.appendChild(interno);
    caixa.appendChild(clip);
    return corpo;
}

function fecharHistoricoNaCaixa(caixa) {
    _historicoAberto = '';
    caixa.classList.remove('aberta');
}

function montarVisualizadorDoHistorico(texto, tarefa) {
    const bloco = document.createElement('div');
    bloco.className = 'dados-historico';
    let dados = null;
    try {
        dados = JSON.parse(texto);
    } catch (e) {
        dados = null;
    }
    if (!dados || !Array.isArray(dados.mensagens)) {
        const aviso = document.createElement('div');
        aviso.className = 'dados-vazio';
        aviso.textContent = 'Não consegui ler o histórico.';
        bloco.appendChild(aviso);
        return bloco;
    }
    const todas = dados.mensagens;
    const de = tarefa && Number.isFinite(tarefa.de) ? Math.max(0, tarefa.de) : 0;
    const ate = tarefa && Number.isFinite(tarefa.ate) && tarefa.ate > de
        ? Math.min(todas.length, tarefa.ate) : todas.length;
    const mensagens = todas.slice(de, ate);
    const info = document.createElement('div');
    info.className = 'dados-historico-info';
    const partes = [];
    if (tarefa && tarefa.nome) partes.push(tarefa.nome);
    partes.push(contar(mensagens.length, 'mensagem', 'mensagens'));
    if (tarefa && tarefa.commit) partes.push('commit ' + tarefa.commit);
    if (tarefa && tarefa.titulo) partes.push(tarefa.titulo);
    info.textContent = partes.join(' · ');
    bloco.appendChild(info);

    const lista = document.createElement('div');
    lista.className = 'dados-historico-lista';
    lista.innerHTML = mensagens.map((m, i) => {
        const doModelo = !!(m && m.role === 'model');
        const resumo = String((m && m.text) || '').replace(/\s+/g, ' ').trim();
        return '<div class="dados-historico-msg" data-indice="' + i + '">'
            + '<button type="button" class="dados-historico-cabeca">'
            + '<span class="dados-historico-papel' + (doModelo ? ' axio' : '') + '">'
            + (doModelo ? 'Axio' : 'Você') + '</span>'
            + '<span class="dados-historico-resumo">' + escapeHtml(resumo.slice(0, 140) || '(vazia)') + '</span>'
            + '</button>'
            + '<div class="md-corpo-clip"><div class="md-corpo"><div class="dados-historico-texto"></div></div></div>'
            + '</div>';
    }).join('');
    lista.addEventListener('click', (e) => {
        const copiar = e.target.closest('.copy-code-btn');
        if (copiar) {
            e.stopPropagation();
            const codigo = copiar.closest('.code-block-container').querySelector('code');
            if (codigo && navigator.clipboard) navigator.clipboard.writeText(codigo.textContent);
            return;
        }
        const cabeca = e.target.closest('.dados-historico-cabeca');
        if (!cabeca) return;
        const msg = cabeca.closest('.dados-historico-msg');
        if (!msg) return;
        const abriu = msg.classList.toggle('aberto');
        const alvo = msg.querySelector('.dados-historico-texto');
        if (!abriu || !alvo || alvo.dataset.pronto) return;
        const m = mensagens[Number(msg.dataset.indice)] || {};
        alvo.innerHTML = formatMessage(String(m.text || ''), m.role !== 'model');
        alvo.dataset.pronto = '1';
    });
    bloco.appendChild(lista);
    return bloco;
}

async function abrirHistoricoNaCaixa(caixa) {
    const chave = caixa.dataset.chave || '';
    const marca = chave + '|' + _historicoAssinatura;
    _historicoAberto = chave;
    caixa.classList.add('aberta');
    const corpo = corpoDaCaixaDoHistorico(caixa);
    if (_historicoCorpo && _historicoCorpoDe === marca) {
        if (corpo.firstElementChild !== _historicoCorpo) {
            corpo.innerHTML = '';
            corpo.appendChild(_historicoCorpo);
        }
        ajustarAlturaDoHistorico();
        return;
    }
    corpo.innerHTML = '';
    const aviso = document.createElement('div');
    aviso.className = 'dados-vazio';
    aviso.textContent = 'A carregar...';
    corpo.appendChild(aviso);
    try {
        const resp = await fetch('/api/memorias/texto?qual=historico', { cache: 'no-store' });
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (_historicoAberto !== chave || _historicoEmEdicao) return;
        _historicoCorpo = montarVisualizadorDoHistorico(r.texto || '', {
            de: Number(caixa.dataset.de),
            ate: Number(caixa.dataset.ate),
            nome: caixa.dataset.nome || '',
            titulo: caixa.dataset.titulo || '',
            commit: caixa.dataset.commit || '',
        });
        _historicoCorpoDe = marca;
        corpo.innerHTML = '';
        corpo.appendChild(_historicoCorpo);
        ajustarAlturaDoHistorico();
    } catch (e) {
        if (_historicoAberto !== chave) return;
        corpo.innerHTML = '';
        const erro = document.createElement('div');
        erro.className = 'dados-vazio';
        erro.textContent = 'Não consegui ler o histórico: ' + e.message;
        corpo.appendChild(erro);
    }
}

function ajustarAlturaDoHistorico() {
    const lista = document.querySelector('#dados-historico-arquivos .dados-historico-lista');
    if (!lista || lista.offsetParent === null) return;
    const painel = document.querySelector('[data-settings-panel="memorias"]');
    if (!painel) return;
    const caixa = painel.getBoundingClientRect();
    if (!caixa.height) return;
    const folga = (parseFloat(getComputedStyle(painel).paddingBottom) || 0) + 12;
    const topo = lista.getBoundingClientRect().top;
    lista.style.height = Math.max(160, Math.floor(caixa.bottom - folga - topo)) + 'px';
}

export function historicoOcupado() {
    return _historicoEmEdicao;
}

export async function editarHistoricoDaConversa() {
    if (_historicoEmEdicao) return;
    const alvo = document.getElementById('dados-historico-arquivos');
    if (!alvo) return;
    _historicoEmEdicao = true;
    _historicoAberto = '';
    let texto = '';
    try {
        const resp = await fetch('/api/memorias/texto?qual=historico', { cache: 'no-store' });
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        texto = r.texto || '';
    } catch (e) {
        _historicoEmEdicao = false;
        showAlert('Não consegui ler o histórico: ' + e.message);
        return;
    }
    alvo.innerHTML = '';
    const cartao = document.createElement('div');
    cartao.className = 'dados-cartao dados-historico-editor-cartao';
    const area = document.createElement('textarea');
    area.className = 'dados-editor dados-historico-editor';
    area.spellcheck = false;
    area.setAttribute('autocomplete', 'off');
    area.setAttribute('autocapitalize', 'off');
    area.setAttribute('aria-label', 'Histórico da conversa');
    area.value = texto;
    const acoes = document.createElement('div');
    acoes.className = 'dados-editor-acoes';
    const dica = document.createElement('span');
    dica.className = 'dados-editor-dica';
    dica.textContent = "O histórico é o JSON com a lista 'mensagens' (role user/model e text). Guardar substitui a conversa guardada.";
    const cancelar = document.createElement('button');
    cancelar.type = 'button';
    cancelar.className = 'conectores-botao';
    cancelar.textContent = 'Cancelar';
    cancelar.addEventListener('click', () => sairDaEdicaoDoHistorico());
    const salvar = document.createElement('button');
    salvar.type = 'button';
    salvar.className = 'conectores-botao';
    salvar.textContent = 'Guardar';
    salvar.addEventListener('click', () => salvarHistoricoEditado(area));
    acoes.append(dica, cancelar, salvar);
    cartao.append(area, acoes);
    alvo.appendChild(cartao);
    ajustarAlturaDoEditorDoHistorico();
    area.focus();
    area.setSelectionRange(0, 0);
    area.scrollTop = 0;
}

function ajustarAlturaDoEditorDoHistorico() {
    const area = document.querySelector('#dados-historico-arquivos .dados-historico-editor');
    if (!area || area.offsetParent === null) return;
    const painel = document.querySelector('[data-settings-panel="memorias"]');
    if (!painel) return;
    const caixa = painel.getBoundingClientRect();
    if (!caixa.height) return;
    const acoes = area.parentElement.querySelector('.dados-editor-acoes');
    const folga = (parseFloat(getComputedStyle(painel).paddingBottom) || 0) + 12
        + (acoes ? acoes.getBoundingClientRect().height : 32);
    const topo = area.getBoundingClientRect().top;
    area.style.height = Math.max(240, Math.floor(caixa.bottom - folga - topo)) + 'px';
}

function limparEstadoDoHistorico() {
    _historicoEmEdicao = false;
    _historicoAberto = '';
    _historicoCorpo = null;
    _historicoCorpoDe = '';
    _historicoAssinatura = '';
}

function sairDaEdicaoDoHistorico() {
    limparEstadoDoHistorico();
    if (_ultimo) pintar(_ultimo);
}

async function salvarHistoricoEditado(area) {
    try {
        const resp = await fetch('/api/memorias/texto', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ qual: 'historico', texto: area.value }),
        });
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
        limparEstadoDoHistorico();
        await carregarUsoDados(true);
    } catch (e) {
        showAlert('Não consegui gravar: ' + e.message);
    }
}

window.addEventListener('resize', () => {
    ajustarAlturaDoHistorico();
    ajustarAlturaDoEditorDoHistorico();
});

function pintar(dados) {
    _assinatura = JSON.stringify(dados);
    _ultimo = dados;
    if (dados && dados.ok) guardarCacheLocal(dados);
    const contexto = document.getElementById('dados-contexto');
    const mapaAlvo = document.getElementById('dados-mapa');
    const arquivos = document.getElementById('dados-historico-arquivos');
    const caches = document.getElementById('dados-caches');
    if (!contexto || !caches) return;
    contexto.innerHTML = '';
    caches.innerHTML = '';
    if (mapaAlvo) mapaAlvo.innerHTML = '';
    if (arquivos && !_historicoEmEdicao) arquivos.innerHTML = '';
    if (!dados || !dados.ok) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Não consegui ler o uso de dados.';
        contexto.appendChild(vazio);
        return;
    }
    contexto.appendChild(baloesDosModelos(dados.historico, dados.modelos));
    if (mapaAlvo && dados.mapa) {
        const cartao = cartaoDoMapa(dados.mapa);
        mapaAlvo.appendChild(cartao);
        requestAnimationFrame(() => { if (cartao.ajustarDetalhe) cartao.ajustarDetalhe(); });
    }
    if (arquivos && !_historicoEmEdicao) pintarArquivosDoHistorico(arquivos, dados.arquivos_do_historico || []);
    for (const p of [...(dados.pastas || []), ...(dados.pastas_globais || [])]) {
        caches.appendChild(linhaDaPasta(p));
    }
}

const botaoLimparHistorico = document.getElementById('dados-historico-limpar');
if (botaoLimparHistorico) {
    botaoLimparHistorico.innerHTML = svgDaLixeira();
    botaoLimparHistorico.addEventListener('click', () => openClearContextPopup());
}

function painelVisivel() {
    const visivel = (seletor) => {
        const el = document.querySelector(seletor);
        if (!el || el.classList.contains('hidden')) return false;
        const caixa = el.getBoundingClientRect();
        return caixa.width > 0 && caixa.height > 0;
    };
    if (visivel('[data-settings-panel="dados"]')) return true;
    return visivel('[data-settings-panel="memorias"]')
        && (visivel('#memorias-vista-historico') || visivel('#memorias-vista-contexto'));
}

function campoEmEdicao() {
    const ativo = document.activeElement;
    if (!ativo || !ativo.closest) return false;
    if (!ativo.closest('#dados-contexto') && !ativo.closest('#dados-historico-arquivos')) return false;
    if (ativo.tagName === 'TEXTAREA') return true;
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
