import { extensaoDe } from '../../editor/familia_ficheiro.js';

const FORMATOS = ['mp3', 'wav', 'ogg', 'm4a', 'flac', 'opus'];
const PASSO_SEGUNDOS = 10;
const MAXIMO_PARA_ONDA = 80 * 1024 * 1024;
const ALTURA_DA_ONDA = 72;

const ICONE_PLAY = '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5.2v13.6L19 12z"/></svg>';
const ICONE_PAUSA = '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="7" y="5.4" width="3.4" height="13.2" rx="1.1"/><rect x="13.6" y="5.4" width="3.4" height="13.2" rx="1.1"/></svg>';
const ICONE_VOLTA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M11 18l-6-6 6-6"/><path d="M19 18l-6-6 6-6"/></svg>';
const ICONE_AVANCA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M5 6l6 6-6 6"/><path d="M13 6l6 6-6 6"/></svg>';
const ICONE_SOM = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h3l4 3.5v-11L7 10z"/><path d="M15.5 9.2a4 4 0 010 5.6"/><path d="M18.2 6.8a7.4 7.4 0 010 10.4"/></svg>';
const ICONE_MUDO = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10v4h3l4 3.5v-11L7 10z"/><path d="M16 9.5l5 5"/><path d="M21 9.5l-5 5"/></svg>';
const ICONE_MAIS = '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg>';

function avisarFicheiroCriado(area, caminho) {
    try {
        const electron = typeof window !== 'undefined' && window.require ? window.require('electron') : null;
        if (electron && electron.ipcRenderer) electron.ipcRenderer.send('preview:ficheiro-criado', { area: area || '', caminho: caminho || '' });
    } catch (erro) {}
}

export function tempoTexto(segundos) {
    const total = Math.max(0, Math.floor(Number(segundos) || 0));
    const horas = Math.floor(total / 3600);
    const minutos = Math.floor((total % 3600) / 60);
    const seg = total % 60;
    const dois = (n) => String(n).padStart(2, '0');
    if (horas > 0) return horas + ':' + dois(minutos) + ':' + dois(seg);
    return minutos + ':' + dois(seg);
}

export function calcularPicos(dados, quantidade) {
    const picos = new Float32Array(quantidade);
    const passo = Math.max(1, Math.floor(dados.length / quantidade));
    let maior = 0;
    for (let i = 0; i < quantidade; i++) {
        const inicio = i * passo;
        const fim = Math.min(dados.length, inicio + passo);
        let pico = 0;
        for (let j = inicio; j < fim; j += 4) {
            const valor = Math.abs(dados[j]);
            if (valor > pico) pico = valor;
        }
        picos[i] = pico;
        if (pico > maior) maior = pico;
    }
    if (maior > 0) {
        for (let i = 0; i < quantidade; i++) picos[i] /= maior;
    }
    return picos;
}

function pintarOnda(canvas, picos, cor) {
    const largura = Math.max(1, Math.round(canvas.clientWidth || 520));
    const altura = ALTURA_DA_ONDA;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(largura * dpr);
    canvas.height = Math.round(altura * dpr);
    const g = canvas.getContext('2d');
    if (!g) return;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, largura, altura);
    if (!picos || !picos.length) {
        g.fillStyle = 'rgba(214,216,220,0.10)';
        g.fillRect(0, altura / 2 - 1, largura, 2);
        return;
    }
    g.fillStyle = cor;
    const passo = largura / picos.length;
    const barra = Math.max(1.5, passo * 0.58);
    for (let i = 0; i < picos.length; i++) {
        const h = Math.max(3, picos[i] * (altura - 8));
        const x = i * passo + (passo - barra) / 2;
        const y = (altura - h) / 2;
        const r = Math.min(barra / 2, h / 2);
        g.beginPath();
        if (typeof g.roundRect === 'function') {
            g.roundRect(x, y, barra, h, r);
        } else {
            g.rect(x, y, barra, h);
        }
        g.fill();
    }
}

function pintarBarra(input, fracao) {
    if (!input) return;
    const pct = Math.max(0, Math.min(100, fracao * 100));
    input.style.setProperty('--p', pct.toFixed(1) + '%');
}

export async function montar(caixa, alvo, ctx) {
    const ext = (extensaoDe(alvo.nome) || '').toUpperCase();
    const media = document.createElement('audio');
    media.preload = 'metadata';
    media.src = alvo.url;
    media.style.display = 'none';

    const raiz = document.createElement('div');
    raiz.className = 'vw-audio';
    const opcoes = FORMATOS.map((f) => '<button type="button" class="vw-audio-formato" data-formato="' + f + '">' + f.toUpperCase() + '</button>').join('');
    raiz.innerHTML = [
        '<div class="vw-audio-painel">',
        '  <div class="vw-audio-topo">',
        '    <span class="vw-audio-nome"></span>',
        '    <button type="button" class="vw-audio-mais" title="Mais opções" aria-label="Mais opções">' + ICONE_MAIS + '</button>',
        '  </div>',
        '  <div class="vw-audio-meta"></div>',
        '  <div class="vw-audio-menu" role="menu">',
        '    <div class="vw-audio-menu-titulo">Converter para</div>',
        '    <div class="vw-audio-formatos">' + opcoes + '</div>',
        '    <div class="vw-audio-menu-estado"></div>',
        '  </div>',
        '  <div class="vw-audio-onda">',
        '    <canvas class="vw-audio-onda-base"></canvas>',
        '    <div class="vw-audio-onda-feita"><canvas class="vw-audio-onda-acesa"></canvas></div>',
        '  </div>',
        '  <input class="vw-audio-barra" type="range" min="0" max="1000" step="1" value="0" aria-label="Posição">',
        '  <div class="vw-audio-tempo">',
        '    <span class="vw-audio-atual">0:00</span>',
        '    <span class="vw-audio-total">0:00</span>',
        '  </div>',
        '  <div class="vw-audio-controlos">',
        '    <button type="button" class="vw-audio-volta" title="Voltar ' + PASSO_SEGUNDOS + ' s" aria-label="Voltar ' + PASSO_SEGUNDOS + ' segundos">' + ICONE_VOLTA + '</button>',
        '    <button type="button" class="vw-audio-play" title="Reproduzir" aria-label="Reproduzir">' + ICONE_PLAY + '</button>',
        '    <button type="button" class="vw-audio-avanca" title="Adiantar ' + PASSO_SEGUNDOS + ' s" aria-label="Adiantar ' + PASSO_SEGUNDOS + ' segundos">' + ICONE_AVANCA + '</button>',
        '    <div class="vw-audio-som">',
        '      <button type="button" class="vw-audio-mudo" title="Silenciar" aria-label="Silenciar">' + ICONE_SOM + '</button>',
        '      <input class="vw-audio-volume" type="range" min="0" max="100" step="1" value="100" aria-label="Volume">',
        '    </div>',
        '  </div>',
        '</div>'
    ].join('\n');
    caixa.appendChild(raiz);
    caixa.appendChild(media);

    const nomeEl = raiz.querySelector('.vw-audio-nome');
    const metaEl = raiz.querySelector('.vw-audio-meta');
    const maisEl = raiz.querySelector('.vw-audio-mais');
    const menuEl = raiz.querySelector('.vw-audio-menu');
    const estadoEl = raiz.querySelector('.vw-audio-menu-estado');
    const ondaEl = raiz.querySelector('.vw-audio-onda');
    const baseEl = raiz.querySelector('.vw-audio-onda-base');
    const feitaEl = raiz.querySelector('.vw-audio-onda-feita');
    const acesaEl = raiz.querySelector('.vw-audio-onda-acesa');
    const barraEl = raiz.querySelector('.vw-audio-barra');
    const atualEl = raiz.querySelector('.vw-audio-atual');
    const totalEl = raiz.querySelector('.vw-audio-total');
    const playEl = raiz.querySelector('.vw-audio-play');
    const voltaEl = raiz.querySelector('.vw-audio-volta');
    const avancaEl = raiz.querySelector('.vw-audio-avanca');
    const mudoEl = raiz.querySelector('.vw-audio-mudo');
    const volumeEl = raiz.querySelector('.vw-audio-volume');

    nomeEl.textContent = alvo.nome;
    nomeEl.title = alvo.caminho;
    let picos = null;
    let arrastando = false;
    let convertendo = false;
    let observador = null;
    let ultimoVolume = 1;

    const dur = () => (Number.isFinite(media.duration) ? media.duration : 0);

    function pintarProgresso() {
        const total = dur();
        const atual = media.currentTime || 0;
        const fracao = total > 0 ? Math.min(1, atual / total) : 0;
        atualEl.textContent = tempoTexto(atual);
        totalEl.textContent = tempoTexto(total);
        if (!arrastando) {
            barraEl.value = String(Math.round(fracao * 1000));
            pintarBarra(barraEl, fracao);
        }
        feitaEl.style.width = (fracao * 100).toFixed(2) + '%';
    }

    function desenharOnda() {
        const largura = Math.max(1, Math.round(ondaEl.clientWidth || 520));
        baseEl.style.width = largura + 'px';
        acesaEl.style.width = largura + 'px';
        pintarOnda(baseEl, picos, 'rgba(214,216,220,0.20)');
        pintarOnda(acesaEl, picos, '#b4c45e');
    }

    function atualizarBotaoSom() {
        mudoEl.innerHTML = (media.muted || media.volume === 0) ? ICONE_MUDO : ICONE_SOM;
    }

    function alternarMenu(abrir) {
        const aberto = typeof abrir === 'boolean' ? abrir : !menuEl.classList.contains('aberto');
        menuEl.classList.toggle('aberto', aberto);
        maisEl.classList.toggle('aceso', aberto);
        menuEl.setAttribute('aria-hidden', aberto ? 'false' : 'true');
    }

    async function carregarOnda() {
        try {
            const resp = await fetch(alvo.url);
            if (!resp.ok) return;
            const tamanho = Number(resp.headers.get('Content-Length') || 0);
            if (tamanho > MAXIMO_PARA_ONDA) return;
            const buffer = await resp.arrayBuffer();
            const Contexto = window.AudioContext || window.webkitAudioContext;
            if (!Contexto) return;
            const contexto = new Contexto();
            let decodificado = null;
            try {
                decodificado = await contexto.decodeAudioData(buffer);
            } finally {
                try { contexto.close(); } catch (erro) {}
            }
            if (!decodificado) return;
            const quantidade = Math.max(60, Math.min(240, Math.round((ondaEl.clientWidth || 520) / 3)));
            picos = calcularPicos(decodificado.getChannelData(0), quantidade);
            desenharOnda();
        } catch (erro) {
        }
    }

    async function medirTamanho() {
        try {
            const resp = await fetch(alvo.url, { method: 'HEAD' });
            if (!resp.ok) return;
            const bytes = Number(resp.headers.get('Content-Length') || 0);
            if (!bytes) return;
            const mb = bytes / (1024 * 1024);
            const texto = mb >= 1 ? mb.toFixed(1).replace('.', ',') + ' MB' : Math.max(1, Math.round(bytes / 1024)) + ' KB';
            if (/(MB|KB)$/.test(metaEl.textContent)) return;
            metaEl.textContent = metaEl.textContent ? metaEl.textContent + ' · ' + texto : texto;
        } catch (erro) {}
    }

    async function converter(formato) {
        if (convertendo) return;
        convertendo = true;
        estadoEl.classList.remove('vw-audio-menu-erro');
        estadoEl.textContent = 'a converter para ' + formato.toUpperCase() + '...';
        try {
            const resp = await fetch('/api/audio/convert', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ caminho: alvo.caminho, formato: formato, area: alvo.area || '' })
            });
            const dados = await resp.json();
            if (!resp.ok || !dados.ok) throw new Error((dados && dados.error) || ('erro ' + resp.status));
            avisarFicheiroCriado(alvo.area || '', dados.caminho || '');
            estadoEl.innerHTML = '';
            const linha = document.createElement('div');
            linha.textContent = 'Criado: ' + dados.nome;
            estadoEl.appendChild(linha);
            const abrir = document.createElement('button');
            abrir.type = 'button';
            abrir.className = 'vw-audio-abrir';
            abrir.textContent = 'Abrir ' + dados.nome;
            abrir.addEventListener('click', () => {
                const area = alvo.area || '';
                location.hash = '#f=' + encodeURIComponent(dados.caminho) + (area ? '&a=' + encodeURIComponent(area) : '');
            });
            estadoEl.appendChild(abrir);
        } catch (erro) {
            estadoEl.classList.add('vw-audio-menu-erro');
            estadoEl.textContent = 'falhou: ' + ((erro && erro.message) || erro);
        } finally {
            convertendo = false;
        }
    }

    const aoCliqueFora = (ev) => {
        if (!menuEl.classList.contains('aberto')) return;
        if (raiz.contains(ev.target) && (menuEl.contains(ev.target) || maisEl.contains(ev.target))) return;
        alternarMenu(false);
    };
    document.addEventListener('mousedown', aoCliqueFora);

    media.addEventListener('loadedmetadata', () => {
        const total = dur();
        metaEl.textContent = [ext, tempoTexto(total)].filter(Boolean).join(' · ');
        ctx.concluir();
        pintarProgresso();
        medirTamanho();
        carregarOnda();
    });
    media.addEventListener('error', () => {
        ctx.falhar('Nao consegui tocar este ficheiro de audio (' + ext + '). Abra os 3 pontinhos e converta para MP3 ou WAV.');
    });
    media.addEventListener('timeupdate', pintarProgresso);
    media.addEventListener('durationchange', pintarProgresso);
    media.addEventListener('ended', () => {
        playEl.innerHTML = ICONE_PLAY;
        playEl.title = 'Reproduzir';
        playEl.setAttribute('aria-label', 'Reproduzir');
        pintarProgresso();
    });
    media.addEventListener('play', () => {
        playEl.innerHTML = ICONE_PAUSA;
        playEl.title = 'Pausar';
        playEl.setAttribute('aria-label', 'Pausar');
    });
    media.addEventListener('pause', () => {
        playEl.innerHTML = ICONE_PLAY;
        playEl.title = 'Reproduzir';
        playEl.setAttribute('aria-label', 'Reproduzir');
    });

    playEl.addEventListener('click', () => {
        if (media.paused) {
            media.play().catch((erro) => ctx.falhar('Nao consegui reproduzir: ' + ((erro && erro.message) || erro)));
        } else {
            media.pause();
        }
    });
    voltaEl.addEventListener('click', () => {
        media.currentTime = Math.max(0, (media.currentTime || 0) - PASSO_SEGUNDOS);
    });
    avancaEl.addEventListener('click', () => {
        const total = dur();
        media.currentTime = Math.min(total || Number.MAX_SAFE_INTEGER, (media.currentTime || 0) + PASSO_SEGUNDOS);
    });

    barraEl.addEventListener('input', () => {
        arrastando = true;
        const fracao = Number(barraEl.value) / 1000;
        pintarBarra(barraEl, fracao);
        atualEl.textContent = tempoTexto(fracao * dur());
        feitaEl.style.width = (fracao * 100).toFixed(2) + '%';
    });
    barraEl.addEventListener('change', () => {
        const fracao = Number(barraEl.value) / 1000;
        if (dur() > 0) media.currentTime = fracao * dur();
        arrastando = false;
        pintarProgresso();
    });
    ondaEl.addEventListener('click', (ev) => {
        const caixaOnda = ondaEl.getBoundingClientRect();
        if (!caixaOnda.width || dur() <= 0) return;
        const fracao = Math.max(0, Math.min(1, (ev.clientX - caixaOnda.left) / caixaOnda.width));
        media.currentTime = fracao * dur();
        pintarProgresso();
    });

    volumeEl.addEventListener('input', () => {
        const valor = Number(volumeEl.value);
        media.volume = valor / 100;
        media.muted = valor === 0;
        if (valor > 0) ultimoVolume = valor / 100;
        pintarBarra(volumeEl, valor / 100);
        atualizarBotaoSom();
    });
    mudoEl.addEventListener('click', () => {
        if (media.muted || media.volume === 0) {
            media.muted = false;
            const valor = Math.max(1, Math.round((ultimoVolume || 1) * 100));
            volumeEl.value = String(valor);
            media.volume = valor / 100;
            pintarBarra(volumeEl, valor / 100);
        } else {
            ultimoVolume = media.volume;
            media.muted = true;
        }
        atualizarBotaoSom();
    });

    maisEl.addEventListener('click', () => alternarMenu());
    raiz.addEventListener('click', (ev) => {
        const botao = ev.target.closest ? ev.target.closest('.vw-audio-formato') : null;
        if (botao) converter(botao.dataset.formato);
    });

    if (typeof ResizeObserver === 'function') {
        observador = new ResizeObserver(() => desenharOnda());
        observador.observe(ondaEl);
    }
    pintarBarra(volumeEl, 1);
    pintarBarra(barraEl, 0);
    atualizarBotaoSom();
    desenharOnda();

    const duracaoFerramenta = document.createElement('span');

    return {
        aoAtivar() {
            if (ctx.ferramentas) {
                duracaoFerramenta.textContent = ext ? ext : '';
                ctx.ferramentas.appendChild(duracaoFerramenta);
            }
        },
        destruir() {
            document.removeEventListener('mousedown', aoCliqueFora);
            if (observador) observador.disconnect();
            media.pause();
            media.removeAttribute('src');
            media.load();
            media.remove();
            raiz.remove();
        }
    };
}
