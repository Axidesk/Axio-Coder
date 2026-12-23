let _ultimo = null;

function _hora(ts) {
    if (!ts) return '--:--';
    const d = new Date(Number(ts) * 1000);
    return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function _texto(dados) {
    let texto = `Modo persistente: volta ${dados.volta || 1} · desde ${dados.desde || _hora(dados.inicio)}`;
    if (dados.saldo_texto) texto += ` · saldo ${dados.saldo_texto}`;
    else if (dados.saldo != null) texto += ` · saldo US$ ${Number(dados.saldo).toFixed(2)}`;
    if (dados.situacao === 'pausada') texto += ' · pausado';
    if (dados.situacao === 'concluida') texto += ' · concluído';
    return texto;
}

function _pintar(dados) {
    const barra = document.getElementById('persistente-barra');
    const texto = document.getElementById('persistente-texto');
    const secao = document.getElementById('context-popup-persistente');
    const detalhe = document.getElementById('persistente-detalhe');
    const visivel = !!(dados && dados.situacao && dados.situacao !== 'vazia');
    if (barra && texto) {
        barra.hidden = !visivel;
        if (visivel) texto.textContent = _texto(dados);
        barra.classList.toggle('persistente-pausada', !!dados && dados.situacao !== 'ativa');
    }
    if (secao && detalhe) {
        secao.hidden = !visivel;
        if (visivel) {
            const linhas = [
                `Situação: ${dados.situacao || ''} · volta ${dados.volta || 1} · desde ${dados.desde || _hora(dados.inicio)}`,
                dados.objetivo ? `Objetivo: ${dados.objetivo}` : '',
                dados.criterio_fim ? `Critério de fim: ${dados.criterio_fim}` : '',
                dados.plano ? `Plano: ${dados.plano}` : '',
                dados.motivo_pausa ? `Pausa: ${dados.motivo_pausa}` : '',
            ].filter(Boolean);
            detalhe.textContent = linhas.join('\n');
            detalhe.style.whiteSpace = 'pre-wrap';
        }
    }
}

export function tratarPersistente(data) {
    if (!data) return;
    _ultimo = data;
    _pintar(data);
}

async function carregar() {
    try {
        const resposta = await fetch('/api/persistente');
        const dados = await resposta.json();
        if (dados && dados.ok) {
            _ultimo = dados;
            _pintar(dados);
        }
    } catch (erro) {
        return;
    }
}

export function iniciarPersistente() {
    carregar();
    document.addEventListener('workspace:mudou', carregar);
    document.addEventListener('workspace:fechada', carregar);
}
