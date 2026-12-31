import { openClearContextPopup, showAlert, showConfirm } from './ui.js';
import { contar } from './texto.js';
import { svgDaLixeira } from './icones.js';
import { trocarVista } from './troca_suave.js';

const ICONE_DO_MODELO = {
    deepseek: '/icons/deepseek.png',
    gemini: '/icons/nano-banana.png',
};

let _assinatura = '';
let _ultimo = null;
let _vigia = null;
let _aberto = null;
let _editando = false;

function linhaBase(classe) {
    const linha = document.createElement('div');
    linha.className = 'dados-linha' + (classe ? ' ' + classe : '');
    return linha;
}

function textoSemCaixa(linha, nome, detalhe) {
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

function linhaDeOpcao(dados, chave, nome) {
    const linha = linhaBase('dados-opcao');
    const detalhe = chave === 'usar_preferencias'
        ? `${contar(dados.areas, 'área', 'áreas')} · ${formatarTokens(dados.tokens)}`
        : `${contar(dados.termos, 'termo', 'termos')} · ${formatarTokens(dados.tokens)}`;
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
            aplicarDados(await gravarOpcaoDeUsoDados(chave, valor));
        } catch (e) {
            pintarBotao(!valor);
            showAlert('Não consegui gravar: ' + e.message);
        }
    });
    linha.appendChild(botao);
    return linha;
}

function aplicarDados(dados) {
    _ultimo = dados;
    if (_aberto || _editando) return;
    pintar(dados);
}

function colunaDeOpcao(dados, chave, nome) {
    const qual = chave === 'usar_preferencias' ? 'preferencias' : 'glossario';
    const coluna = document.createElement('div');
    coluna.className = 'dados-coluna';
    coluna.dataset.qual = qual;
    const linha = linhaDeOpcao(dados, chave, nome);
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
    linha.insertBefore(editar, linha.lastElementChild);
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
    dica.textContent = qual === 'preferencias'
        ? "Área: '## NOME'. Preferência: '### TÍTULO - dd/mm/aaaa' e os tópicos por baixo."
        : "Área: '## NOME'. Em cada uma: '### TERMO n: nome - dd/mm/aaaa', com identificador:, arquivo:, aliases:, descricao: e detalhe:.";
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
        const topico = conteudo.match(/^[-*•]\s+(.*)$/);
        item.topicos.push(topico ? topico[1] : conteudo);
    }
    fecharItem();
}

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
            const descricao = valor('descricao');
            if (descricao) {
                const p = document.createElement('div');
                p.className = 'md-termo-desc';
                p.textContent = descricao;
                termo.appendChild(p);
            }
            const identificador = valor('identificador');
            if (identificador) {
                const p = document.createElement('div');
                p.className = 'md-termo-id';
                p.textContent = identificador;
                termo.appendChild(p);
            }
            const detalhe = valor('detalhe');
            if (detalhe) {
                const p = document.createElement('div');
                p.className = 'md-termo-detalhe';
                const rotulo = document.createElement('span');
                rotulo.className = 'md-termo-detalhe-rotulo';
                rotulo.textContent = 'detalhe';
                const txt = document.createElement('span');
                txt.textContent = detalhe;
                p.append(rotulo, txt);
                termo.appendChild(p);
            }
            ['aliases', 'arquivo'].forEach((nome) => {
                const v = valor(nome);
                if (!v) return;
                const fila = document.createElement('div');
                fila.className = 'md-campo';
                const rot = document.createElement('span');
                rot.className = 'md-campo-nome';
                rot.textContent = nome;
                const val = document.createElement('span');
                val.className = 'md-campo-valor';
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

function colunasGlobais() {
    return Array.from(document.querySelectorAll('#dados-globais .dados-coluna'));
}

function ajustarAlturaDoEditor() {
    const modal = document.getElementById('settings-modal-content');
    const limite = (modal ? modal.getBoundingClientRect().bottom : window.innerHeight) - 12;
    if (_editando) {
        colunasGlobais().filter((coluna) => coluna.classList.contains('editando')).forEach((coluna) => {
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
        const resp = await fetch('/api/uso_dados/texto?qual=' + encodeURIComponent(qual));
        const r = await resp.json();
        if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao ler');
        if (_aberto !== qual || _editando) return;
        const texto = r.texto || '';
        if (vista) {
            vista.classList.remove('carregando');
            vista.innerHTML = '';
            if (qual === 'preferencias') renderizarPreferencias(texto, vista);
            else renderizarGlossario(texto, vista);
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
    const coluna = colunasGlobais().find((c) => c.dataset.qual === qual);
    if (!coluna) return;
    fecharAberto(false);
    _editando = true;
    const clip = coluna.querySelector('.dados-editor-clip');
    const area = clip && clip.querySelector('textarea');
    coluna.classList.add('editando', 'aberta');
    if (clip) clip.classList.add('aberto');
    try {
        const resp = await fetch('/api/uso_dados/texto?qual=' + encodeURIComponent(qual));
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
    colunasGlobais().forEach((coluna) => {
        coluna.classList.remove('editando', 'aberta');
        const clip = coluna.querySelector('.dados-editor-clip');
        if (!clip) return;
        clip.classList.remove('aberto');
        const area = clip.querySelector('textarea');
        if (area) setTimeout(() => { if (!clip.classList.contains('aberto')) area.value = ''; }, 320);
    });
    if (verQual) abrirVista(verQual);
    else carregarUsoDados(true);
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
    if (recarregar) carregarUsoDados(true);
}

export function fecharVistaDeDados() {
    if (_editando) {
        _editando = false;
        colunasGlobais().forEach((coluna) => {
            coluna.classList.remove('editando', 'aberta');
            const clip = coluna.querySelector('.dados-editor-clip');
            if (clip) clip.classList.remove('aberto');
        });
    }
    fecharAberto(false);
}

window.addEventListener('resize', ajustarAlturaDoEditor);

async function salvarEditor(qual) {
    const clip = document.getElementById('dados-editor-' + qual);
    const area = clip && clip.querySelector('textarea');
    if (!area) return;
    try {
        const resp = await fetch('/api/uso_dados/texto', {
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
    if (!h.no_teto || resumidas <= 0) {
        alvo.textContent = contar(mensagens, 'mensagem', 'mensagens') + ' · ' + formatarTokens(h.tokens);
        if (h.no_teto) alvo.textContent += ' (no teto)';
        return;
    }
    const tokensRecentes = Number(h.tokens_recentes != null ? h.tokens_recentes : h.tokens) || 0;
    const tokensResumo = Number(h.tokens_resumo) || 0;
    const inteiras = document.createElement('span');
    inteiras.textContent = contar(mensagens, 'mensagem', 'mensagens');
    inteiras.title = formatarTokens(tokensRecentes);
    const antigas = document.createElement('span');
    antigas.textContent = tokensResumo > 0 ? resumidas + ' (resumo)' : '0 (resumo)';
    antigas.title = tokensResumo > 0 ? formatarTokens(tokensResumo) : 'sem resumo ainda';
    alvo.append(inteiras, document.createTextNode(' + '), antigas);
}

function linhaDoHistorico(hist) {
    const linha = linhaBase('dados-historico-linha');
    const caixa = document.createElement('div');
    caixa.className = 'skills-texto';
    const titulo = document.createElement('div');
    titulo.className = 'skills-nome';
    titulo.textContent = 'Histórico da conversa';
    clicavel(titulo, hist.caminho, hist.selecionar, hist.descricao);
    caixa.appendChild(titulo);
    linha.appendChild(caixa);
    const lixo = botaoLixeira('Apagar o histórico desta conversa');
    lixo.addEventListener('click', () => openClearContextPopup());
    linha.appendChild(lixo);
    return linha;
}

function cartaoDoHistorico(hist, modelos) {
    const cartao = document.createElement('div');
    cartao.className = 'dados-cartao';
    cartao.appendChild(linhaDoHistorico(hist));
    const lado = document.createElement('div');
    lado.className = 'dados-modelos';
    for (const m of (modelos || [])) lado.appendChild(linhaDoModelo(m, hist));
    cartao.appendChild(lado);
    return cartao;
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
    const contexto = document.getElementById('dados-contexto');
    const caches = document.getElementById('dados-caches');
    const globais = document.getElementById('dados-globais');
    if (!contexto || !caches) return;
    contexto.innerHTML = '';
    caches.innerHTML = '';
    if (globais) globais.innerHTML = '';
    if (!dados || !dados.ok) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Não consegui ler o uso de dados.';
        contexto.appendChild(vazio);
        return;
    }
    if (globais) {
        globais.appendChild(colunaDeOpcao(dados.preferencias, 'usar_preferencias', 'Preferências'));
        globais.appendChild(colunaDeOpcao(dados.glossario, 'usar_glossario', 'Glossário de termos'));
    }
    contexto.appendChild(cartaoDoHistorico(dados.historico, dados.modelos));
    for (const p of (dados.pastas || [])) {
        caches.appendChild(linhaDaPasta(p));
    }
}

function mostrarAbaDeDados(alvo) {
    const escolhida = ['projeto', 'global'].includes(alvo) ? alvo : 'projeto';
    document.querySelectorAll('[data-dados-aba]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.dadosAba === escolhida);
    });
    if (escolhida !== 'global') {
        if (_editando) sairDeEdicao();
        if (_aberto) fecharAberto(false);
    }
    const vistas = ['projeto', 'global'].map((nome) => document.getElementById('dados-vista-' + nome));
    trocarVista(vistas, document.getElementById('dados-vista-' + escolhida));
}

document.querySelectorAll('[data-dados-aba]').forEach((botao) => {
    botao.addEventListener('click', () => mostrarAbaDeDados(botao.dataset.dadosAba));
});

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
        if (campoEmEdicao() || _editando) return;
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
    if (!_aberto && !_editando && !forcar && _ultimo && JSON.stringify(_ultimo) !== _assinatura) pintar(_ultimo);
    try {
        const resp = await fetch('/api/uso_dados');
        const dados = await resp.json();
        _ultimo = dados;
        if (_aberto || _editando) return;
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
            _ultimo = dados;
        });
}
