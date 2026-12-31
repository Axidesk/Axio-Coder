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

export function conhecimentoOcupado() {
    return _expandido || _editandoNota;
}

export function precarregarConhecimento() {
    return pedirEmCache(ENDERECO).catch(() => null);
}

export function fecharConhecimento() {
    if (!_expandido) return;
    _expandido = false;
    _notaAberta = null;
    _editandoNota = false;
    marcarAberta(null);
    const clip = document.getElementById('dados-conhecimento-clip');
    if (clip) clip.classList.remove('aberto');
    const lista = listaDeNotas();
    if (lista) lista.style.maxHeight = '';
}

function listaDeNotas() {
    return document.querySelector('#dados-conhecimento-clip .dados-notas');
}

function limiteDaJanela() {
    const modal = document.getElementById('settings-modal-content');
    return (modal ? modal.getBoundingClientRect().bottom : window.innerHeight) - 12;
}

function ajustarAlturaDaLista() {
    if (!_expandido) return;
    const lista = listaDeNotas();
    if (!lista) return;
    if (!_notaAberta) {
        lista.style.maxHeight = '';
        return;
    }
    const topo = lista.getBoundingClientRect().top;
    lista.style.maxHeight = Math.max(240, Math.floor(limiteDaJanela() - topo - 10)) + 'px';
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
    _notaAberta = null;
    _editandoNota = false;
    const alvo = document.getElementById('dados-conhecimento');
    if (!alvo) return;
    alvo.innerHTML = '';
    if (!bloco) return;
    const cartao = document.createElement('div');
    cartao.className = 'dados-cartao dados-cartao-conhecimento';
    const linha = linhaDeOpcao(bloco, 'usar_conhecimento', 'Conhecimento');
    const caixa = linha.querySelector('.skills-texto');
    if (caixa) {
        caixa.classList.add('dados-clicavel');
        caixa.title = 'Ver as notas do conhecimento';
        caixa.addEventListener('click', () => alternar());
    }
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
}

async function alternar() {
    if (_editandoNota) return;
    if (_expandido) {
        fecharConhecimento();
        return;
    }
    _expandido = true;
    _notaAberta = null;
    const clip = document.getElementById('dados-conhecimento-clip');
    if (clip) clip.classList.add('aberto');
    await carregarNotas();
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
        return;
    }
    if (!_listaDom || _listaAssinatura !== _assinatura) {
        _listaDom = montarListaDeNotas(_notas);
        _listaAssinatura = _assinatura;
    }
    corpo.appendChild(_listaDom);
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
        const meta = escapeHtml(String(nota.data || '')) + ' · ' + String(nota.kb).replace('.', ',') + ' KB';
        return '<div class="dados-nota-caixa" data-titulo="' + titulo + '">'
            + '<div class="dados-nota">'
            + '<div class="dados-nota-nome">' + titulo + '</div>'
            + '<div class="dados-nota-meta">' + meta + '</div>'
            + '<button type="button" class="conectores-botao dados-nota-editar" title="Editar o texto da nota">Editar</button>'
            + '</div></div>';
    }).join('');
    lista.addEventListener('click', (e) => {
        const caixa = e.target.closest('.dados-nota-caixa');
        if (!caixa) return;
        const titulo = caixa.dataset.titulo;
        if (e.target.closest('.dados-nota-editar')) {
            if (_notaAberta === titulo) entrarEmEdicaoDaNota();
            return;
        }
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
    const lista = listaDeNotas();
    if (lista) lista.style.maxHeight = '';
}

async function abrirNota(titulo) {
    _notaAberta = titulo;
    _editandoNota = false;
    const caixa = caixaDe(titulo);
    if (!caixa) return;
    marcarAberta(titulo);
    const corpo = corpoDaCaixa(caixa);
    corpo.innerHTML = '';
    const aviso = document.createElement('div');
    aviso.className = 'dados-vazio';
    aviso.textContent = 'A carregar...';
    corpo.appendChild(aviso);
    ajustarAlturaDaLista();
    try {
        const resp = await fetch('/api/memorias/conhecimento/nota?titulo=' + encodeURIComponent(titulo));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (_notaAberta !== titulo) return;
        _texto = r.texto || '';
    } catch (e) {
        showAlert('Não consegui ler a nota: ' + e.message);
        fecharNota();
        return;
    }
    mostrarNota();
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
        _editandoNota = false;
        await carregarNotas(true);
    } catch (e) {
        showAlert('Não consegui gravar: ' + e.message);
    }
}
