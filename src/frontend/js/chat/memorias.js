import { showAlert } from './ui.js';
import { contar } from './texto.js';
import { trocarVista } from './troca_suave.js';
import { linhaBase, textoSemCaixa } from './uso_dados.js';
import { pintarConhecimento, conhecimentoOcupado, fecharConhecimento } from './uso_dados_conhecimento.js';

let _assinatura = '';
let _ultimo = null;
let _vigia = null;
let _aberto = null;
let _editando = false;
let _pedidoEmVoo = false;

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
    return !!(_aberto || _editando || conhecimentoOcupado());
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

export function linhaDeOpcao(dados, chave, nome) {
    const linha = linhaBase('dados-opcao');
    const detalhe = detalheDeOpcao(dados, chave);
    textoSemCaixa(linha, nome, detalhe);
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

function linhaDeTexto(dados, chave, nome) {
    const linha = linhaBase('dados-opcao');
    textoSemCaixa(linha, nome, detalheDeOpcao(dados, chave));
    if (dados.descricao) linha.title = dados.descricao;
    return linha;
}

function colunaDeOpcao(dados, qual, nome, chave) {
    const coluna = document.createElement('div');
    coluna.className = 'dados-coluna';
    coluna.dataset.qual = qual;
    const linha = chave ? linhaDeOpcao(dados, chave, nome) : linhaDeTexto(dados, qual, nome);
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

function blocoDeArea(nome) {
    const bloco = document.createElement('div');
    bloco.className = 'md-bloco';
    const cabeca = document.createElement('div');
    cabeca.className = 'md-area';
    cabeca.textContent = nome;
    const recorte = document.createElement('div');
    recorte.className = 'md-corpo-clip';
    const corpo = document.createElement('div');
    corpo.className = 'md-corpo';
    recorte.appendChild(corpo);
    bloco.append(cabeca, recorte);
    cabeca.addEventListener('click', () => bloco.classList.toggle('aberto'));
    return { bloco, corpo };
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

function dataDaCabeca(destino, data) {
    if (!data) return;
    const marca = document.createElement('span');
    marca.className = 'md-data';
    marca.textContent = data;
    destino.appendChild(marca);
}

function renderizarPreferencias(texto, vista) {
    let area = null;
    let item = null;
    const fecharItem = () => {
        if (!item) return;
        if (item.topicos.length) {
            const lista = document.createElement('ul');
            lista.className = 'md-topicos';
            for (const textoDoTopico of item.topicos) {
                const li = document.createElement('li');
                li.textContent = textoDoTopico;
                lista.appendChild(li);
            }
            item.el.appendChild(lista);
        }
        item = null;
    };
    for (const bruta of (texto || '').split('\n')) {
        const linha = bruta.replace(/\r/g, '');
        const nomeArea = nomeDeAreaDaLinha(linha);
        if (nomeArea) {
            fecharItem();
            area = blocoDeArea(nomeArea);
            vista.appendChild(area.bloco);
            continue;
        }
        if (!area) continue;
        const cabeca = linha.match(/^###\s+(.*\S)\s*$/);
        if (cabeca) {
            fecharItem();
            const partes = separarData(cabeca[1]);
            item = { topicos: [], el: document.createElement('div') };
            item.el.className = 'md-item';
            const titulo = document.createElement('div');
            titulo.className = 'md-titulo';
            const nome = document.createElement('span');
            nome.textContent = partes.titulo;
            titulo.appendChild(nome);
            dataDaCabeca(titulo, partes.data);
            item.el.appendChild(titulo);
            area.corpo.appendChild(item.el);
            continue;
        }
        if (!item) continue;
        const conteudo = linha.trim();
        if (!conteudo) continue;
        const topico = conteudo.match(/^[-*\u2022]\s+(.*)$/);
        item.topicos.push(topico ? topico[1] : conteudo);
    }
    fecharItem();
}

const CAMPOS_DO_TERMO = ['identificador', 'arquivo', 'aliases', 'descricao'];

function renderizarGlossario(texto, vista) {
    let area = null;
    let termo = null;
    let campos = [];
    const fecharTermo = () => {
        if (termo) {
            const valor = (nome) => {
                const achado = campos.find((c) => c.nome === nome);
                return achado ? achado.valor : '';
            };
            CAMPOS_DO_TERMO.forEach((nome) => {
                const v = valor(nome);
                if (!v) return;
                const fila = document.createElement('div');
                fila.className = 'md-campo';
                const rot = document.createElement('span');
                rot.className = 'md-campo-nome';
                rot.textContent = nome;
                const val = document.createElement('span');
                val.className = 'md-campo-valor' + (nome === 'identificador' || nome === 'arquivo' ? ' md-mono' : '');
                val.textContent = v;
                fila.append(rot, val);
                termo.appendChild(fila);
            });
        }
        termo = null;
        campos = [];
    };
    for (const bruta of (texto || '').split('\n')) {
        const linha = bruta.replace(/\r/g, '');
        const nomeArea = nomeDeAreaDaLinha(linha);
        if (nomeArea) {
            fecharTermo();
            area = blocoDeArea(nomeArea);
            vista.appendChild(area.bloco);
            continue;
        }
        if (!area) continue;
        const achado = linha.match(/^(?:###\s*)?termo\s*(\d*)\s*:\s*(.*)$/i);
        if (achado) {
            fecharTermo();
            const partes = separarData(achado[2]);
            termo = document.createElement('div');
            termo.className = 'md-termo';
            const cabeca = document.createElement('div');
            cabeca.className = 'md-termo-cabeca';
            const nome = document.createElement('span');
            nome.className = 'md-termo-nome';
            nome.textContent = achado[1] ? `${achado[1]} - ${partes.titulo}` : partes.titulo;
            cabeca.appendChild(nome);
            dataDaCabeca(cabeca, partes.data);
            termo.appendChild(cabeca);
            area.corpo.appendChild(termo);
            continue;
        }
        if (!termo) continue;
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
}

function colunasDeMemoria() {
    return Array.from(document.querySelectorAll('[data-settings-panel="memorias"] .dados-coluna'));
}

function ajustarAlturaDoEditor() {
    const modal = document.getElementById('settings-modal-content');
    const limite = (modal ? modal.getBoundingClientRect().bottom : window.innerHeight) - 12;
    if (_editando) {
        colunasDeMemoria().filter((coluna) => coluna.classList.contains('editando')).forEach((coluna) => {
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
    if (!_aberto) return;
    const clip = document.getElementById('dados-editor-' + _aberto);
    if (!clip) return;
    const vista = clip.querySelector('.dados-md');
    if (vista) vista.style.maxHeight = Math.max(240, Math.floor(limite - clip.getBoundingClientRect().top - 10 - 10)) + 'px';
}

async function abrirVista(qual) {
    if (_editando) return;
    if (_aberto && _aberto !== qual) fecharAberto(false);
    if (_aberto === qual) return;
    const clip = document.getElementById('dados-editor-' + qual);
    if (!clip) return;
    _aberto = qual;
    const coluna = clip.closest('.dados-coluna');
    if (coluna) coluna.classList.add('aberta');
    clip.classList.add('aberto');
    const vista = clip.querySelector('.dados-md');
    if (vista) {
        vista.classList.add('carregando');
        vista.textContent = 'A carregar...';
    }
    try {
        const resp = await fetch('/api/memorias/texto?qual=' + encodeURIComponent(qual));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (_aberto !== qual || _editando) return;
        const texto = r.texto || '';
        if (vista) {
            vista.classList.remove('carregando');
            vista.innerHTML = '';
            if (qual === 'glossario') renderizarGlossario(texto, vista);
            else renderizarPreferencias(texto, vista);
        }
    } catch (e) {
        showAlert('Não consegui ler: ' + e.message);
        fecharAberto();
        return;
    }
    ajustarAlturaDoEditor();
}

function alternarVista(qual) {
    if (_editando) return;
    if (_aberto === qual) {
        fecharAberto();
        return;
    }
    abrirVista(qual);
}

async function entrarEmEdicao(qual) {
    if (_editando) return;
    const coluna = colunasDeMemoria().find((c) => c.dataset.qual === qual);
    if (!coluna) return;
    fecharAberto(false);
    _editando = true;
    const clip = coluna.querySelector('.dados-editor-clip');
    const area = clip && clip.querySelector('textarea');
    coluna.classList.add('editando', 'aberta');
    if (clip) clip.classList.add('aberto');
    try {
        const resp = await fetch('/api/memorias/texto?qual=' + encodeURIComponent(qual));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (area) area.value = r.texto || '';
    } catch (e) {
        showAlert('Não consegui ler: ' + e.message);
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
    _editando = false;
    colunasDeMemoria().forEach((coluna) => {
        coluna.classList.remove('editando', 'aberta');
        const clip = coluna.querySelector('.dados-editor-clip');
        if (!clip) return;
        clip.classList.remove('aberto');
        const area = clip.querySelector('textarea');
        if (area) setTimeout(() => { if (!clip.classList.contains('aberto')) area.value = ''; }, 320);
    });
    if (verQual && verQual !== 'preferencias_projeto') abrirVista(verQual);
    else carregarMemorias(true);
}

function fecharAberto(recarregar = true) {
    if (!_aberto) return;
    const qual = _aberto;
    _aberto = null;
    const clip = document.getElementById('dados-editor-' + qual);
    if (clip) {
        clip.classList.remove('aberto');
        const coluna = clip.closest('.dados-coluna');
        if (coluna) coluna.classList.remove('aberta');
    }
    if (recarregar) carregarMemorias(true);
}

export function fecharVistaDeMemorias() {
    if (_editando) {
        _editando = false;
        colunasDeMemoria().forEach((coluna) => {
            coluna.classList.remove('editando', 'aberta');
            const clip = coluna.querySelector('.dados-editor-clip');
            if (clip) clip.classList.remove('aberto');
        });
    }
    fecharConhecimento();
    fecharAberto(false);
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
        sairDeEdicao(qual);
    } catch (e) {
        showAlert('Não consegui gravar: ' + e.message);
    }
}

function pintar(dados) {
    _assinatura = JSON.stringify(dados);
    _ultimo = dados;
    const globais = document.getElementById('memorias-globais');
    const doProjeto = document.getElementById('memorias-do-projeto');
    if (!globais || !doProjeto) return;
    globais.innerHTML = '';
    doProjeto.innerHTML = '';
    if (!dados || !dados.ok) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Não consegui ler as memórias.';
        globais.appendChild(vazio);
        return;
    }
    pintarConhecimento(dados.projeto ? dados.projeto.conhecimento : null);
    if (dados.global && dados.global.preferencias) {
        globais.appendChild(colunaDeOpcao(dados.global.preferencias, 'preferencias', 'Preferências globais', 'usar_preferencias'));
    }
    if (dados.projeto && dados.projeto.preferencias) {
        doProjeto.appendChild(colunaDeOpcao(dados.projeto.preferencias, 'preferencias_projeto', 'Preferências do projeto', null));
    }
    if (dados.projeto && dados.projeto.glossario) {
        doProjeto.appendChild(colunaDeOpcao(dados.projeto.glossario, 'glossario', 'Glossário de termos', 'usar_glossario'));
    }
}

function mostrarAbaDeMemorias(alvo) {
    const escolhida = ['projeto', 'global'].includes(alvo) ? alvo : 'projeto';
    document.querySelectorAll('[data-memorias-aba]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.memoriasAba === escolhida);
    });
    if (escolhida !== 'global') {
        if (_editando) sairDeEdicao();
        if (_aberto) fecharAberto(false);
    } else {
        fecharConhecimento();
    }
    const vistas = ['projeto', 'global'].map((nome) => document.getElementById('memorias-vista-' + nome));
    trocarVista(vistas, document.getElementById('memorias-vista-' + escolhida));
}

document.querySelectorAll('[data-memorias-aba]').forEach((botao) => {
    botao.addEventListener('click', () => mostrarAbaDeMemorias(botao.dataset.memoriasAba));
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
