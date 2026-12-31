import { showAlert } from './ui.js';
import { contar } from './texto.js';
import { trocarVista } from './troca_suave.js';
import { linhaBase } from './uso_dados.js';
import { pintarConhecimento, conhecimentoOcupado, abrirConhecimento, fecharEdicaoDaNota } from './uso_dados_conhecimento.js';
import { escapeHtml } from './escape.js';

let _assinatura = '';
let _ultimo = null;
let _vigia = null;
let _editando = null;
let _pedidoEmVoo = false;
const _textos = new Map();

function textoDoCache(qual) {
    if (_textos.has(qual)) return _textos.get(qual);
    try {
        const guardado = localStorage.getItem('axio-memoria-texto:' + qual);
        if (guardado !== null) {
            _textos.set(qual, guardado);
            return guardado;
        }
    } catch (e) {
        return null;
    }
    return null;
}

const _vistas = new Map();

function guardarTextoNoCache(qual, texto) {
    _textos.set(qual, texto);
    if (_vistas.has(qual) && _vistas.get(qual).texto !== texto) _vistas.delete(qual);
    try {
        if (texto && texto.length < 700000) localStorage.setItem('axio-memoria-texto:' + qual, texto);
    } catch (e) {
        return;
    }
}

function emMil(n) {
    const v = Number(n) || 0;
    if (v >= 1000) return (v / 1000).toFixed(1).replace('.', ',') + ' mil';
    return String(v);
}

function formatarTokens(n) {
    return emMil(n) + ' tokens';
}

function formatarTamanhoEmKb(kb) {
    const v = Number(kb) || 0;
    if (v >= 1024) return (v / 1024).toFixed(1).replace('.', ',') + ' MB';
    return String(Math.round(v * 10) / 10).replace('.', ',') + ' KB';
}

function detalheDeOpcao(dados, chave) {
    if (chave === 'usar_preferencias' || chave === 'preferencias' || chave === 'preferencias_projeto') {
        return `${contar(dados.areas, 'área', 'áreas')} · ${formatarTokens(dados.tokens)}`;
    }
    if (chave === 'usar_glossario') {
        return `${contar(dados.termos, 'termo', 'termos')} · ${formatarTokens(dados.tokens)}`;
    }
    return `${contar(dados.notas || 0, 'nota', 'notas')} · ${formatarTamanhoEmKb(dados.kb)}`;
}

function ocupado() {
    return !!(_editando || conhecimentoOcupado());
}

function aplicarDados(dados) {
    _ultimo = dados;
    if (ocupado()) return;
    pintar(dados);
}

async function gravarOpcaoDeMemorias(chave, valor) {
    const resp = await fetch('/api/memorias/opcao', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chave, valor }),
    });
    const r = await resp.json();
    if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
    return r;
}

export function linhaDeOpcao(dados, chave) {
    const linha = linhaBase('dados-opcao');
    textoDoContador(linha, detalheDeOpcao(dados, chave));
    if (dados.descricao) linha.title = dados.descricao;
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = 'settings-toggle';
    botao.setAttribute('role', 'switch');
    const pino = document.createElement('span');
    pino.className = 'settings-toggle-knob';
    botao.appendChild(pino);
    const pintarBotao = (ligado) => {
        botao.classList.toggle('on', !!ligado);
        botao.setAttribute('aria-checked', ligado ? 'true' : 'false');
        botao.title = ligado ? 'Desativar' : 'Ativar';
    };
    pintarBotao(dados.ligado);
    botao.addEventListener('click', async () => {
        const valor = !botao.classList.contains('on');
        pintarBotao(valor);
        try {
            aplicarDados(await gravarOpcaoDeMemorias(chave, valor));
        } catch (e) {
            pintarBotao(!valor);
            showAlert('Não consegui gravar: ' + e.message);
        }
    });
    linha.appendChild(botao);
    return linha;
}

function linhaDeTexto(dados, chave) {
    const linha = linhaBase('dados-opcao');
    textoDoContador(linha, detalheDeOpcao(dados, chave));
    if (dados.descricao) linha.title = dados.descricao;
    return linha;
}

function textoDoContador(linha, detalhe) {
    const caixa = document.createElement('div');
    caixa.className = 'skills-texto';
    const texto = document.createElement('div');
    texto.className = 'skills-descricao dados-contador';
    texto.textContent = detalhe;
    caixa.appendChild(texto);
    linha.appendChild(caixa);
    return caixa;
}

function colunaDeOpcao(dados, qual, nome, chave) {
    const coluna = document.createElement('div');
    coluna.className = 'dados-coluna';
    coluna.dataset.qual = qual;
    const linha = chave ? linhaDeOpcao(dados, chave) : linhaDeTexto(dados, qual);
    const corpo = linha.querySelector('.skills-texto');
    if (corpo) {
        corpo.classList.add('dados-clicavel');
        corpo.title = 'Ver o texto';
        corpo.addEventListener('click', () => alternarVista(qual));
    }
    const editar = document.createElement('button');
    editar.type = 'button';
    editar.className = 'conectores-botao dados-editar-cartao';
    editar.textContent = 'Editar';
    editar.title = 'Editar o texto';
    editar.addEventListener('click', (e) => {
        e.stopPropagation();
        entrarEmEdicao(qual);
    });
    const liga = linha.querySelector('.settings-toggle');
    if (liga) linha.insertBefore(editar, liga);
    else linha.appendChild(editar);
    coluna.appendChild(linha);

    const clip = document.createElement('div');
    clip.className = 'dados-editor-clip';
    clip.id = 'dados-editor-' + qual;
    const interno = document.createElement('div');
    interno.className = 'dados-editor-inner';
    const vista = document.createElement('div');
    vista.className = 'dados-md';
    vista.addEventListener('click', (e) => {
        const cabeca = e.target.closest('.md-area');
        if (!cabeca) return;
        const bloco = cabeca.closest('.md-bloco');
        if (bloco) bloco.classList.toggle('aberto');
    });
    interno.appendChild(vista);
    const caixa = document.createElement('div');
    caixa.className = 'dados-editor-caixa';
    const area = document.createElement('textarea');
    area.className = 'dados-editor';
    area.spellcheck = false;
    area.setAttribute('autocomplete', 'off');
    area.setAttribute('autocapitalize', 'off');
    area.setAttribute('aria-label', nome);
    const acoes = document.createElement('div');
    acoes.className = 'dados-editor-acoes';
    const dica = document.createElement('span');
    dica.className = 'dados-editor-dica';
    dica.textContent = qual === 'glossario'
        ? "Área: '## NOME'. Em cada uma: '### TERMO n: nome - dd/mm/aaaa', com identificador:, arquivo:, aliases:, descricao: e detalhe:."
        : "Área: '## NOME'. Preferência: '### TÍTULO - dd/mm/aaaa' e os tópicos por baixo.";
    const cancelar = document.createElement('button');
    cancelar.type = 'button';
    cancelar.className = 'conectores-botao';
    cancelar.textContent = 'Cancelar';
    cancelar.addEventListener('click', () => sairDeEdicao());
    const salvar = document.createElement('button');
    salvar.type = 'button';
    salvar.className = 'conectores-botao';
    salvar.textContent = 'Guardar';
    salvar.addEventListener('click', () => salvarEditor(qual));
    acoes.append(dica, cancelar, salvar);
    caixa.append(area, acoes);
    interno.appendChild(caixa);
    clip.appendChild(interno);
    coluna.appendChild(clip);
    return coluna;
}

function nomeDeAreaDaLinha(linha) {
    const grupo = linha.match(/^####\s+(.*?\S)\s*####\s*$/) || linha.match(/^##(?!#)\s+(.*\S)\s*$/);
    return grupo ? (grupo[1] || grupo[2]).toUpperCase() : '';
}

function separarData(cabeca) {
    const achado = cabeca.match(/^(.*?)\s+-\s+(\d{2}\/\d{2}\/\d{4})\s*$/);
    if (!achado) return { titulo: cabeca.trim(), data: '' };
    return { titulo: achado[1].trim(), data: achado[2] };
}

function htmlDePreferencias(texto) {
    const partes = [];
    let temItem = false;
    let areaAberta = false;
    let topicos = [];
    const fecharItem = () => {
        if (!temItem) return;
        if (topicos.length) {
            partes.push('<ul class="md-topicos">');
            for (const topico of topicos) partes.push('<li>' + escapeHtml(topico) + '</li>');
            partes.push('</ul>');
        }
        partes.push('</div>');
        temItem = false;
        topicos = [];
    };
    for (const bruta of (texto || '').split('\n')) {
        const linha = bruta.replace(/\r/g, '');
        const nomeArea = nomeDeAreaDaLinha(linha);
        if (nomeArea) {
            fecharItem();
            if (areaAberta) partes.push('</div></div></div>');
            partes.push('<div class="md-bloco"><div class="md-area">' + escapeHtml(nomeArea)
                + '</div><div class="md-corpo-clip"><div class="md-corpo">');
            areaAberta = true;
            continue;
        }
        if (!areaAberta) continue;
        const cabeca = linha.match(/^###\s+(.*\S)\s*$/);
        if (cabeca) {
            fecharItem();
            const partesDaCabeca = separarData(cabeca[1]);
            partes.push('<div class="md-item"><div class="md-titulo"><span>' + escapeHtml(partesDaCabeca.titulo) + '</span>');
            if (partesDaCabeca.data) partes.push('<span class="md-data">' + escapeHtml(partesDaCabeca.data) + '</span>');
            partes.push('</div>');
            temItem = true;
            topicos = [];
            continue;
        }
        if (!temItem) continue;
        const conteudo = linha.trim();
        if (!conteudo) continue;
        const topico = conteudo.match(/^[-*•]\s+(.*)$/);
        topicos.push(topico ? topico[1] : conteudo);
    }
    fecharItem();
    if (areaAberta) partes.push('</div></div></div>');
    return partes.join('');
}

const CAMPOS_DO_TERMO = ['identificador', 'arquivo', 'aliases', 'descricao'];

function htmlDoGlossario(texto) {
    const partes = [];
    let areaAberta = false;
    let termoAberto = false;
    let campos = [];
    const fecharTermo = () => {
        if (!termoAberto) return;
        const valor = (nome) => {
            const achado = campos.find((c) => c.nome === nome);
            return achado ? achado.valor : '';
        };
        for (const nome of CAMPOS_DO_TERMO) {
            const v = valor(nome);
            if (!v) continue;
            const mono = (nome === 'identificador' || nome === 'arquivo') ? ' md-mono' : '';
            partes.push('<div class="md-campo"><span class="md-campo-nome">' + nome
                + '</span><span class="md-campo-valor' + mono + '">' + escapeHtml(v) + '</span></div>');
        }
        partes.push('</div>');
        termoAberto = false;
        campos = [];
    };
    for (const bruta of (texto || '').split('\n')) {
        const linha = bruta.replace(/\r/g, '');
        const nomeArea = nomeDeAreaDaLinha(linha);
        if (nomeArea) {
            fecharTermo();
            if (areaAberta) partes.push('</div></div></div>');
            partes.push('<div class="md-bloco"><div class="md-area">' + escapeHtml(nomeArea)
                + '</div><div class="md-corpo-clip"><div class="md-corpo">');
            areaAberta = true;
            continue;
        }
        if (!areaAberta) continue;
        const achado = linha.match(/^(?:###\s*)?termo\s*(\d*)\s*:\s*(.*)$/i);
        if (achado) {
            fecharTermo();
            const partesDaCabeca = separarData(achado[2]);
            const nome = achado[1] ? `${achado[1]} - ${partesDaCabeca.titulo}` : partesDaCabeca.titulo;
            partes.push('<div class="md-termo"><div class="md-termo-cabeca"><span class="md-termo-nome">' + escapeHtml(nome) + '</span>');
            if (partesDaCabeca.data) partes.push('<span class="md-data">' + escapeHtml(partesDaCabeca.data) + '</span>');
            partes.push('</div>');
            termoAberto = true;
            campos = [];
            continue;
        }
        if (!termoAberto) continue;
        const campo = linha.match(/^([A-Za-z_]+)\s*:\s*(.*)$/);
        if (campo) {
            campos.push({ nome: campo[1].toLowerCase(), valor: campo[2].trim() });
            continue;
        }
        const resto = linha.trim();
        if (!resto) continue;
        if (campos.length) campos[campos.length - 1].valor = (campos[campos.length - 1].valor + ' ' + resto).trim();
    }
    fecharTermo();
    if (areaAberta) partes.push('</div></div></div>');
    return partes.join('');
}

function colunasDeMemoria() {
    return Array.from(document.querySelectorAll('[data-settings-panel="memorias"] .dados-coluna'));
}

function ajustarAlturaDoEditor() {
    const modal = document.getElementById('settings-modal-content');
    const limite = (modal ? modal.getBoundingClientRect().bottom : window.innerHeight) - 12;
    const colunas = colunasDeMemoria();
    const painel = document.querySelector('[data-settings-panel="memorias"]');
    if (_editando) {
        colunas.filter((coluna) => coluna.classList.contains('editando')).forEach((coluna) => {
            if (coluna.offsetParent === null) return;
            const clip = coluna.querySelector('.dados-editor-clip');
            const area = clip && clip.querySelector('textarea');
            const acoes = clip && clip.querySelector('.dados-editor-acoes');
            if (!clip || !area) return;
            const topo = clip.getBoundingClientRect().top + 10;
            const abaixo = 8 + (acoes ? acoes.getBoundingClientRect().height : 32) + 10 + 10;
            area.style.height = Math.max(240, Math.floor(limite - topo - abaixo)) + 'px';
        });
        return;
    }
    if (!painel) return;
    const padraoDoPainel = parseFloat(getComputedStyle(painel).paddingBottom) || 0;
    const fundo = painel.getBoundingClientRect().bottom;
    colunas.forEach((coluna) => {
        if (!coluna.classList.contains('aberta')) return;
        const clip = coluna.querySelector('.dados-editor-clip');
        const vista = clip && clip.querySelector('.dados-md');
        if (!vista || vista.offsetParent === null) return;
        const padraoDaColuna = parseFloat(getComputedStyle(coluna).paddingBottom) || 0;
        const altura = Math.max(240, Math.floor(fundo - padraoDoPainel - padraoDaColuna - vista.getBoundingClientRect().top));
        vista.style.height = altura + 'px';
        vista.style.maxHeight = 'none';
    });
}

function clipDe(qual) {
    return document.getElementById('dados-editor-' + qual);
}

function estaAberta(qual) {
    const clip = clipDe(qual);
    return !!(clip && clip.classList.contains('aberto'));
}

function fecharVista(qual) {
    const clip = clipDe(qual);
    if (!clip) return;
    clip.classList.remove('aberto');
    const coluna = clip.closest('.dados-coluna');
    if (coluna) coluna.classList.remove('aberta');
}

async function abrirVista(qual) {
    if (_editando) return;
    const clip = clipDe(qual);
    if (!clip) return;
    const coluna = clip.closest('.dados-coluna');
    if (coluna) coluna.classList.add('aberta');
    clip.classList.add('aberto');
    const vista = clip.querySelector('.dados-md');
    const pintarTexto = (texto) => {
        if (!vista) return;
        vista.classList.remove('carregando');
        if (vista.__textoAtual === texto) {
            ajustarAlturaDoEditor();
            return;
        }
        const html = qual === 'glossario' ? htmlDoGlossario(texto) : htmlDePreferencias(texto);
        vista.innerHTML = html;
        vista.__textoAtual = texto;
        _vistas.set(qual, { texto, html });
        ajustarAlturaDoEditor();
    };
    const guardado = textoDoCache(qual);
    if (vista) {
        if (guardado !== null) {
            const emCache = _vistas.get(qual);
            if (vista.__textoAtual === guardado) {
                vista.classList.remove('carregando');
                ajustarAlturaDoEditor();
            } else if (emCache && emCache.texto === guardado) {
                vista.classList.remove('carregando');
                vista.innerHTML = emCache.html;
                vista.__textoAtual = guardado;
                ajustarAlturaDoEditor();
            } else {
                pintarTexto(guardado);
            }
        } else {
            vista.classList.add('carregando');
            vista.textContent = 'A carregar...';
        }
    }
    try {
        const resp = await fetch('/api/memorias/texto?qual=' + encodeURIComponent(qual));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (!estaAberta(qual) || _editando) return;
        const texto = r.texto || '';
        if (guardado !== null && texto === guardado) return;
        guardarTextoNoCache(qual, texto);
        pintarTexto(texto);
    } catch (e) {
        if (guardado !== null) return;
        showAlert('Não consegui ler: ' + e.message);
        fecharVista(qual);
    }
}

function alternarVista(qual) {
    if (_editando) return;
    if (estaAberta(qual)) {
        fecharVista(qual);
        return;
    }
    abrirVista(qual);
}

async function entrarEmEdicao(qual) {
    if (_editando) {
        if (_editando === qual) return;
        sairDeEdicao();
    }
    const coluna = colunasDeMemoria().find((c) => c.dataset.qual === qual);
    if (!coluna) return;
    _editando = qual;
    const clip = coluna.querySelector('.dados-editor-clip');
    const area = clip && clip.querySelector('textarea');
    coluna.classList.add('editando', 'aberta');
    if (clip) clip.classList.add('aberto');
    const guardado = textoDoCache(qual);
    if (area && guardado !== null) area.value = guardado;
    if (area && guardado !== null) {
        ajustarAlturaDoEditor();
        area.focus();
        area.setSelectionRange(0, 0);
        area.scrollTop = 0;
    }
    try {
        const resp = await fetch('/api/memorias/texto?qual=' + encodeURIComponent(qual));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        const texto = r.texto || '';
        const anterior = textoDoCache(qual);
        if (guardado !== null && texto === anterior) return;
        guardarTextoNoCache(qual, texto);
        if (_editando && area && (guardado === null || area.value === guardado)) area.value = texto;
    } catch (e) {
        if (guardado === null) showAlert('Não consegui ler: ' + e.message);
    }
    if (!_editando) return;
    ajustarAlturaDoEditor();
    if (area) {
        area.focus();
        area.setSelectionRange(0, 0);
        area.scrollTop = 0;
    }
}

function sairDeEdicao(verQual) {
    if (!_editando) return;
    _editando = null;
    colunasDeMemoria().forEach((coluna) => {
        coluna.classList.remove('editando');
        const clip = coluna.querySelector('.dados-editor-clip');
        if (!clip) return;
        const area = clip.querySelector('textarea');
        if (area) setTimeout(() => { if (!coluna.classList.contains('editando')) area.value = ''; }, 320);
    });
    if (verQual) abrirVista(verQual);
    carregarMemorias(true);
}

export function fecharVistaDeMemorias() {
    if (_editando) {
        _editando = null;
        colunasDeMemoria().forEach((coluna) => coluna.classList.remove('editando'));
    }
    fecharEdicaoDaNota();
    ajustarAlturaDoEditor();
}

window.addEventListener('resize', ajustarAlturaDoEditor);

async function salvarEditor(qual) {
    const clip = document.getElementById('dados-editor-' + qual);
    const area = clip && clip.querySelector('textarea');
    if (!area) return;
    try {
        const resp = await fetch('/api/memorias/texto', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ qual, texto: area.value }),
        });
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
        guardarTextoNoCache(qual, area.value);
        sairDeEdicao(qual);
    } catch (e) {
        showAlert('Não consegui gravar: ' + e.message);
    }
}

const ABAS_DE_MEMORIA = ['preferencias_projeto', 'glossario', 'conhecimento'];
const VISTAS_DE_MEMORIA = ['preferencias_projeto', 'glossario', 'conhecimento', 'global'];
let _preferenciasNoGlobal = false;

function abaAtivaDeMemorias() {
    const ativa = document.querySelector('[data-memorias-aba].ativa');
    return ativa ? ativa.dataset.memoriasAba : ABAS_DE_MEMORIA[0];
}

function vistaDaAba(aba) {
    if (aba === 'preferencias_projeto' && _preferenciasNoGlobal) return 'global';
    return aba;
}

function qualDaAba(aba) {
    const vista = vistaDaAba(aba);
    if (vista === 'preferencias_projeto') return 'preferencias_projeto';
    if (vista === 'glossario') return 'glossario';
    if (vista === 'global') return 'preferencias';
    return '';
}

function abrirCartaoDaAba(aba) {
    if (aba === 'conhecimento') {
        abrirConhecimento();
        return;
    }
    const qual = qualDaAba(aba);
    if (!qual) return;
    if (_editando) {
        ajustarAlturaDoEditor();
        return;
    }
    if (estaAberta(qual)) ajustarAlturaDoEditor();
    else abrirVista(qual);
}

function pintar(dados) {
    _assinatura = JSON.stringify(dados);
    _ultimo = dados;
    const globais = document.getElementById('memorias-globais');
    const prefProjeto = document.getElementById('memorias-pref-projeto');
    const glossario = document.getElementById('memorias-glossario');
    if (!globais || !prefProjeto || !glossario) return;
    [globais, prefProjeto, glossario].forEach((alvo) => { alvo.innerHTML = ''; });
    if (!dados || !dados.ok) {
        [globais, prefProjeto, glossario].forEach((alvo) => {
            const vazio = document.createElement('div');
            vazio.className = 'dados-vazio';
            vazio.textContent = 'Não consegui ler as memórias.';
            alvo.appendChild(vazio);
        });
        return;
    }
    pintarConhecimento(dados.projeto ? dados.projeto.conhecimento : null);
    if (dados.global && dados.global.preferencias) {
        globais.appendChild(colunaDeOpcao(dados.global.preferencias, 'preferencias', 'Preferências globais', 'usar_preferencias'));
    }
    if (dados.projeto && dados.projeto.preferencias) {
        prefProjeto.appendChild(colunaDeOpcao(dados.projeto.preferencias, 'preferencias_projeto', 'Preferências do projeto', null));
    }
    if (dados.projeto && dados.projeto.glossario) {
        glossario.appendChild(colunaDeOpcao(dados.projeto.glossario, 'glossario', 'Glossário de termos', 'usar_glossario'));
    }
    abrirCartaoDaAba(abaAtivaDeMemorias());
}

function mostrarSubabasDePreferencias(mostrar) {
    const grupo = document.getElementById('memorias-abas-global');
    if (grupo) grupo.classList.toggle('hidden', !mostrar);
    document.querySelectorAll('[data-memorias-subaba]').forEach((botao) => {
        const global = botao.dataset.memoriasSubaba === 'global';
        botao.classList.toggle('ativa', global === _preferenciasNoGlobal);
    });
}

export function mostrarAbaDeMemorias(alvo) {
    let escolhida = ABAS_DE_MEMORIA.includes(alvo) ? alvo : ABAS_DE_MEMORIA[0];
    if (alvo === 'global') {
        _preferenciasNoGlobal = true;
        escolhida = 'preferencias_projeto';
    }
    document.querySelectorAll('[data-memorias-aba]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.memoriasAba === escolhida);
    });
    mostrarSubabasDePreferencias(escolhida === 'preferencias_projeto');
    const vistas = VISTAS_DE_MEMORIA.map((nome) => document.getElementById('memorias-vista-' + nome));
    trocarVista(vistas, document.getElementById('memorias-vista-' + vistaDaAba(escolhida)));
    abrirCartaoDaAba(escolhida);
}

export function abrirAbaDeMemorias() {
    abrirCartaoDaAba(abaAtivaDeMemorias());
}

document.querySelectorAll('[data-memorias-aba]').forEach((botao) => {
    botao.addEventListener('click', () => {
        if (botao.dataset.memoriasAba === 'preferencias_projeto') _preferenciasNoGlobal = false;
        mostrarAbaDeMemorias(botao.dataset.memoriasAba);
    });
});
document.querySelectorAll('[data-memorias-subaba]').forEach((botao) => {
    botao.addEventListener('click', () => {
        _preferenciasNoGlobal = botao.dataset.memoriasSubaba === 'global';
        mostrarAbaDeMemorias('preferencias_projeto');
    });
});

function painelVisivel() {
    const painel = document.querySelector('[data-settings-panel="memorias"]');
    if (!painel || painel.classList.contains('hidden')) return false;
    const caixa = painel.getBoundingClientRect();
    return caixa.width > 0 && caixa.height > 0;
}

function vigiarMemorias() {
    if (_vigia) return;
    _vigia = setInterval(() => {
        if (!painelVisivel()) {
            clearInterval(_vigia);
            _vigia = null;
            return;
        }
        if (ocupado()) return;
        carregarMemorias();
    }, 2000);
}

window.addEventListener('focus', () => {
    if (painelVisivel() && !ocupado()) carregarMemorias();
});

document.addEventListener('visibilitychange', () => {
    if (!document.hidden && painelVisivel() && !ocupado()) carregarMemorias();
});

export async function carregarMemorias(forcar = false) {
    vigiarMemorias();
    if (_pedidoEmVoo && !forcar) return;
    _pedidoEmVoo = true;
    if (!ocupado() && !forcar && _ultimo && JSON.stringify(_ultimo) !== _assinatura) pintar(_ultimo);
    try {
        const resp = await fetch('/api/memorias');
        const dados = await resp.json();
        _ultimo = dados;
        if (ocupado()) return;
        const assinatura = JSON.stringify(dados);
        if (!forcar && assinatura === _assinatura) return;
        pintar(dados);
    } catch (e) {
        if (!_assinatura && !_ultimo) pintar(null);
    } finally {
        _pedidoEmVoo = false;
    }
}

export function precarregarMemorias() {
    return fetch('/api/memorias')
        .then((resp) => resp.json())
        .then((dados) => { _ultimo = dados; });
}

export async function precarregarTextosDeMemorias() {
    const quais = ['preferencias', 'preferencias_projeto', 'glossario'];
    await Promise.all(quais.map(async (qual) => {
        try {
            const resp = await fetch('/api/memorias/texto?qual=' + encodeURIComponent(qual));
            const r = await resp.json();
            if (!resp.ok || !r.ok) return;
            const texto = r.texto || '';
            if (textoDoCache(qual) !== texto) guardarTextoNoCache(qual, texto);
        } catch (e) {
            return;
        }
    }));
}
