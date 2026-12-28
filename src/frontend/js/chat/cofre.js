import * as dom from './dom.js';
import { esconderIconTooltip, iconTooltip, mostrarIconTooltip, showAlert, showConfirm } from './ui.js';
import { copiarTexto } from './clipboard.js';
import { SVG_OLHO, SVG_OLHO_RISCADO, svgDoLapis, svgDaLixeira, svgDoSalvar, svgDoMais } from './icones.js';
import { tornarAbasArrastaveis } from '../editor/arrastar_abas.js';

const ORDEM = ['identidade', 'bancaria', 'pagamento', 'email', 'senha', 'api', 'site', 'servidor'];
const ID_DA_DICA = 'cofre-info-';

let categorias = {};
let entradas = [];
let documentos = [];
let revelar = localStorage.getItem('axio-cofre-revelar') === '1';
let novaSeq = 0;

const EXTENSOES_DE_DOCUMENTO = '.pdf,.png,.jpg,.jpeg,.webp,.gif,.bmp,.tif,.tiff';

function _fechado() {
    return { aberto: false, editando: false, valores: {}, titulo: '' };
}

let _cache = null;
let _desenhado = '';

function _assinaturaAtual() {
    return JSON.stringify([revelar, categorias, entradas, documentos]);
}

function _sincronizarCache() {
    const assinatura = _assinaturaAtual();
    _cache = { assinatura, revelar, categorias, entradas, documentos };
    _desenhado = assinatura;
}

export async function carregarCofre(opcoes = {}) {
    if (!dom.cofreCorpo) return;
    const anterior = opcoes.preservar ? _estadoDoDom() : new Map();
    if (opcoes.recolher) anterior.set(opcoes.recolher, _fechado());
    if (!opcoes.forcar && _cache && _cache.revelar === revelar) {
        const temCartaoAberto = [..._estadoDoDom().values()].some((estado) => estado.aberto || estado.editando);
        if (_cache.assinatura !== _desenhado || (!opcoes.preservar && temCartaoAberto)) {
            categorias = _cache.categorias;
            entradas = _cache.entradas;
            documentos = _cache.documentos;
            _renderizar(anterior);
            _desenhado = _cache.assinatura;
        }
    }
    if (!(await _buscarDoServidor())) return;
    await _buscarDocumentos();
    const assinatura = _assinaturaAtual();
    const mudou = assinatura !== _desenhado;
    _cache = { assinatura, revelar, categorias, entradas, documentos };
    if (!mudou) return;
    _renderizar(anterior);
    _desenhado = assinatura;
}

export function precarregarCofre() {
    return Promise.all([
        fetch('/api/cofre' + (revelar ? '?revelar=1' : '')).then((resp) => resp.json()),
        fetch('/api/cofre/documentos').then((resp) => resp.json()),
    ]).then(([dados, docs]) => {
        if (!dados || !dados.ok) return;
        const cats = dados.categorias || {};
        const ents = dados.entradas || [];
        const dcs = docs && docs.ok ? (docs.documentos || []) : [];
        const assinatura = JSON.stringify([revelar, cats, ents, dcs]);
        _cache = { assinatura, revelar, categorias: cats, entradas: ents, documentos: dcs };
    }).catch(() => {});
}

async function _buscarDoServidor() {
    try {
        const resp = await fetch('/api/cofre' + (revelar ? '?revelar=1' : ''));
        const dados = await resp.json();
        if (!dados.ok) {
            showAlert('Nao consegui ler o cofre: ' + (dados.error || 'resposta invalida'));
            return false;
        }
        categorias = dados.categorias || {};
        entradas = dados.entradas || [];
        return true;
    } catch (erro) {
        showAlert('Servidor indisponivel para ler o cofre: ' + erro.message);
        return false;
    }
}

function _renderizar(anterior) {
    const corpo = dom.cofreCorpo;
    if (!corpo) return;
    const fragmento = document.createDocumentFragment();
    for (const chave of ORDEM) {
        const meta = categorias[chave];
        if (meta) fragmento.appendChild(_secao(chave, meta, anterior));
    }
    corpo.textContent = '';
    corpo.appendChild(fragmento);
    _ajustarAlturas(corpo);
}

function _secao(chave, meta, anterior) {
    const secao = document.createElement('section');
    secao.className = 'cofre-secao';
    secao.dataset.categoria = chave;

    const titulo = document.createElement('div');
    titulo.className = 'cofre-secao-titulo';
    const esquerda = document.createElement('div');
    esquerda.className = 'cofre-secao-esquerda';
    const rotulo = document.createElement('span');
    rotulo.textContent = meta.rotulo || chave;
    esquerda.appendChild(rotulo);

    const daCategoria = entradas.filter((entrada) => entrada.categoria === chave);

    if (meta.dica) esquerda.appendChild(_botaoDaDica(chave));

    titulo.append(esquerda);
    secao.appendChild(titulo);

    if (meta.dica) secao.appendChild(_textoDaDica(chave, meta.dica));
    if (!daCategoria.length) {
        const vazio = document.createElement('div');
        vazio.className = 'cofre-vazio';
        vazio.textContent = 'nada guardado';
        secao.appendChild(vazio);
    }
    for (const entrada of daCategoria) {
        secao.appendChild(_cartao(entrada, chave, anterior.get(entrada.id) || _fechado()));
    }
    secao.appendChild(_botaoCriar(chave));
    tornarAbasArrastaveis(secao, (ordem) => reordenarEntradas(chave, ordem), {
        seletor: '.cofre-entrada',
        excluir: 'input, textarea, .cofre-campo, .cofre-acoes',
        eixo: 'y',
        ancora: '.cofre-nova-linha'
    });
    return secao;
}

function reordenarEntradas(categoria, ordem) {
    const ids = ordem.filter((chave) => !String(chave).startsWith('nova-'));
    const daCategoria = entradas.filter((entrada) => entrada.categoria === categoria);
    const porId = new Map(daCategoria.map((entrada) => [entrada.id, entrada]));
    const novas = ids.map((id) => porId.get(id)).filter(Boolean);
    daCategoria.forEach((entrada) => {
        if (!novas.includes(entrada)) novas.push(entrada);
    });
    if (novas.length < 2) return;
    let i = 0;
    entradas = entradas.map((entrada) => (entrada.categoria === categoria ? novas[i++] : entrada));
    _sincronizarCache();
    const lista = novas.map((entrada) => entrada.id).filter(Boolean);
    fetch('/api/cofre/ordem', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ categoria, ids: lista }),
    }).then((resp) => resp.json()).then((dados) => {
        if (!dados || !dados.ok) {
            showAlert('Nao guardei a nova ordem: ' + ((dados && dados.error) || 'o servidor nao confirmou'));
        }
    }).catch((erro) => showAlert('Erro ao guardar a ordem do cofre: ' + erro.message));
}

function _botaoDaDica(chave) {
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = 'cofre-info';
    botao.dataset.acao = 'dica';
    botao.dataset.dica = chave;
    botao.title = 'Sobre esta seccao';
    botao.textContent = 'i';
    return botao;
}

function _textoDaDica(chave, dica) {
    const bloco = document.createElement('div');
    bloco.className = 'settings-info-text';
    bloco.id = ID_DA_DICA + chave;
    const dentro = document.createElement('div');
    dentro.className = 'settings-info-text-inner';
    dentro.textContent = dica;
    bloco.appendChild(dentro);
    return bloco;
}

function _botaoCriar(chave) {
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = 'cofre-nova-linha';
    botao.dataset.categoria = chave;
    const mais = document.createElement('span');
    mais.className = 'cofre-nova-mais';
    mais.innerHTML = svgDoMais();
    const texto = document.createElement('span');
    texto.textContent = 'Criar nova entrada';
    botao.append(mais, texto);
    return botao;
}

const CAMPOS_LONGOS = new Set(['notas']);

function _campoLongo(nome) {
    return CAMPOS_LONGOS.has(nome);
}

function _ajustarAltura(campo) {
    if (!campo || campo.tagName !== 'TEXTAREA') return;
    campo.style.height = 'auto';
    campo.style.height = Math.max(22, campo.scrollHeight) + 'px';
}

function _ajustarAlturas(raiz) {
    if (!raiz) return;
    const campos = [...raiz.querySelectorAll('textarea[data-campo]')];
    if (!campos.length) return;
    campos.forEach((campo) => { campo.style.height = 'auto'; });
    const alturas = campos.map((campo) => Math.max(22, campo.scrollHeight));
    campos.forEach((campo, indice) => { campo.style.height = alturas[indice] + 'px'; });
}

async function _buscarDocumentos() {
    try {
        const resp = await fetch('/api/cofre/documentos');
        const dados = await resp.json();
        documentos = dados && dados.ok ? (dados.documentos || []) : [];
    } catch (erro) {
        documentos = [];
    }
}

function _tamanhoLegivel(bytes) {
    const numero = Number(bytes) || 0;
    if (numero < 1024) return numero + ' B';
    if (numero < 1024 * 1024) return Math.round(numero / 1024) + ' KB';
    return (numero / (1024 * 1024)).toFixed(1) + ' MB';
}

function _lerComoBase64(arquivo) {
    return new Promise((resolver, falhar) => {
        const leitor = new FileReader();
        leitor.onload = () => resolver(String(leitor.result || ''));
        leitor.onerror = () => falhar(leitor.error || new Error('nao consegui ler o ficheiro'));
        leitor.readAsDataURL(arquivo);
    });
}

async function _enviarDocumentos(arquivos) {
    for (const arquivo of arquivos) {
        let conteudo = '';
        try {
            conteudo = await _lerComoBase64(arquivo);
        } catch (erro) {
            showAlert('Nao consegui ler ' + arquivo.name + ': ' + erro.message);
            continue;
        }
        try {
            const resp = await fetch('/api/cofre/documentos', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ nome: arquivo.name, conteudo }),
            });
            const dados = await resp.json();
            if (!resp.ok || !dados.ok) {
                showAlert('Nao guardei ' + arquivo.name + ': ' + (dados.error || 'resposta invalida'));
            }
        } catch (erro) {
            showAlert('Erro ao guardar ' + arquivo.name + ': ' + erro.message);
        }
    }
    await _buscarDocumentos();
    _pintarDocumentos();
    _sincronizarCache();
}

function _apagarDocumento(nome) {
    showConfirm('Remover o documento "' + nome + '" do cofre?', 'Remover', async () => {
        try {
            const resp = await fetch('/api/cofre/documentos/' + encodeURIComponent(nome), { method: 'DELETE' });
            const dados = await resp.json().catch(() => ({}));
            if (!resp.ok || !dados.ok) {
                showAlert('Nao removi ' + nome + ': ' + (dados.error || 'o servidor nao confirmou a remocao'));
                return;
            }
        } catch (erro) {
            showAlert('Erro ao remover o documento: ' + erro.message);
            return;
        }
        await _buscarDocumentos();
        _pintarDocumentos();
        _sincronizarCache();
        if (documentos.some((item) => item.nome === nome)) {
            showAlert('O documento ' + nome + ' continua na pasta do cofre.');
        }
    });
}

function _pintarDocumentos(raiz) {
    const listas = (raiz || document).querySelectorAll('.cofre-documentos-lista');
    listas.forEach((lista) => {
        lista.textContent = '';
        if (!documentos.length) {
            const vazio = document.createElement('span');
            vazio.className = 'cofre-documentos-vazio';
            vazio.textContent = 'Nenhum documento anexado';
            lista.appendChild(vazio);
            return;
        }
        for (const item of documentos) {
            const linha = document.createElement('div');
            linha.className = 'cofre-documento';
            const nome = document.createElement('a');
            nome.className = 'cofre-documento-nome';
            nome.href = '/api/cofre/documentos/' + encodeURIComponent(item.nome);
            nome.target = '_blank';
            nome.rel = 'noopener';
            nome.textContent = item.nome;
            nome.title = _tamanhoLegivel(item.bytes) + ' · ' + (item.modificado || '') + ' · abrir';
            const tamanho = document.createElement('span');
            tamanho.className = 'cofre-documento-tamanho';
            tamanho.textContent = _tamanhoLegivel(item.bytes);
            const remover = document.createElement('button');
            remover.type = 'button';
            remover.className = 'cofre-acao cofre-apagar';
            remover.title = 'Remover';
            remover.setAttribute('aria-label', 'Remover');
            remover.innerHTML = svgDaLixeira();
            remover.addEventListener('click', () => _apagarDocumento(item.nome));
            linha.append(nome, tamanho, remover);
            lista.appendChild(linha);
        }
    });
}

function _blocoDeDocumentos() {
    const bloco = document.createElement('div');
    bloco.className = 'cofre-documentos';

    const cabeca = document.createElement('div');
    cabeca.className = 'cofre-documentos-cabeca';

    const alternar = document.createElement('button');
    alternar.type = 'button';
    alternar.className = 'cofre-documentos-alternar';
    alternar.dataset.acao = 'documentos';
    alternar.title = 'Passaporte, cartão de identidade, comprovativo de morada. Ficam guardados no cofre e eu abro-os antes de anexar, para confirmar que é o documento certo.';

    const sinal = document.createElement('span');
    sinal.className = 'cofre-documentos-sinal';
    sinal.innerHTML = svgDoMais();

    const titulo = document.createElement('span');
    titulo.className = 'cofre-documentos-titulo';
    titulo.textContent = 'Documentos';

    alternar.append(sinal, titulo);

    const seletor = document.createElement('input');
    seletor.type = 'file';
    seletor.accept = EXTENSOES_DE_DOCUMENTO;
    seletor.multiple = true;
    seletor.hidden = true;
    seletor.addEventListener('change', async () => {
        const arquivos = [...(seletor.files || [])];
        seletor.value = '';
        if (!arquivos.length) return;
        anexar.disabled = true;
        anexar.textContent = 'A enviar ' + arquivos.length + '...';
        try {
            await _enviarDocumentos(arquivos);
        } finally {
            anexar.disabled = false;
            anexar.textContent = 'Anexar';
        }
    });

    const anexar = document.createElement('button');
    anexar.type = 'button';
    anexar.className = 'cofre-documento-anexar';
    anexar.textContent = 'Anexar';
    anexar.title = 'Escolher documentos do computador (PDF, imagem)';
    anexar.addEventListener('click', () => seletor.click());

    cabeca.append(alternar, anexar, seletor);

    const lista = document.createElement('div');
    lista.className = 'cofre-documentos-lista';

    const corpo = document.createElement('div');
    corpo.className = 'cofre-documentos-corpo';
    const clip = document.createElement('div');
    clip.className = 'cofre-documentos-clip';
    clip.appendChild(lista);
    corpo.appendChild(clip);

    bloco.dataset.aberto = '0';
    bloco.append(cabeca, corpo);
    return bloco;
}

function _cartao(entrada, categoria, estado) {
    const meta = categorias[categoria] || {};
    const campos = entrada.campos || {};
    const extras = Object.keys(campos).filter((nome) => /^[a-z0-9_]{1,40}$/.test(nome));
    const todos = [...new Set([...(meta.campos || []), ...extras])];
    const nomes = todos.includes('notas')
        ? [...todos.filter((nome) => nome !== 'notas'), 'notas']
        : todos;

    const cartao = document.createElement('div');
    cartao.className = 'cofre-entrada';
    cartao.dataset.id = entrada.id || '';
    cartao.dataset.chave = entrada.id || 'nova-' + (++novaSeq);
    cartao.dataset.categoria = categoria;
    cartao.dataset.aberto = estado.aberto ? '1' : '0';
    cartao.dataset.editando = estado.editando ? '1' : '0';

    const cabecalho = document.createElement('div');
    cabecalho.className = 'cofre-cabecalho';

    const alternar = document.createElement('button');
    alternar.type = 'button';
    alternar.className = 'cofre-alternar';
    alternar.dataset.acao = 'alternar';
    const texto = document.createElement('span');
    texto.className = 'cofre-titulo-texto';
    texto.textContent = (entrada.titulo || '').trim() || 'nova entrada';
    alternar.appendChild(texto);

    const titulo = document.createElement('input');
    titulo.className = 'cofre-titulo';
    titulo.type = 'text';
    titulo.autocomplete = 'off';
    titulo.placeholder = 'nome da entrada';
    titulo.value = estado.titulo || entrada.titulo || '';

    const faltando = entrada.faltando || [];
    const falta = document.createElement('span');
    falta.className = 'cofre-falta';
    falta.textContent = faltando.length ? 'falta: ' + faltando.join(', ') : '';
    if (!faltando.length) falta.classList.add('hidden');

    const editar = document.createElement('button');
    editar.type = 'button';
    editar.className = 'cofre-acao';
    editar.dataset.acao = 'editar';
    editar.title = 'Editar';
    editar.setAttribute('aria-label', 'Editar');
    editar.innerHTML = svgDoLapis();

    const apagar = document.createElement('button');
    apagar.type = 'button';
    apagar.className = 'cofre-acao cofre-apagar';
    apagar.dataset.acao = 'apagar';
    apagar.title = 'Excluir';
    apagar.setAttribute('aria-label', 'Excluir');
    apagar.innerHTML = svgDaLixeira();

    const acoes = document.createElement('div');
    acoes.className = 'cofre-acoes';
    acoes.append(editar, apagar);

    cabecalho.append(alternar, titulo, falta, acoes);
    cartao.appendChild(cabecalho);

    const corpo = document.createElement('div');
    corpo.className = 'cofre-campos';
    const clip = document.createElement('div');
    clip.className = 'cofre-campos-clip';
    for (const nomeDoCampo of nomes) {
        const longo = _campoLongo(nomeDoCampo);
        const linha = document.createElement('label');
        linha.className = 'cofre-campo';
        const rotulo = document.createElement('span');
        rotulo.className = longo ? 'cofre-campo-nome cofre-campo-nome-alto' : 'cofre-campo-nome';
        rotulo.textContent = (meta.rotulos || {})[nomeDoCampo] || nomeDoCampo;
        const campo = document.createElement(longo ? 'textarea' : 'input');
        campo.className = longo ? 'settings-input cofre-texto' : 'settings-input';
        if (longo) campo.rows = 1;
        const sensivel = (meta.sensiveis || []).includes(nomeDoCampo);
        if (!longo) campo.type = sensivel && !revelar ? 'password' : 'text';
        campo.autocomplete = 'off';
        campo.dataset.campo = nomeDoCampo;
        if (sensivel) campo.dataset.sensivel = '1';
        if (longo) campo.addEventListener('input', () => _ajustarAltura(campo));
        const digitado = estado.valores[nomeDoCampo];
        const guardado = campos[nomeDoCampo];
        campo.value = estado.editando && digitado != null
            ? digitado
            : (guardado == null ? '' : String(guardado));
        linha.append(rotulo, campo);
        clip.appendChild(linha);
    }
    corpo.appendChild(clip);
    cartao.appendChild(corpo);
    if (categoria === 'identidade') {
        const bloco = _blocoDeDocumentos();
        cartao.appendChild(bloco);
        _pintarDocumentos(bloco);
    }
    _aplicarEstado(cartao);
    return cartao;
}

function _aplicarEstado(cartao) {
    const editando = cartao.dataset.editando === '1';
    const botao = cartao.querySelector('[data-acao="guardar"], [data-acao="editar"]');
    if (botao) {
        botao.dataset.acao = editando ? 'guardar' : 'editar';
        botao.title = editando ? 'Guardar' : 'Editar';
        botao.setAttribute('aria-label', botao.title);
        botao.innerHTML = editando ? svgDoSalvar() : svgDoLapis();
    }
    cartao.querySelectorAll('input, textarea').forEach((campo) => {
        if (campo.type === 'file') return;
        campo.readOnly = !editando;
        campo.classList.toggle('cofre-travado', !editando);
    });
}

function _estadoDoDom() {
    const mapa = new Map();
    const corpo = dom.cofreCorpo;
    if (!corpo) return mapa;
    corpo.querySelectorAll('.cofre-entrada').forEach((cartao) => {
        const id = cartao.dataset.id;
        if (!id) return;
        const valores = {};
        cartao.querySelectorAll('[data-campo]').forEach((campo) => {
            valores[campo.dataset.campo] = campo.value;
        });
        const campoTitulo = cartao.querySelector('.cofre-titulo');
        mapa.set(id, {
            aberto: cartao.dataset.aberto === '1',
            editando: cartao.dataset.editando === '1',
            valores,
            titulo: campoTitulo ? campoTitulo.value : '',
        });
    });
    return mapa;
}

export function ligarEventosCofre() {
    const corpo = dom.cofreCorpo;
    if (corpo) corpo.addEventListener('click', _aoClicar);
    if (corpo) corpo.addEventListener('mousedown', _aoPressionar);
    if (dom.btnCofreRevelar) dom.btnCofreRevelar.addEventListener('click', _alternarValores);
    _pintarOlhinho();
}

function _pintarOlhinho() {
    const botao = dom.btnCofreRevelar;
    if (!botao) return;
    botao.classList.toggle('on', revelar);
    botao.setAttribute('aria-pressed', revelar ? 'true' : 'false');
    botao.title = revelar ? 'Ocultar valores' : 'Mostrar valores';
    botao.innerHTML = revelar ? SVG_OLHO_RISCADO : SVG_OLHO;
}

async function _alternarValores() {
    revelar = !revelar;
    localStorage.setItem('axio-cofre-revelar', revelar ? '1' : '0');
    _pintarOlhinho();
    const corpo = dom.cofreCorpo;
    const anterior = _estadoDoDom();
    const antes = new Map(entradas.map((entrada) => [entrada.id, {
        campos: entrada.campos || {},
        titulo: entrada.titulo || '',
    }]));
    if (!(await _buscarDoServidor())) return;
    _pintarValores();
    if (!corpo) return;
    corpo.querySelectorAll('.cofre-entrada').forEach((cartao) => {
        const estava = anterior.get(cartao.dataset.id);
        if (!estava || !estava.editando) return;
        const antesDaEntrada = antes.get(cartao.dataset.id) || { campos: {}, titulo: '' };
        cartao.querySelectorAll('[data-campo]').forEach((campo) => {
            const nome = campo.dataset.campo;
            if (!(nome in estava.valores)) return;
            const antigo = antesDaEntrada.campos[nome] == null ? '' : String(antesDaEntrada.campos[nome]);
            if (estava.valores[nome] !== antigo) campo.value = estava.valores[nome];
        });
        const titulo = cartao.querySelector('.cofre-titulo');
        if (titulo && estava.titulo !== antesDaEntrada.titulo) titulo.value = estava.titulo;
        _ajustarAlturas(cartao);
    });
    corpo.querySelectorAll('input[data-sensivel="1"]').forEach((campo) => {
        campo.type = revelar ? 'text' : 'password';
    });
    _ajustarAlturas(corpo);
    _sincronizarCache();
}

function _pintarValores() {
    const corpo = dom.cofreCorpo;
    if (!corpo) return;
    const porId = new Map(entradas.map((entrada) => [entrada.id, entrada]));
    corpo.querySelectorAll('.cofre-entrada').forEach((cartao) => {
        const entrada = porId.get(cartao.dataset.id);
        if (entrada) _pintarValoresDoCartao(cartao, entrada.campos || {});
    });
}

function _pintarValoresDoCartao(cartao, campos) {
    cartao.querySelectorAll('[data-campo]').forEach((campo) => {
        const nome = campo.dataset.campo;
        if (campo.dataset.sensivel === '1' && campo.tagName === 'INPUT') campo.type = revelar ? 'text' : 'password';
        if (nome in campos) campo.value = campos[nome] == null ? '' : String(campos[nome]);
        _ajustarAltura(campo);
    });
}

function _refletirEntrada(cartao, entrada) {
    cartao.dataset.id = entrada.id || '';
    if (entrada.id) cartao.dataset.chave = entrada.id;
    _pintarValoresDoCartao(cartao, entrada.campos || {});
    const texto = cartao.querySelector('.cofre-titulo-texto');
    if (texto) texto.textContent = (entrada.titulo || '').trim() || 'nova entrada';
    const campoDoTitulo = cartao.querySelector('.cofre-titulo');
    if (campoDoTitulo) campoDoTitulo.value = entrada.titulo || '';
    const falta = cartao.querySelector('.cofre-falta');
    if (falta) {
        const faltando = entrada.faltando || [];
        falta.textContent = faltando.length ? 'falta: ' + faltando.join(', ') : '';
        falta.classList.toggle('hidden', !faltando.length);
    }
    _recolherCartao(cartao);
}

function _recolherCartao(cartao) {
    cartao.dataset.editando = '0';
    cartao.dataset.aberto = '0';
    _aplicarEstado(cartao);
}

let _timerDoCopiado = null;

function _copiarCampo(campo, ponto) {
    const valor = campo.value == null ? '' : String(campo.value);
    if (!valor) return;
    copiarTexto(valor);
    clearTimeout(_timerDoCopiado);
    _timerDoCopiado = setTimeout(() => {
        mostrarIconTooltip(campo, 'Copiado!', true, ponto);
        _timerDoCopiado = setTimeout(() => {
            if (iconTooltip.textContent === 'Copiado!') esconderIconTooltip();
        }, 900);
    }, 0);
}

function _aoPressionar(evento) {
    const linhaDoCampo = evento.target.closest('.cofre-campo');
    if (!linhaDoCampo) return;
    const cartao = linhaDoCampo.closest('.cofre-entrada');
    if (cartao && cartao.dataset.editando !== '1') evento.preventDefault();
}

function _aoClicar(evento) {
    const linhaDoCampo = evento.target.closest('.cofre-campo');
    if (linhaDoCampo) {
        const cartao = linhaDoCampo.closest('.cofre-entrada');
        if (cartao && cartao.dataset.editando !== '1') {
            const campo = evento.target.closest('[data-campo]') || linhaDoCampo.querySelector('[data-campo]');
            if (campo) _copiarCampo(campo, { x: evento.clientX, y: evento.clientY });
            return;
        }
    }
    const botao = evento.target.closest('button');
    if (!botao) return;
    if (botao.classList.contains('cofre-nova-linha')) {
        criarEntrada(botao.dataset.categoria);
        return;
    }
    if (botao.classList.contains('cofre-info')) {
        _alternarDica(botao);
        return;
    }
    if (botao.classList.contains('cofre-documentos-alternar')) {
        const bloco = botao.closest('.cofre-documentos');
        if (bloco) _alternarDocumentos(bloco);
        return;
    }
    const cartao = botao.closest('.cofre-entrada');
    if (!cartao) return;
    const acao = botao.dataset.acao;
    if (acao === 'alternar') {
        const abrir = cartao.dataset.aberto !== '1';
        if (abrir) _recolherOutros(cartao);
        cartao.dataset.aberto = abrir ? '1' : '0';
        if (abrir) _ajustarAlturas(cartao);
        return;
    }

    if (acao === 'editar') {
        _recolherOutros(cartao);
        cartao.dataset.editando = '1';
        cartao.dataset.aberto = '1';
        _aplicarEstado(cartao);
        _ajustarAlturas(cartao);
        const titulo = cartao.querySelector('.cofre-titulo');
        if (titulo) titulo.focus();
        return;
    }
    if (acao === 'guardar') guardarEntrada(cartao);
    if (acao === 'apagar') apagarEntrada(cartao);
}

function _recolherOutros(alvo) {
    const corpo = dom.cofreCorpo;
    if (!corpo) return;
    corpo.querySelectorAll('.cofre-entrada[data-aberto="1"], .cofre-documentos[data-aberto="1"]')
        .forEach((outro) => {
            if (outro !== alvo) outro.dataset.aberto = '0';
        });
}


function _alternarDica(botao) {
    const corpo = dom.cofreCorpo;
    const alvo = document.getElementById(ID_DA_DICA + botao.dataset.dica);
    if (!alvo || !corpo) return;
    const abrir = !alvo.classList.contains('open');
    corpo.querySelectorAll('.settings-info-text').forEach((bloco) => bloco.classList.remove('open'));
    corpo.querySelectorAll('.cofre-info').forEach((outro) => outro.classList.remove('active'));
    if (abrir) {
        alvo.classList.add('open');
        botao.classList.add('active');
    }
}

function _alternarDocumentos(bloco) {
    const abrir = bloco.dataset.aberto !== '1';
    if (abrir) _recolherOutros(bloco);
    bloco.dataset.aberto = abrir ? '1' : '0';
}

function criarEntrada(categoria) {
    const corpo = dom.cofreCorpo;
    if (!corpo) return;
    const secao = corpo.querySelector(`.cofre-secao[data-categoria="${categoria}"]`);
    if (!secao) return;
    const vazio = secao.querySelector('.cofre-vazio');
    if (vazio) vazio.remove();
    const cartao = _cartao({ id: '', titulo: '', campos: {} }, categoria, {
        aberto: true,
        editando: true,
        valores: {},
        titulo: '',
    });
    const criar = secao.querySelector('.cofre-nova-linha');
    if (criar) secao.insertBefore(cartao, criar);
    else secao.appendChild(cartao);
    _recolherOutros(cartao);
    _ajustarAlturas(cartao);
    const titulo = cartao.querySelector('.cofre-titulo');
    if (titulo) titulo.focus();
}

async function guardarEntrada(cartao) {
    const campos = {};
    cartao.querySelectorAll('[data-campo]').forEach((campo) => {
        campos[campo.dataset.campo] = campo.value;
    });
    const titulo = cartao.querySelector('.cofre-titulo');
    const corpo = {
        id: cartao.dataset.id || '',
        titulo: titulo ? titulo.value.trim() : '',
        categoria: cartao.dataset.categoria || '',
        campos,
    };
    try {
        const resp = await fetch('/api/cofre', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(corpo),
        });
        const dados = await resp.json();
        if (!resp.ok || !dados.ok) {
            showAlert('Nao guardei: ' + (dados.error || 'resposta invalida'));
            return;
        }
        if (await _buscarDoServidor()) {
            const entrada = entradas.find((item) => item.id === ((dados.entrada || {}).id || ''));
            if (entrada) _refletirEntrada(cartao, entrada);
            else _recolherCartao(cartao);
        } else {
            _recolherCartao(cartao);
        }
        _sincronizarCache();
    } catch (erro) {
        showAlert('Erro ao guardar no cofre: ' + erro.message);
    }
}

function apagarEntrada(cartao) {
    const id = cartao.dataset.id;
    if (!id) {
        cartao.remove();
        return;
    }
    const campo = cartao.querySelector('.cofre-titulo');
    const nome = ((campo && (campo.value || campo.textContent)) || '').trim();
    showConfirm('Excluir "' + (nome || 'este cartao') + '" do cofre?', 'Excluir', async () => {
        try {
            const resp = await fetch('/api/cofre/' + encodeURIComponent(id), { method: 'DELETE' });
            const dados = await resp.json().catch(() => ({}));
            if (!resp.ok || !dados.ok) {
                showAlert('Nao exclui: ' + (dados.error || 'o servidor nao confirmou'));
                return;
            }
            await carregarCofre({ preservar: true });
        } catch (erro) {
            showAlert('Erro ao excluir do cofre: ' + erro.message);
        }
    });
}
