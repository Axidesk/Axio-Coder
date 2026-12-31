import { showAlert } from './ui.js';
import { linhaDeOpcao } from './memorias.js';
import { lerDoCache, pedirEmCache } from './precarga.js';
import { escapeHtml } from './escape.js';

const ENDERECO = '/api/memorias/conhecimento';

let _expandido = false;
let _notaAberta = null;
let _editandoNota = false;
let _notas = null;
let _texto = '';
let _assinatura = '';
let _quando = 0;
let _pedido = null;
let _listaDom = null;
let _listaAssinatura = '';
const _textosDasNotas = new Map();
const CHAVE_INDICE_DAS_NOTAS = 'axio-notas-em-cache';

const DATAS_NO_FIM = [
    /\s*[\(\[]\s*(?:medido|feito|visto|verificado|entregue|atualizado|obs\.?)?\s*\d{1,2}[-/]\d{1,2}(?:[-/]\d{2,4})?(?:\s+\d{1,2}[-:h]\d{2})?\s*[\)\]]\s*$/i,
    /\s*[\(\[]\s*[^)\]]*\b\d{4}[-/]\d{1,2}(?:[-/]\d{1,2})?\b[^)\]]*[\)\]]\s*$/,
    /\s*[\(\[]\s*[^)\]]*\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b[^)\]]*[\)\]]\s*$/,
    /\s*[\(\[]\s*\d{4}[-/]\d{1,2}\s*[\)\]]\s*$/,
    /\s*[-–—,]\s*(?:medido\s+|feito\s+|em\s+)?\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b.*$/,
];

function tituloSemData(nome) {
    let texto = String(nome || '');
    for (let volta = 0; volta < 3; volta++) {
        const antes = texto;
        for (const padrao of DATAS_NO_FIM) texto = texto.replace(padrao, '');
        if (texto === antes) break;
    }
    const limpo = texto.trim();
    return limpo || String(nome || '');
}

function textoDaNotaDoCache(titulo) {
    if (_textosDasNotas.has(titulo)) return _textosDasNotas.get(titulo);
    try {
        const guardado = localStorage.getItem('axio-nota:' + titulo);
        if (guardado !== null) {
            _textosDasNotas.set(titulo, guardado);
            return guardado;
        }
    } catch (e) {
        return null;
    }
    return null;
}

function guardarTextoDaNota(titulo, texto) {
    _textosDasNotas.set(titulo, texto);
    try {
        localStorage.setItem('axio-nota:' + titulo, texto);
        let indice = [];
        try {
            indice = JSON.parse(localStorage.getItem(CHAVE_INDICE_DAS_NOTAS) || '[]') || [];
        } catch (e) {
            indice = [];
        }
        indice = indice.filter((t) => t !== titulo);
        indice.push(titulo);
        while (indice.length > 40) {
            const velho = indice.shift();
            localStorage.removeItem('axio-nota:' + velho);
            _textosDasNotas.delete(velho);
        }
        localStorage.setItem(CHAVE_INDICE_DAS_NOTAS, JSON.stringify(indice));
    } catch (e) {
        return;
    }
}

export function conhecimentoOcupado() {
    return _editandoNota;
}

export function precarregarConhecimento() {
    return pedirEmCache(ENDERECO).catch(() => null);
}

export function fecharEdicaoDaNota() {
    if (!_editandoNota) return;
    _editandoNota = false;
    mostrarNota();
}

function fecharConhecimento() {
    if (!_expandido) return;
    _expandido = false;
    _notaAberta = null;
    _editandoNota = false;
    marcarAberta(null);
    const clip = document.getElementById('dados-conhecimento-clip');
    if (clip) clip.classList.remove('aberto');
    const cartao = document.querySelector('.dados-cartao-conhecimento');
    if (cartao) cartao.classList.remove('aberta');
    const corpo = corpoDoConhecimento();
    if (corpo) corpo.style.height = '';
}

export function abrirConhecimento() {
    const cartao = document.querySelector('.dados-cartao-conhecimento');
    const clip = document.getElementById('dados-conhecimento-clip');
    if (!cartao || !clip) return;
    _expandido = true;
    cartao.classList.add('aberta');
    clip.classList.add('aberto');
    carregarNotas();
    ajustarAlturaDaLista();
}

function listaDeNotas() {
    return document.querySelector('#dados-conhecimento-clip .dados-notas');
}

function corpoDoConhecimento() {
    return document.querySelector('#dados-conhecimento-clip .dados-conhecimento-corpo');
}

function limiteDaJanela() {
    const modal = document.getElementById('settings-modal-content');
    return (modal ? modal.getBoundingClientRect().bottom : window.innerHeight) - 12;
}

function ajustarAlturaDaLista() {
    if (!_expandido) return;
    const corpo = corpoDoConhecimento();
    if (!corpo || corpo.offsetParent === null) return;
    const painel = document.querySelector('[data-settings-panel="memorias"]');
    if (!painel) return;
    const padraoDoPainel = parseFloat(getComputedStyle(painel).paddingBottom) || 0;
    const cartao = corpo.closest('.dados-cartao');
    const padraoDoCartao = cartao ? parseFloat(getComputedStyle(cartao).paddingBottom) || 0 : 0;
    const fundo = painel.getBoundingClientRect().bottom;
    const topo = corpo.getBoundingClientRect().top;
    corpo.style.height = Math.max(200, Math.floor(fundo - padraoDoPainel - padraoDoCartao - topo - 2)) + 'px';
}

function ajustarAlturaDoEditorDaNota() {
    if (!_expandido || !_editandoNota) return;
    const area = document.querySelector('#dados-conhecimento-clip .dados-nota-editor');
    if (!area) return;
    const acoes = area.parentElement.querySelector('.dados-editor-acoes');
    const topo = area.getBoundingClientRect().top;
    const abaixo = 8 + (acoes ? acoes.getBoundingClientRect().height : 32) + 12;
    area.style.height = Math.max(240, Math.floor(limiteDaJanela() - topo - abaixo)) + 'px';
}

window.addEventListener('resize', () => {
    ajustarAlturaDaLista();
    ajustarAlturaDoEditorDaNota();
});

export function pintarConhecimento(bloco) {
    _expandido = false;
    _editandoNota = false;
    const alvo = document.getElementById('dados-conhecimento');
    if (!alvo) return;
    alvo.innerHTML = '';
    if (!bloco) return;
    const cartao = document.createElement('div');
    cartao.className = 'dados-cartao dados-cartao-conhecimento';
    const linha = linhaDeOpcao(bloco, 'usar_conhecimento');
    const caixa = linha.querySelector('.skills-texto');
    if (caixa) {
        caixa.classList.add('dados-clicavel');
        caixa.title = 'Ver as notas do conhecimento';
        caixa.addEventListener('click', () => alternar());
    }
    const editar = document.createElement('button');
    editar.type = 'button';
    editar.className = 'conectores-botao dados-editar-cartao';
    editar.textContent = 'Editar';
    editar.title = 'Editar a nota selecionada';
    editar.addEventListener('click', async (e) => {
        e.stopPropagation();
        if (_editandoNota) return;
        if (!_notaAberta) {
            if (!_notas) await carregarNotas();
            const primeira = (_notas || [])[0];
            if (!primeira) {
                showAlert('Nenhuma nota para editar.');
                return;
            }
            await abrirNota(primeira.titulo);
            if (!_notaAberta) return;
        }
        entrarEmEdicaoDaNota();
    });
    const liga = linha.querySelector('.settings-toggle');
    if (liga) linha.insertBefore(editar, liga);
    else linha.appendChild(editar);
    cartao.appendChild(linha);
    const clip = document.createElement('div');
    clip.className = 'dados-editor-clip';
    clip.id = 'dados-conhecimento-clip';
    const interno = document.createElement('div');
    interno.className = 'dados-editor-inner';
    const corpo = document.createElement('div');
    corpo.className = 'dados-conhecimento-corpo';
    interno.appendChild(corpo);
    clip.appendChild(interno);
    cartao.appendChild(clip);
    alvo.appendChild(cartao);
    abrirConhecimento();
}

function alternar() {
    if (_editandoNota) return;
    if (_expandido) {
        fecharConhecimento();
        return;
    }
    _notaAberta = null;
    abrirConhecimento();
}

async function carregarNotas(forcar = false) {
    const corpo = document.querySelector('#dados-conhecimento-clip .dados-conhecimento-corpo');
    if (!corpo) return;
    if (!_notas) {
        const guardadas = lerDoCache(ENDERECO);
        if (guardadas && guardadas.ok) {
            _notas = guardadas.notas || [];
            _assinatura = JSON.stringify(_notas);
        }
    }
    if (_notas) {
        if (!listaDeNotas()) desenhar(corpo);
    } else {
        corpo.innerHTML = '';
        const aviso = document.createElement('div');
        aviso.className = 'dados-vazio';
        aviso.textContent = 'A carregar...';
        corpo.appendChild(aviso);
    }
    if (_pedido) return _pedido;
    if (!forcar && _notas && Date.now() - _quando < 1500) return;
    _pedido = (async () => {
        try {
            const resp = await fetch(ENDERECO, { cache: 'no-store' });
            const r = await resp.json();
            if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
            _quando = Date.now();
            const assinatura = JSON.stringify(r.notas || []);
            if (_notas && assinatura === _assinatura) return;
            _assinatura = assinatura;
            _notas = r.notas || [];
            if (!_expandido) return;
            const antes = listaDeNotas();
            const rolado = antes ? antes.scrollTop : 0;
            const alvo = document.querySelector('#dados-conhecimento-clip .dados-conhecimento-corpo');
            if (!alvo) return;
            desenhar(alvo);
            const depois = listaDeNotas();
            if (depois) depois.scrollTop = rolado;
        } catch (e) {
            if (_notas) return;
            showAlert('Não consegui ler as notas: ' + e.message);
            const alvo = document.querySelector('#dados-conhecimento-clip .dados-conhecimento-corpo');
            if (alvo) alvo.innerHTML = '';
        } finally {
            _pedido = null;
        }
    })();
    return _pedido;
}

function desenhar(corpo) {
    corpo.innerHTML = '';
    if (!_notas || !_notas.length) {
        _listaDom = null;
        _listaAssinatura = '';
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Nenhuma nota ainda. Eu escrevo aqui o que aprendo do projeto.';
        corpo.appendChild(vazio);
        ajustarAlturaDaLista();
        return;
    }
    if (!_listaDom || _listaAssinatura !== _assinatura) {
        _listaDom = montarListaDeNotas(_notas);
        _listaAssinatura = _assinatura;
    }
    corpo.appendChild(_listaDom);
    ajustarAlturaDaLista();
    if (_notaAberta) {
        if (caixaDe(_notaAberta)) abrirNota(_notaAberta);
        else _notaAberta = null;
    }
}

function montarListaDeNotas(notas) {
    const lista = document.createElement('div');
    lista.className = 'dados-notas';
    lista.innerHTML = notas.map((nota) => {
        const titulo = escapeHtml(String(nota.titulo || ''));
        const visivel = escapeHtml(tituloSemData(nota.titulo));
        const meta = escapeHtml(String(nota.data || '')) + ' · ' + String(nota.kb).replace('.', ',') + ' KB';
        return '<div class="dados-nota-caixa" data-titulo="' + titulo + '">'
            + '<div class="dados-nota">'
            + '<div class="dados-nota-nome">' + visivel + '</div>'
            + '<div class="dados-nota-meta">' + meta + '</div>'
            + '</div></div>';
    }).join('');
    lista.addEventListener('click', (e) => {
        const caixa = e.target.closest('.dados-nota-caixa');
        if (!caixa) return;
        const titulo = caixa.dataset.titulo;
        if (_editandoNota) return;
        if (e.target.closest('.dados-nota-corpo')) return;
        if (_notaAberta === titulo) fecharNota();
        else abrirNota(titulo);
    });
    return lista;
}

function caixaDe(titulo) {
    if (!titulo) return null;
    return Array.from(document.querySelectorAll('#dados-conhecimento-clip .dados-nota-caixa'))
        .find((c) => c.dataset.titulo === titulo) || null;
}

function corpoDaCaixa(caixa) {
    let corpo = caixa.querySelector('.dados-nota-corpo');
    if (corpo) return corpo;
    const clip = document.createElement('div');
    clip.className = 'dados-nota-clip';
    const interno = document.createElement('div');
    interno.className = 'dados-nota-inner';
    corpo = document.createElement('div');
    corpo.className = 'dados-nota-corpo';
    interno.appendChild(corpo);
    clip.appendChild(interno);
    caixa.appendChild(clip);
    return corpo;
}

function marcarAberta(titulo) {
    document.querySelectorAll('#dados-conhecimento-clip .dados-nota-caixa').forEach((el) => {
        el.classList.toggle('aberta', el.dataset.titulo === titulo);
    });
}

function fecharNota() {
    _notaAberta = null;
    _editandoNota = false;
    marcarAberta(null);
}

async function abrirNota(titulo) {
    _notaAberta = titulo;
    _editandoNota = false;
    const caixa = caixaDe(titulo);
    if (!caixa) return;
    marcarAberta(titulo);
    const corpo = corpoDaCaixa(caixa);
    const guardado = textoDaNotaDoCache(titulo);
    if (guardado !== null) {
        _texto = guardado;
        mostrarNota();
    } else {
        corpo.innerHTML = '';
        const aviso = document.createElement('div');
        aviso.className = 'dados-vazio';
        aviso.textContent = 'A carregar...';
        corpo.appendChild(aviso);
    }
    ajustarAlturaDaLista();
    try {
        const resp = await fetch('/api/memorias/conhecimento/nota?titulo=' + encodeURIComponent(titulo));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (_notaAberta !== titulo || _editandoNota) return;
        const texto = r.texto || '';
        const anterior = textoDaNotaDoCache(titulo);
        if (guardado !== null && texto === anterior) return;
        guardarTextoDaNota(titulo, texto);
        _texto = texto;
        mostrarNota();
    } catch (e) {
        if (guardado !== null) return;
        showAlert('Não consegui ler a nota: ' + e.message);
        fecharNota();
    }
}

function mostrarNota() {
    const caixa = caixaDe(_notaAberta);
    if (!caixa) return;
    const corpo = corpoDaCaixa(caixa);
    corpo.innerHTML = '';
    const texto = document.createElement('div');
    texto.className = 'dados-nota-texto';
    if (_texto.trim()) {
        texto.textContent = _texto;
    } else {
        texto.textContent = '(nota vazia)';
        texto.classList.add('vazia');
    }
    corpo.appendChild(texto);
    ajustarAlturaDaLista();
}

function entrarEmEdicaoDaNota() {
    const caixa = caixaDe(_notaAberta);
    if (!caixa) return;
    _editandoNota = true;
    const corpo = corpoDaCaixa(caixa);
    corpo.innerHTML = '';
    const area = document.createElement('textarea');
    area.className = 'dados-editor dados-nota-editor';
    area.spellcheck = false;
    area.setAttribute('autocomplete', 'off');
    area.setAttribute('aria-label', _notaAberta);
    area.value = _texto;
    const acoes = document.createElement('div');
    acoes.className = 'dados-editor-acoes';
    const dica = document.createElement('span');
    dica.className = 'dados-editor-dica';
    dica.textContent = 'Guardar atualiza a nota e volta a indexá-la na memória.';
    const cancelar = document.createElement('button');
    cancelar.type = 'button';
    cancelar.className = 'conectores-botao';
    cancelar.textContent = 'Cancelar';
    cancelar.addEventListener('click', (e) => {
        e.stopPropagation();
        _editandoNota = false;
        mostrarNota();
    });
    const salvar = document.createElement('button');
    salvar.type = 'button';
    salvar.className = 'conectores-botao';
    salvar.textContent = 'Guardar';
    salvar.addEventListener('click', (e) => {
        e.stopPropagation();
        salvarNota(area);
    });
    acoes.append(dica, cancelar, salvar);
    corpo.append(area, acoes);
    ajustarAlturaDaLista();
    ajustarAlturaDoEditorDaNota();
    area.focus();
    area.setSelectionRange(0, 0);
    area.scrollTop = 0;
}

async function salvarNota(area) {
    const titulo = _notaAberta;
    if (!titulo) return;
    try {
        const resp = await fetch('/api/memorias/conhecimento/nota', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ titulo, texto: area.value }),
        });
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
        _texto = area.value;
        guardarTextoDaNota(titulo, _texto);
        _editandoNota = false;
        await carregarNotas(true);
    } catch (e) {
        showAlert('Não consegui gravar: ' + e.message);
    }
}
