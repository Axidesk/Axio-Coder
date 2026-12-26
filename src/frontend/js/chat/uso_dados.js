import { showAlert, showConfirm } from './ui.js';
import { contar } from './texto.js';
import { svgDaLixeira } from './icones.js';

let _assinatura = '';
let _vigia = null;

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

function clicavel(el, caminho, selecionar) {
    if (!el || !caminho) return;
    el.classList.add('dados-clicavel');
    el.title = 'Abrir no Windows: ' + caminho;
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

function formatarTokens(n) {
    const v = Number(n) || 0;
    if (v >= 1000) return (v / 1000).toFixed(1).replace('.', ',') + ' mil tokens';
    return v + ' tokens';
}

function linhaDeOpcao(dados, chave, nome) {
    const linha = linhaBase();
    const check = document.createElement('input');
    check.type = 'checkbox';
    check.className = 'dados-check';
    check.checked = !!dados.ligado;
    check.title = 'Incluir no prompt';
    linha.appendChild(check);
    const detalhe = chave === 'usar_preferencias'
        ? `${contar(dados.areas, 'área', 'áreas')} · ${formatarTokens(dados.tokens)}`
        : `${contar(dados.termos, 'termo', 'termos')} · ${formatarTokens(dados.tokens)}`;
    const detalheEl = textoSemCaixa(linha, nome, detalhe);
    clicavel(detalheEl, dados.caminho, dados.selecionar);
    if (detalheEl && dados.caminho) {
        detalheEl.title = 'Abrir no Windows: ' + dados.caminho
            + (chave === 'usar_preferencias'
                ? ' (conteudo global do Axio; ligar/desligar vale so nesta area)'
                : ' (glossario so desta area)');
    }
    check.addEventListener('change', async () => {
        const valor = check.checked;
        try {
            const resp = await fetch('/api/uso_dados/preferencia', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ chave, valor }),
            });
            const r = await resp.json();
            if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
            pintar(r);
        } catch (e) {
            check.checked = !valor;
            showAlert('Não consegui gravar: ' + e.message);
        }
    });
    return linha;
}

function linhaDoTeto(teto) {
    const linha = linhaBase();
    textoSemCaixa(linha, 'Teto do histórico no Gemini',
        'acima disto o antigo vira resumo');
    const campo = document.createElement('input');
    campo.type = 'number';
    campo.className = 'settings-input dados-teto';
    campo.min = String(teto.min);
    campo.max = String(teto.max);
    campo.step = '5000';
    campo.value = String(teto.tokens);
    campo.title = 'Tokens de histórico enviados ao Gemini';
    campo.addEventListener('change', async () => {
        const valor = Number(campo.value);
        try {
            const resp = await fetch('/api/uso_dados/preferencia', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ chave: 'teto_gemini', valor }),
            });
            const r = await resp.json();
            if (!resp.ok || !r.ok) throw new Error((r && r.erro) || 'falha ao gravar');
            pintar(r);
        } catch (e) {
            campo.value = String(teto.tokens);
            showAlert('Não consegui gravar: ' + e.message);
        }
    });
    linha.appendChild(campo);
    return linha;
}

function linhaDoHistorico(hist) {
    const linha = linhaBase();
    const noLimite = hist.limite && hist.mensagens >= hist.limite;
    const detalheHist = `${contar(hist.mensagens, 'mensagem', 'mensagens')}`
        + (noLimite ? ' (limite)' : '') + ` · ${formatarTokens(hist.tokens)}`;
    clicavel(textoSemCaixa(linha, 'Histórico da conversa', detalheHist),
        hist.caminho, hist.selecionar);
    const lixo = botaoLixeira('Apagar o histórico desta conversa');
    lixo.addEventListener('click', () => {
        showConfirm('Apagar o histórico desta conversa?', 'Apagar', async () => {
            try {
                const resp = await fetch('/api/clear_context', { method: 'POST' });
                if (!resp.ok) throw new Error('falha ao limpar');
                const { limparConversa } = await import('./messages.js');
                try { limparConversa(); } catch (_) { /* sem conversa na tela */ }
                await carregarUsoDados();
            } catch (e) {
                showAlert('Não consegui apagar o histórico: ' + e.message);
            }
        });
    });
    linha.appendChild(lixo);
    return linha;
}

function linhaDaPasta(p) {
    const linha = linhaBase();
    const detalhe = p.ficheiros
        ? `${contar(p.ficheiros, 'arquivo', 'arquivos')} · ${String(p.mb).replace('.', ',')} MB`
        : 'vazio';
    const detalhePasta = textoSemCaixa(linha, p.rotulo, detalhe);
    clicavel(detalhePasta, p.caminho, false);
    if (detalhePasta && p.local) detalhePasta.title = 'Abrir no Windows: ' + p.local;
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
    const contexto = document.getElementById('dados-contexto');
    const caches = document.getElementById('dados-caches');
    const area = document.getElementById('dados-area');
    if (!contexto || !caches) return;
    contexto.innerHTML = '';
    caches.innerHTML = '';
    if (area) {
        area.textContent = (dados && dados.ok && dados.area)
            ? 'Nesta área: ' + (dados.area.nome || dados.area.chave) : '';
    }
    if (!dados || !dados.ok) {
        const vazio = document.createElement('div');
        vazio.className = 'dados-vazio';
        vazio.textContent = 'Não consegui ler o uso de dados.';
        contexto.appendChild(vazio);
        return;
    }
    contexto.appendChild(linhaDeOpcao(dados.preferencias, 'usar_preferencias', 'Preferências de layout'));
    contexto.appendChild(linhaDeOpcao(dados.glossario, 'usar_glossario', 'Glossário de termos'));
    contexto.appendChild(linhaDoTeto(dados.teto_gemini));
    contexto.appendChild(linhaDoHistorico(dados.historico));
    for (const p of (dados.pastas || [])) {
        caches.appendChild(linhaDaPasta(p));
    }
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

document.addEventListener('visibilitychange', () => {
    if (!document.hidden && painelVisivel() && !campoEmEdicao()) carregarUsoDados();
});

export async function carregarUsoDados(forcar = false) {
    vigiarUsoDados();
    try {
        const resp = await fetch('/api/uso_dados');
        const dados = await resp.json();
        const assinatura = JSON.stringify(dados);
        if (!forcar && assinatura === _assinatura) return;
        pintar(dados);
    } catch (e) {
        if (!_assinatura) pintar(null);
    }
}
