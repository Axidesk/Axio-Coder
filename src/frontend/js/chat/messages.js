import { state } from './state.js';
import * as dom from './dom.js';
import { renderImagePreviews } from './attach.js';
import { atualizarBotoesUndoRedo, createChildBalloon, gerarSnippetHtml, restaurarPastaSelecionada, sincronizarArquivosEmTempoReal } from './files.js';
import { repintarCol3Aberta } from './historico/acoes.js';
import { createLogGroupCard, rebuildGroupFromSaved, roundMetaHtml, hidratarGroup, hidratarGruposRestaurados, sincronizarLogsComHistorico, atualizarMetaDosCardsDoHistorico, registarSalvoLocal, nomeDoCardDoLog, agendarAtualizacaoDoHistorico } from './historico/cards.js';
import { isHistoryOpen } from './layout.js';
import { epochDeId } from './historico/checkpoint.js';
import { fetchSessionHistoryData, saveCurrentTurnSession, agendarAutosaveDoTurno, pararAutosaveDoTurno, serializeGroupLeve } from './historico/estado.js';
import { prefetchSessionDetails, preloadSessionHistory } from './historico/painel.js';
import { activateWorkspaceIcon, escrevendoNoChat, esconderChip, renderCurrentSessionLogs, resetSendButton, resetTurnUI, setLogsLoading, showAlert, showWorkspaceView } from './ui.js';
import { escapeHtml } from './escape.js';
import { formatMessage, formatInlineText, formatInline } from './markdown.js';
import { createPlanStepCard, _createStackCard, _setStepIcon, _collapseStep, _formatExecutingStatus, _resumoNavegacao, _pararPlanoEmCurso, criarBlocoEtapas, pintarBlocoEtapas, etapaDePlano, marcarEtapaDoPlano } from './plan_cards.js';
import { reavaliarBuscaChat } from './busca_chat.js';
import { alimentarRaciocinio } from '../editor/preview_raciocinio.js';
import { alimentarRaciocinioDoChat, esconderRaciocinioDoChat } from './raciocinio_chat.js';
import { aoRestaurar, esquecerConversa, guardarConversa, reiniciarAInterface, registrarBloco } from './conversa_viva.js';
import { atualizarTravaDoEnvio, cancelarDespertador, destravarEnvio, envioTravado, iniciarDespertador, tratarDespertador } from './despertador.js';
import { iniciarPersistente, tratarPersistente, limparPersistenteDaRodada } from './persistente.js';
import { garantirChaveDeApi, abrirBoasVindas } from './boas_vindas.js';

const { alertPopup, alertPopupContent, btnSend, chatContainerLeft, chatContainerRight, chatInnerLeft, chatInnerRight, contextSessaoFill, contextUsage, contextUsageAtual, contextUsageFill, contextUsageLabel, contextUsageTotal, currentLogsList, currentLogsWrapper, inputText, lblExecuting, lblFolder, lblMetrics, lblStatus, terminalMode } = dom;

let currentPlanContainer = null;

const MARCA_CONTEUDO = 'mensagem-conteudo';

function normalizarMensagens(painel) {
    if (!painel) return 0;
    let corrigidas = 0;
    painel.querySelectorAll('.message').forEach((msg) => {
        const conteudo = [...msg.children].find((el) => el.tagName === 'DIV' && el.style && el.style.maxHeight);
        if (!conteudo) return;
        conteudo.classList.add(MARCA_CONTEUDO);
        conteudo.style.maxHeight = 'none';
        conteudo.querySelectorAll('.mensagem-fade, [class*="pointer-events-none"]').forEach((no) => no.remove());
        [...msg.children].forEach((el) => {
            if (el.tagName === 'BUTTON' && el.querySelector('svg')) el.remove();
        });
        corrigidas += 1;
    });
    return corrigidas;
}

aoRestaurar(() => {
    [chatInnerLeft, chatInnerRight].forEach((painel) => {
        normalizarMensagens(painel);
        attachCodeBlockListeners(painel);
    });
});

function copiarMensagem(botao) {
    const msgDiv = botao.closest('.message');
    const contentDiv = msgDiv ? msgDiv.querySelector('.mensagem-conteudo') : null;
    const texto = (msgDiv && msgDiv._textoOriginal) || (contentDiv ? contentDiv.innerText : (msgDiv ? msgDiv.innerText : ''));
    navigator.clipboard.writeText(texto);
    const original = botao.innerHTML;
    botao.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4 text-[var(--oliva)]" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" /></svg>`;
    setTimeout(() => { botao.innerHTML = original; }, 2000);
}

function ligarAcoesDasMensagens(painel) {
    if (!painel || painel.dataset.acoesDasMensagens) return;
    painel.dataset.acoesDasMensagens = '1';
    painel.addEventListener('click', (evento) => {
        const copiar = evento.target.closest('.btn-copy-msg');
        if (copiar) copiarMensagem(copiar);
    });
}

[chatInnerLeft, chatInnerRight].forEach(ligarAcoesDasMensagens);

registrarBloco('logs', capturarLogsDaLimite, restaurarLogsDaLimite);

function corDeUsoContexto(pct, emExecucao) {
    if (emExecucao) return { cor: 'var(--azul-acao)', glow: 'var(--azul-glow)' };
    if (pct >= 85) return { cor: 'var(--vermelho-vivo)', glow: 'var(--vermelho-glow)' };
    if (pct >= 60) return { cor: 'var(--ambar-vivo)', glow: 'var(--ambar-glow)' };
    return { cor: 'var(--oliva)', glow: 'var(--oliva-glow)' };
}

function aplicarCorBarraContexto(el, pct, emExecucao) {
    if (!el) return;
    const { cor, glow } = corDeUsoContexto(pct, emExecucao);
    el.style.background = cor;
    el.style.filter = 'drop-shadow(0 0 3px ' + glow + ')';
}

function _fmtTokens(n) {
    return n >= 1000000 ? (n / 1000000).toFixed(1) + 'M' : n >= 1000 ? (n / 1000).toFixed(1) + 'k' : String(n);
}


export {
  sendMessage,
  startSSE,
  addMessage,
  enviarInstrucaoAoVivo,
  limparConversa,
  formatMessage,
  formatInline,
  formatInlineText,
  attachCodeBlockListeners,
  escapeHtml,
  countLines,
  setStopButton,
};

export { renderThoughts, applyThoughtClamp, renderQuestions, renderTools, sortToolArgsKeys } from './col3_views.js';
export { showQuestionPanel } from './question_panel.js';
export { renderImagePreviews, addImage } from './attach.js';
    
async function sendMessage() {
        if (state.isGenerating) {
            const instrucao = (inputText && inputText.value ? inputText.value : '').trim();
            if (instrucao || state.attachedImages.length > 0) {
                await enviarInstrucaoAoVivo(instrucao);
                return;
            }

            resetTurnUI();
            restaurarImagensDoTurno();
            cancelarDespertador();
            startSSE();
            try {
                fetch('/api/cancel', { method: 'POST', __area: state.areaDoTurnoDoEstado || undefined }).catch(() => {});
            } catch (e) { console.error(e); }
            return;
        }

        if (inputText && inputText.disabled) return;
        if (document.body.classList.contains('etiquetando')) return;
        if (envioTravado()) {
            destravarEnvio();
            return;
        }

        let text = inputText.value.trim();

        if (text.length > 500 && !text.includes(' ')) {
            text = '';
        }
        
        if (!text && state.attachedImages.length === 0) return;

        if (/^\/bv$/i.test(text)) {
            inputText.value = '';
            inputText.style.height = 'auto';
            abrirBoasVindas();
            return;
        }

        cancelarDespertador();
        
        if (!lblFolder.textContent) {
            alertPopup.classList.remove('opacity-0', 'pointer-events-none');
            alertPopup.classList.add('opacity-100', 'pointer-events-auto');
            alertPopupContent.classList.remove('scale-95');
            alertPopupContent.classList.add('scale-100');
            return;
        }

        if (!(await garantirChaveDeApi(() => sendMessage()))) return;

        state.isGenerating = true;
        window.currentRoundStartedAt = Date.now();
        resetEstadoDoTurno();
        state.currentTurnLogs = [];
        state.currentTurnSummary = text;
        window.pendingUserQuestion = text;
        
        if (state.isShowingSessionHistory && !isHistoryOpen()) {
            state.isShowingSessionHistory = false;
            renderCurrentSessionLogs({ fecharColunas: false });
        }
        setStopButton();
        setLogsLoading(true);

        let messageText = text;
        const msgDiv = addMessage('user', messageText || ' ');
        window.lastUserMessageDiv = msgDiv;
        window.lastUserMessageText = text;
        
        if (state.attachedImages.length > 0) {
            const imgContainer = document.createElement('div');
            imgContainer.className = 'flex flex-wrap gap-2 mt-3';
            state.attachedImages.forEach(img => {
                const imgWrapper = document.createElement('div');
                imgWrapper.className = 'relative';
                const imgNode = document.createElement('img');
                imgNode.src = img.dataUrl;
                imgNode.className = 'max-w-sm max-h-64 rounded-lg border border-[var(--border-suave)] shadow-md cursor-pointer hover:opacity-90 transition-opacity';
                imgNode.onclick = () => window.expandImage(img.dataUrl);
                imgNode.title = img.name;
                imgWrapper.appendChild(imgNode);
                imgContainer.appendChild(imgWrapper);
            });
            msgDiv.appendChild(imgContainer);
        }

        state.currentTurnId = Date.now() + '-' + Math.random().toString(36).slice(2);
        state.areaDoTurnoDoEstado = window.__axioAreaAtiva ? window.__axioAreaAtiva() : '';
        const payload = { message: text, mode: state.currentMode, use_deepseek: state.selectedModel === 'deepseek' || state.selectedModel === 'deepseek-v4-pro', ai_model: state.selectedModel, turn_id: state.currentTurnId, multi_agentes: !!state.multiAgentes, persistente: !!state.persistente };
        if (state.attachedImages.length > 0) {
            payload.images = state.attachedImages.map(img => ({ base64: img.base64, name: img.name, mime: img.mime }));
        }
        
        window.lastUserImages = state.attachedImages.length ? state.attachedImages.slice() : null;
        inputText.value = '';
        inputText.style.height = 'auto';
        if (typeof esconderChip === 'function') esconderChip();
        state.attachedImages = [];
        state.imageCounter = 1;
        renderImagePreviews();
        try {
            const response = await fetch('/api/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                __area: state.areaDoTurnoDoEstado || undefined,
                body: JSON.stringify(payload)
            });
            const respostaJson = await response.json().catch(() => ({}));
            if (response.ok && respostaJson && respostaJson.ao_vivo) {
                if (msgDiv && msgDiv.parentNode) msgDiv.parentNode.removeChild(msgDiv);
                window.pendingUserQuestion = null;
                state.isGenerating = false;
                resetSendButton();
                setLogsLoading(false);
                mostrarInstrucaoEntregue(text, [], { id: respostaJson.id, pendentes: respostaJson.pendentes || 1, duplicada: !!respostaJson.duplicada });
                return;
            }
            if (!response.ok) {
                const errData = await response.json().catch(() => ({}));
                if (msgDiv && msgDiv.parentNode) msgDiv.parentNode.removeChild(msgDiv);
                restaurarImagensDoTurno();
                inputText.value = messageText || '';
                inputText.style.height = 'auto';
                window.pendingUserQuestion = null;
                state.isGenerating = false;
                resetSendButton();
                setLogsLoading(false);
                const mensagemErro = (errData && errData.error) || 'Erro de configuração';
                showAlert(mensagemErro);
            }
        } catch (error) {
            console.error('Erro ao enviar mensagem:', error);
            addMessage('system', 'Erro ao conectar com o servidor local.');
            lblStatus.textContent = 'Erro de conexão';
            window.pendingUserQuestion = null;
            state.isGenerating = false;
            resetSendButton();
            setLogsLoading(false);
        }
    }
const instrucoesPendentes = [];
const instrucoesLidas = new Set();

// Um Enter = uma chamada = uma entrada.
// A janela e curta de proposito: o mesmo texto a chegar outra vez dentro dela e
// tecla repetida (Enter premido, auto-repeat do teclado, duplo clique no botao),
// nunca uma segunda instrucao. Sem esta trava cada repeticao abria um POST novo.
const JANELA_ANTI_REPETICAO = 1500;
const ESPERA_MAXIMA_DA_ENTREGA = 30000;
// A espera que rebenta NAO prova que o servidor nao recebeu: o abort mata so a
// espera do lado do browser, e um POST que ja la chegou fica guardado. A segunda
// tentativa leva o mesmo `cliente_id`, por isso o servidor devolve a instrucao que
// ja tem (`duplicada: true`) e a entrega passa a estar CONFIRMADA - em vez de o
// utilizador ver "nao foi confirmada", reenviar, e o agente obedecer duas vezes.
const ESPERA_DO_REENVIO = 20000;
// A mesma frase de falha nao se repete: era isto que enchia o chat com a mesma
// linha quando o utilizador insistia no Enter depois de cada espera perdida.
const MESMA_FALHA_EM_MS = 45000;
const MAXIMO_DE_INSTRUCOES_NA_MEMORIA = 200;
const _enviosRecentes = new Map();

function _chaveDaInstrucao(texto, imagens) {
    return (texto || '') + ' ' + ((imagens && imagens.length) || 0);
}

function _repeticaoDoEnter(chave) {
    const antes = _enviosRecentes.get(chave);
    if (!antes) return false;
    return (Date.now() - antes) < JANELA_ANTI_REPETICAO;
}

function _marcarEnvio(chave) {
    const agora = Date.now();
    _enviosRecentes.set(chave, agora);
    if (_enviosRecentes.size <= 8) return;
    for (const [outra, quando] of Array.from(_enviosRecentes.entries())) {
        if (agora - quando > JANELA_ANTI_REPETICAO) _enviosRecentes.delete(outra);
    }
}

function _mensagemDaInstrucao(id) {
    if (!id) return null;
    const alvo = String(id);
    for (let i = instrucoesPendentes.length - 1; i >= 0; i -= 1) {
        const msg = instrucoesPendentes[i];
        if (msg && msg.dataset && msg.dataset.instrucaoId === alvo) return msg;
    }
    return null;
}

const MARGEM_DO_FUNDO = 80;

function _noFundo(container) {
    if (!container) return true;
    return container.scrollHeight - container.scrollTop - container.clientHeight <= MARGEM_DO_FUNDO;
}

function _reporRolagem(container, seguia, topoAnterior) {
    if (!container) return;
    if (seguia) container.scrollTop = container.scrollHeight;
    else container.scrollTop = topoAnterior;
}

function _piscarInstrucao(msg) {
    if (!msg || !msg.style) return;
    const antes = msg.style.outline;
    const antesDoOffset = msg.style.outlineOffset;
    msg.style.outline = '2px solid var(--azul-acao, #5b9dd9)';
    msg.style.outlineOffset = '2px';
    setTimeout(() => {
        msg.style.outline = antes;
        msg.style.outlineOffset = antesDoOffset;
    }, 700);
}

function _acenderCheck(msg) {
    const check = msg && msg.querySelector ? msg.querySelector('.instrucao-check') : null;
    if (check) check.classList.add('lido');
}

function mostrarInstrucaoEntregue(rotulo, imagens, dados) {
    const info = (dados && typeof dados === 'object') ? dados : { pendentes: Number(dados) || 1 };
    if (info.duplicada && info.id) {
        const jaMostrada = _mensagemDaInstrucao(info.id);
        if (jaMostrada) {
            _piscarInstrucao(jaMostrada);
            return jaMostrada;
        }
    }
    const extras = Number(info.pendentes) > 1 ? ` +${Number(info.pendentes) - 1} à espera` : '';
    const seguia = _noFundo(chatContainerRight);
    const topoAnterior = chatContainerRight ? chatContainerRight.scrollTop : 0;
    const msg = addMessage('system', `Instrução ao vivo entregue ao agente${extras}:`);
    if (!msg || !msg.classList) return;
    msg.classList.add('msg-instrucao-viva');
    if (info.id) msg.dataset.instrucaoId = String(info.id);
    const check = document.createElement('span');
    check.className = 'instrucao-check';
    check.title = 'O agente leu esta instrução';
    check.textContent = '✓';
    msg.appendChild(check);
    const corpo = document.createElement('div');
    corpo.className = 'instrucao-corpo';
    const contagem = imagens && imagens.length ? ` + ${imagens.length} imagem(ns)` : '';
    corpo.textContent = `→ ${rotulo || '(imagem)'}${contagem}`;
    msg.appendChild(corpo);
    if (info.id && instrucoesLidas.has(String(info.id))) {
        check.classList.add('lido');
    } else {
        instrucoesPendentes.push(msg);
        if (instrucoesPendentes.length > 40) instrucoesPendentes.splice(0, instrucoesPendentes.length - 40);
    }
    if (imagens && imagens.length && msg.appendChild) {
        const faixa = document.createElement('div');
        faixa.className = 'flex flex-wrap gap-2 mt-2';
        imagens.forEach(img => {
            const node = document.createElement('img');
            node.src = img.dataUrl;
            node.className = 'max-w-[180px] max-h-32 rounded-lg shadow-md cursor-pointer hover:opacity-90 transition-opacity';
            node.title = img.name;
            node.onclick = () => window.expandImage(img.dataUrl);
            faixa.appendChild(node);
        });
        msg.appendChild(faixa);
    }
    _reporRolagem(chatContainerRight, seguia, topoAnterior);
}

let _ultimaFalhaDaInstrucao = 0;
let _ultimaFraseDaFalha = '';

function _devolverRascunho(rascunho, imagens) {
    // O campo so recebe o texto de volta se o utilizador ainda nao escreveu nada
    // de novo - devolver por cima do que ele esta a escrever seria pior.
    if (inputText && !(inputText.value || '').trim()) {
        inputText.value = rascunho || '';
        inputText.style.height = 'auto';
        try { inputText.dispatchEvent(new Event('input')); } catch (e) { void e; }
    }
    if (imagens && imagens.length && (!state.attachedImages || state.attachedImages.length === 0)) {
        state.attachedImages = imagens.slice();
        state.imageCounter = state.attachedImages.length + 1;
        try { renderImagePreviews(); } catch (e) { void e; }
    }
}

function _avisarFalhaDaInstrucao(mensagem) {
    // Nada de showAlert aqui: aquele popup e um modal com pointer-events e, se
    // fica aberto, a interface inteira deixa de responder (nao abre diretorios,
    // nao grava configuracoes) - foi metade do "travou". Uma linha no chat chega.
    const agora = Date.now();
    // Ja se disse ISTO ha pouco: repetir a mesma linha nao informa nada e foi o
    // que fez a frase da entrega aparecer tres vezes seguidas.
    if (mensagem === _ultimaFraseDaFalha && (agora - _ultimaFalhaDaInstrucao) < MESMA_FALHA_EM_MS) return;
    if (agora - _ultimaFalhaDaInstrucao < 5000) return;
    _ultimaFalhaDaInstrucao = agora;
    _ultimaFraseDaFalha = mensagem;
    addMessage('system', mensagem);
}

function _idDoEnvio() {
    // Marca do ENVIO (nao do texto): e o que deixa a segunda tentativa ser
    // reconhecida pelo servidor como a mesma entrega.
    try {
        if (typeof crypto !== 'undefined' && crypto && typeof crypto.randomUUID === 'function') {
            return crypto.randomUUID();
        }
    } catch (e) { void e; }
    return 'envio-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
}

async function _postarInstrucao(limpo, imagens, area, idDoEnvio, prazo) {
    let controlo = null;
    try { controlo = typeof AbortController === 'function' ? new AbortController() : null; } catch (e) { controlo = null; }
    // Sem prazo, um POST pendurado ficava para sempre a ocupar uma das ~6
    // ligacoes por host do browser; ao sexto Enter as navegacoes de pastas e de
    // configuracoes ficavam em fila atras deles - era a outra metade do "travou".
    const relogio = controlo ? setTimeout(() => { try { controlo.abort(); } catch (e) { void e; } }, prazo) : null;
    try {
        const resposta = await fetch('/api/instrucao', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            __area: area || undefined,
            signal: controlo ? controlo.signal : undefined,
            body: JSON.stringify({
                texto: limpo,
                cliente_id: idDoEnvio,
                imagens: imagens.map(img => ({ base64: img.base64, name: img.name, mime: img.mime }))
            })
        });
        const dados = await resposta.json().catch(() => ({}));
        return { respondeu: true, ok: !!resposta.ok, dados: dados || {}, erro: null };
    } catch (erro) {
        return { respondeu: false, ok: false, dados: {}, erro: erro };
    } finally {
        if (relogio) clearTimeout(relogio);
    }
}

async function enviarInstrucaoAoVivo(texto) {
    let limpo = (texto || '').trim();
    if (limpo.length > 500 && !limpo.includes(' ')) limpo = '';
    const imagens = state.attachedImages.slice();
    if (!limpo && imagens.length === 0) return;

    const chave = _chaveDaInstrucao(limpo, imagens);
    if (_repeticaoDoEnter(chave)) return;
    _marcarEnvio(chave);

    // O campo esvazia JA, antes do fetch: o segundo Enter encontra-o vazio e
    // nao tem o que reenviar. Se a entrega nao se confirmar, o rascunho volta.
    const rascunho = inputText && typeof inputText.value === 'string' ? inputText.value : limpo;
    if (inputText) {
        inputText.value = '';
        inputText.style.height = 'auto';
    }
    if (typeof esconderChip === 'function') esconderChip();
    if (imagens.length) {
        state.attachedImages = [];
        state.imageCounter = 1;
        try { renderImagePreviews(); } catch (e) { void e; }
    }

    const area = state.areaDoTurnoDoEstado || (window.__axioAreaAtiva ? window.__axioAreaAtiva() : '');
    const idDoEnvio = _idDoEnvio();
    // UM aviso por envio: o sucesso e a falha escrevem na mesma guarda, por isso
    // um envio nunca deixa duas linhas no chat.
    let avisado = false;
    const avisar = (fn) => { if (avisado) return; avisado = true; fn(); };

    let entrega = await _postarInstrucao(limpo, imagens, area, idDoEnvio, ESPERA_MAXIMA_DA_ENTREGA);
    if (!entrega.respondeu) {
        // Pode ter chegado: reenviar com o MESMO id faz o servidor responder
        // "ja tenho esta" em vez de enfileirar outra vez.
        entrega = await _postarInstrucao(limpo, imagens, area, idDoEnvio, ESPERA_DO_REENVIO);
    }

    if (entrega.ok) {
        const dados = entrega.dados || {};
        avisar(() => mostrarInstrucaoEntregue(limpo, imagens, {
            id: dados.id,
            pendentes: dados.pendentes,
            duplicada: !!dados.duplicada,
        }));
        return;
    }

    if (entrega.respondeu && entrega.dados && entrega.dados.error) {
        _devolverRascunho(rascunho, imagens);
        avisar(() => _avisarFalhaDaInstrucao(entrega.dados.error));
        return;
    }
    if (entrega.erro) console.error('Falha ao enviar a instrucao ao vivo:', entrega.erro);
    // Sem resposta nas duas tentativas o texto NAO volta ao campo: o servidor
    // pode ter guardado, e devolver o rascunho convidava a reenviar - era isso
    // que enchia o chat de copias e repetia este aviso.
    avisar(() => _avisarFalhaDaInstrucao(
        'O servidor nao confirmou o recebimento desta instrucao. Ela pode ja ter chegado ao agente: NAO reenvie, e siga trabalhando.'
    ));
}

function startSSE() {
    const anterior = state.eventSource;
    const viva = anterior && anterior.readyState !== EventSource.CLOSED;
    if (anterior && !viva) anterior.close();
    if (!viva) state.eventSource = new EventSource('/api/stream');
    if (!state.isGenerating) resetEstadoDoTurno();
    iniciarDespertador();
    iniciarPersistente();
    state.eventSource.onmessage = async function(event) {
        if (!event.data || event.data.trim() === '') return;
        let data;
        try {
            data = JSON.parse(event.data);
        } catch (e) {
            return;
        }
        const donoDoEvento = data.workspace || '';
        const ehGlobal = typeof window.__axioTipoGlobal === 'function' ? window.__axioTipoGlobal(data.type) : false;
        if (!ehGlobal) {
            const ativaAgora = typeof window.__axioAreaAtiva === 'function' ? window.__axioAreaAtiva() : 'principal';
            if (!donoDoEvento || donoDoEvento !== ativaAgora) return;
        }
        const foraDoTurno = !!data.turn_id && !!state.currentTurnId && data.turn_id !== state.currentTurnId;
        if (foraDoTurno && data.type !== 'agente') return;
        if (data.turn_id && !state.currentTurnId) state.currentTurnId = data.turn_id;
        alimentarRaciocinio(data);
        alimentarRaciocinioDoChat(data);
        if (window.WorkspaceView && typeof window.WorkspaceView.onSSE === 'function') {
            window.WorkspaceView.onSSE(data);
        }
        if (window.pendingUserQuestion && currentSessionQuestions.length === 0) {
            currentSessionQuestions.push(window.pendingUserQuestion);
            window.pendingUserQuestion = null;
        }
        const tratar = HANDLERS[data.type];
        if (tratar) {
            try {
                await tratar(data);
            } catch (erroDoHandler) {
                console.error('[SSE] handler falhou:', data.type, erroDoHandler);
            }
        }
        agendarAutosaveDoTurno();
        if (state.isGenerating) agendarSincronizacaoDoHistorico();
    };
    state.eventSource.onopen = function() {
        restaurarPastaSelecionada();
        if (state.sessionHistoryLoaded) {
            fetchSessionHistoryData().then(() => prefetchSessionDetails()).catch(() => {});
        } else {
            preloadSessionHistory();
        }
    };
    state.eventSource.onerror = function(err) {
        console.error("EventSource failed:", err);
        esconderRaciocinioDoChat();
        state.isGenerating = false;
        state.currentTurnId = null;
        state.areaDoTurnoDoEstado = '';
        resetSendButton();
        setLogsLoading(false);
    };
    if (window.__axioFiltrarSSE) window.__axioFiltrarSSE(state.eventSource);
}

let currentAIMessageDiv = null;
let currentGroupBalloon = null;
let currentGroupFiles = [];
let currentSessionTools = [];
let currentSessionThoughts = [];
let currentSessionQuestions = [];
let currentSessionAiResponse = '';
let currentSessionPlano = [];
let currentSessionPlanoTotal = 0;
const wsProcessosIA = new Set();
let wsAutoMostrado = false;

if (!window._statusLinkListener) {
    window._statusLinkListener = true;
    document.addEventListener('click', (e) => {
        const link = e.target.closest('.status-link');
        if (!link) return;
        if (link.tagName === 'A' && link.getAttribute('href')) return;
        const path = link.dataset.path;
        if (path && window.WorkspaceView && typeof window.WorkspaceView.openFileFromLog === 'function') {
            window.WorkspaceView.openFileFromLog(path);
        }
    });
}

document.addEventListener('workspace:mudou', () => {
    if (state.isGenerating) {
        setStopButton();
        setLogsLoading(true);
    } else {
        resetSendButton();
        setLogsLoading(false);
    }
    atualizarTravaDoEnvio();
});


function _areaDoTurnoAtual() {
    try {
        const dono = (state && state.areaDoTurnoDoEstado) || '';
        const ativa = typeof window.__axioAreaAtiva === 'function' ? window.__axioAreaAtiva() : '';
        return { dono, ativa };
    } catch (erroDeArea) {
        return { dono: '', ativa: '' };
    }
}

function _turnoNaAreaVisivel() {
    const { dono, ativa } = _areaDoTurnoAtual();
    return !dono || !ativa || dono === ativa;
}

window.__axioReencaixarCardsDoTurno = function () {
    if (!currentLogsWrapper) return;
    (window.sessionLogsData || [])
        .filter(g => g && g.domElement && !g.domElement.isConnected)
        .forEach(g => currentLogsWrapper.insertBefore(g.domElement, currentLogsWrapper.firstChild));
};

function _balaoValido() {
    const b = currentGroupBalloon;
    return !!(b && b.id && b.timeSpan && b.titleSpan);
}

function _adotarBalaoDoTurno(turno) {
    if (!turno) return null;
    const candidatos = [...(state.currentTurnLogs || []), ...(window.sessionLogsData || [])];
    let existente = candidatos.find((g) => g && g.turnId === turno && g.timeSpan && g.titleSpan);
    if (!existente) {
        const inicio = epochDeId(turno);
        existente = candidatos
            .filter((g) => g && !g.turnId && g.timeSpan && g.titleSpan)
            .sort((a, b) => epochDeId(b.id) - epochDeId(a.id))
            .find((g) => !inicio || epochDeId(g.id) >= inicio - 1000);
        if (existente) existente.turnId = turno;
    }
    if (!existente) return null;
    currentGroupBalloon = existente;
    window.currentActiveLogGroup = currentGroupBalloon;
    window.currentGroupBalloon = currentGroupBalloon;
    if (!(state.currentTurnLogs || []).includes(currentGroupBalloon)) state.currentTurnLogs.push(currentGroupBalloon);
    if (currentGroupBalloon.domElement && currentLogsWrapper) {
        currentLogsWrapper.querySelectorAll('.log-card').forEach(el => el.classList.remove('log-card-active'));
        currentGroupBalloon.domElement.classList.add('log-card-active');
    }
    if (!currentGroupBalloon.__hidratando && currentGroupBalloon.__saved && !currentGroupBalloon.__hidratado) {
        currentGroupBalloon.__hidratando = hidratarGroup(currentGroupBalloon)
            .then(() => { currentGroupBalloon.__hidratado = true; })
            .catch(() => {});
    }
    setLogsLoading(true);
    agendarAtualizacaoDoHistorico();
    return currentGroupBalloon;
}

function _initCurrentGroupBalloon(titleText, isAnalysis) {
    if (_adotarBalaoDoTurno(state.currentTurnId || '')) return;
    const inicioDoTurno = epochDeId(state.currentTurnId || '');
    const now = inicioDoTurno && inicioDoTurno <= Date.now() ? new Date(inicioDoTurno) : new Date();
    const timeStr = now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    currentGroupBalloon = {
        id: 'session-' + Date.now(),
        turnId: state.currentTurnId || '',
        timestamp: timeStr,
        files: [],
        tools: currentSessionTools.slice(),
        thoughts: currentSessionThoughts.slice(),
        questions: currentSessionQuestions,
        aiResponse: currentSessionAiResponse
    };
    const card = createLogGroupCard(currentGroupBalloon);
    currentGroupBalloon.timeSpan.textContent = timeStr;
    if (currentGroupBalloon.nameSpan) currentGroupBalloon.nameSpan.textContent = nomeDoCardDoLog(currentGroupBalloon);
    currentGroupBalloon.titleSpan.textContent = titleText;
    if (isAnalysis) {
        currentGroupBalloon.titleSpan.className = 'text-[11px] text-[var(--text-mutado)] truncate leading-tight pr-6 italic';
    }
    let naVista = true;
    try {
        naVista = _turnoNaAreaVisivel();
    } catch (erroDeGuarda) {
        naVista = true;
    }
    if (currentLogsWrapper && naVista) {
        currentLogsWrapper.querySelectorAll('.log-card').forEach(el => el.classList.remove('log-card-active'));
        currentLogsWrapper.insertBefore(card, currentLogsWrapper.firstChild);
    }
    card.classList.add('log-card-active');
    window.currentActiveLogGroup = currentGroupBalloon;
    window.currentGroupBalloon = currentGroupBalloon;

    state.currentTurnLogs.push(currentGroupBalloon);
    if (naVista) {
        window.sessionLogsData = window.sessionLogsData || [];
        window.sessionLogsData.push(currentGroupBalloon);
    } else {
        const dono = _areaDoTurnoAtual().dono;
        if (dono && typeof window.__axioGuardarLogNaArea === 'function') {
            window.__axioGuardarLogNaArea(dono, currentGroupBalloon);
        }
    }
    setLogsLoading(true);
    agendarAtualizacaoDoHistorico();
}

function capturarLogsDaLimite(quantas) {
    return (window.sessionLogsData || []).slice(-quantas).map(serializeGroupLeve);
}

function restaurarLogsDaLimite(guardados) {
    if (!currentLogsWrapper || !Array.isArray(guardados) || !guardados.length) return;
    window.sessionLogsData = [];
    guardados.forEach((salvo) => {
        if (!salvo || !salvo.id) return;
        const grupo = rebuildGroupFromSaved({
            id: salvo.id,
            turnId: salvo.turnId || '',
            timestamp: salvo.timestamp,
            name: salvo.name || '',
            displayName: salvo.displayName || '',
            commit: salvo.commit,
            commit_nome: salvo.commit_nome || '',
            duration: salvo.duration,
            nFerramentas: salvo.nFerramentas,
            files: (salvo.arquivos || []).map((f) => ({ name: f.name, deleted: !!f.deleted, pendente: true }))
        });
        grupo.__session = salvo.sessao || '';
        grupo.__saved = { id: salvo.id, __leve: true, __session: salvo.sessao || '', __area: window.__axioAreaAtiva ? window.__axioAreaAtiva() : '' };
        const card = createLogGroupCard(grupo);
        grupo.timeSpan.textContent = grupo.timestamp || '';
        grupo.nameSpan.textContent = nomeDoCardDoLog(grupo);
        grupo.titleSpan.innerHTML = roundMetaHtml(grupo);
        grupo.titleSpan.className = 'text-[11px] text-[var(--text-mutado)] truncate leading-tight pr-6';
        currentLogsWrapper.insertBefore(card, currentLogsWrapper.firstChild);
        window.sessionLogsData.push(grupo);
    });
    const primeiro = currentLogsWrapper.querySelector('.log-card');
    if (primeiro) primeiro.classList.add('log-card-active');
    hidratarGruposRestaurados(window.sessionLogsData);
    sincronizarLogsComHistorico();
}

let _syncDoHistoricoTimer = null;

function agendarSincronizacaoDoHistorico() {
    if (_syncDoHistoricoTimer) return;
    _syncDoHistoricoTimer = setTimeout(() => {
        _syncDoHistoricoTimer = null;
        if (state.isGenerating) sincronizarLogsComHistorico();
    }, 6000);
}

async function tratar_turno_em_curso(data) {
    const turno = String((data && data.turn_id) || '');
    if (!turno) return;
    if (state.isGenerating && state.currentTurnId && state.currentTurnId !== turno) return;
    state.currentTurnId = turno;
    const inicio = epochDeId(turno);
    if (inicio && !window.currentRoundStartedAt) window.currentRoundStartedAt = inicio;
    state.isGenerating = true;
    setStopButton();
    setLogsLoading(true);
    atualizarTravaDoEnvio();
    _adotarBalaoDoTurno(turno);
    atualizarMetaDosCardsDoHistorico();
    agendarSincronizacaoDoHistorico();
    agendarAtualizacaoDoHistorico();
}


async function tratar_status(data) {
    if (window._statusClearTimeout) {
        clearTimeout(window._statusClearTimeout);
        window._statusClearTimeout = null;
    }
    if (data.message === " " || data.message === "") {
        window._statusClearTimeout = setTimeout(() => {
            lblStatus.textContent = '';
            lblExecuting.textContent = '';
            lblExecuting.classList.remove('animate-pulse');
            window.lastStatusError = false;
            window._statusClearTimeout = null;
        }, 400);
    } else if (data.message) {
        lblExecuting.textContent = '';
        lblExecuting.classList.remove('animate-pulse');
        let text = data.message.replace(/[\r\n]+/g, ' ');
        const isNavegando = text.startsWith("Navegando: ");
        const isGrounding = text.startsWith("Grounding: ");
        const isErro = text.startsWith("Erro:");
        const limiteStatus = (isNavegando || isGrounding) ? 300 : 100;
        if (!isErro && text.length > limiteStatus) text = text.substring(0, limiteStatus) + '...';
        if (text.startsWith("Erro:")) {
            lblStatus.innerHTML = `<span class="text-red-400 font-bold">${escapeHtml(text)}</span>`;
            window.lastStatusError = true;
        } else if (isNavegando) {
            lblStatus.innerHTML = `Navegando: <span class="text-[var(--oliva)]">${_resumoNavegacao(text.substring(11))}</span>`;
            window.lastStatusError = false;
        } else if (isGrounding) {
            lblStatus.innerHTML = `Grounding: <span class="text-[var(--oliva)]">${_resumoNavegacao(text.substring(11))}</span>`;
            window.lastStatusError = false;
        } else if (text.startsWith("Extraindo informação: ")) {
            lblStatus.innerHTML = `Extraindo informação: <span class="text-[var(--oliva)]">${escapeHtml(text.substring(22))}</span>`;
            window.lastStatusError = false;
        } else {
            _statusComCaminhos(text);
            window.lastStatusError = false;
        }
    } else {
        if (!window.lastStatusError) {

            const statusAtual = (lblStatus.textContent || '').trim();
            const isFallbackGenerico = statusAtual === '' ||
                statusAtual === 'Pensando...' ||
                statusAtual === 'Raciocinando...' ||
                statusAtual === 'Enviando...';
            if (isFallbackGenerico) {
                if (lblExecuting.textContent) {
                    lblStatus.textContent = '';
                    lblExecuting.classList.add('animate-pulse');
                } else {
                    lblStatus.innerHTML =
                      '<span class="animate-pulse text-[var(--terminal)]">Raciocinando...</span>';
                }
            }
        }
    }
}
const _EXTENSAO = String.raw`\.[A-Za-z][A-Za-z0-9]{0,4}`;
const _CAMINHO_NO_TEXTO = new RegExp(
    String.raw`([A-Za-z]:\\[^\r\n"'<>|*?]+?` + _EXTENSAO +
    String.raw`|[.\w][\w.\-\/\\]*` + _EXTENSAO + ')',
    'g');

function _pareceCaminho(texto) {
    return /^([A-Za-z]:\\|[.\w])/.test(texto) && new RegExp(_EXTENSAO + '$').test(texto);
}

function _statusComCaminhos(texto) {
    lblStatus.innerHTML = '';
    for (const parte of String(texto || '').split(_CAMINHO_NO_TEXTO)) {
        if (!parte) continue;
        if (!_pareceCaminho(parte)) {
            lblStatus.appendChild(document.createTextNode(parte));
            continue;
        }
        const el = document.createElement('span');
        el.className = 'status-caminho';
        el.textContent = parte;
        el.title = 'Abrir ' + parte;
        el.addEventListener('click', (e) => {
            e.stopPropagation();
            abrirCaminhoDoStatus(parte);
        });
        lblStatus.appendChild(el);
    }
}

async function abrirCaminhoDoStatus(caminho) {
    const imagem = /\.(png|jpe?g|gif|webp|bmp|ico)$/i.test(caminho);
    if (!imagem) {
        const { abrirAlvo } = await import('../editor/diagnosticos.js');
        if (abrirAlvo(caminho, 1, '')) return;
    }
    try {
        await fetch('/api/abrir_caminho', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ caminho }),
        });
    } catch (e) { void e; }
}

async function tratar_error(data) {

    await tratar_status(data);
    addMessage('system', data.message || 'Erro na resposta da IA.');
}
async function tratar_instrucao_lida(data) {
    const ids = Array.isArray(data.ids) ? data.ids.filter(Boolean).map(String) : [];
    if (ids.length) {
        for (const id of ids) {
            instrucoesLidas.add(id);
            while (instrucoesLidas.size > MAXIMO_DE_INSTRUCOES_NA_MEMORIA) {
                const maisAntigo = instrucoesLidas.values().next().value;
                instrucoesLidas.delete(maisAntigo);
            }
            const pos = instrucoesPendentes.findIndex((m) => m && m.dataset && m.dataset.instrucaoId === id);
            if (pos < 0) continue;
            _acenderCheck(instrucoesPendentes[pos]);
            instrucoesPendentes.splice(pos, 1);
        }
        return;
    }
    const quantos = Math.max(1, Array.isArray(data.textos) ? data.textos.length : 0);
    for (let n = 0; n < quantos; n++) {
        const alvo = instrucoesPendentes.shift();
        if (!alvo) break;
        _acenderCheck(alvo);
    }
}
async function tratar_executing(data) {
    if (!state.isGenerating) {
        lblExecuting.textContent = '';
        lblExecuting.classList.remove('animate-pulse');
        return;
    }
    if (!window.lastStatusError) lblStatus.textContent = '';
    lblExecuting.classList.remove('animate-pulse');
    if (data.function) {
        let text = data.function.replace(/[\r\n]+/g, ' ');
        if (text.length > 120) text = text.substring(0, 120) + '...';
        lblExecuting.innerHTML = _formatExecutingStatus(text);
    }
}
function _acrescentarAoTurno(campo, item, turnId) {
    if (!currentGroupBalloon || !Array.isArray(currentGroupBalloon[campo])) return;
    const doMesmoTurno = !turnId || !currentGroupBalloon.turnId || turnId === currentGroupBalloon.turnId;
    if (!doMesmoTurno) return;
    if (currentGroupBalloon[campo] === currentSessionTools || currentGroupBalloon[campo] === currentSessionThoughts) return;
    currentGroupBalloon[campo].push(item);
}

async function tratar_tool_used_ai_thought(data) {
    if (data.type === 'tool_used') {
        const item = { name: data.name, args: data.args };
        currentSessionTools.push(item);
        _acrescentarAoTurno('tools', item, data.turn_id);
    }
    if (data.type === 'ai_thought') {
        currentSessionThoughts.push(data.text);
        _acrescentarAoTurno('thoughts', data.text, data.turn_id);
    }
    if (!_balaoValido()) {
        _initCurrentGroupBalloon('Analisando...', true);
    }
    if (window.currentActiveLogGroup === currentGroupBalloon) {
        if (state.isShowingTools || state.isShowingThoughts) repintarCol3Aberta(currentGroupBalloon);
    }
}
async function tratar_tool_sources(data) {
    for (let i = currentSessionTools.length - 1; i >= 0; i--) {
        if (currentSessionTools[i].name === 'tool_buscar_web') {
            currentSessionTools[i].urls = data.urls || [];
            break;
        }
    }
    if (state.isShowingTools) repintarCol3Aberta(currentGroupBalloon);
}
async function tratar_metrics(data) {
    lblMetrics.textContent = data.message;
}
async function tratar_context_usage(data) {
    state.ultimoUsoContexto = data;
    const pct = Math.max(0, Math.min(100, data.percent || 0));
    const emExecucao = data.fase === 'execucao';
    if (contextUsageFill) {
        const C = 100;
        contextUsageFill.style.strokeDashoffset = String(C - (C * pct / 100));
        const { cor, glow } = corDeUsoContexto(pct, emExecucao);
        contextUsageFill.style.stroke = cor;
        contextUsageFill.style.filter = 'drop-shadow(0 0 3px ' + glow + ')';
    }
    const fmtTok = _fmtTokens;
    const n = data.chamadas_rodada || 0;
    const rodada = `${fmtTok(data.usado_rodada || 0)} tokens` + (n > 1 ? ` (${n} chamadas)` : '');
    const chamada = `${fmtTok(data.usado)} / ${fmtTok(data.limite)} (${pct}%)`;
    if (contextUsageLabel) {
        contextUsageLabel.innerHTML = '<span class="balao-titulo">Memória de contexto:</span> ' + escapeHtml(rodada);
    }
    if (contextUsageAtual) {
        contextUsageAtual.textContent = `Contexto atual: ${chamada}`;
    }
    if (contextUsageTotal) {
        let txt = `Total: ${rodada}`;
        if (data.compactacoes > 0) txt += ` · compactou ${data.compactacoes}x`;
        contextUsageTotal.textContent = txt;
    }
    if (contextSessaoFill) {
        aplicarCorBarraContexto(contextSessaoFill, pct, emExecucao);
        contextSessaoFill.style.transform = 'scaleX(' + (pct / 100) + ')';
    }
}

function _limparUsoDeContexto() {
    if (contextUsageFill) contextUsageFill.style.strokeDashoffset = '100';
    if (contextSessaoFill) contextSessaoFill.style.transform = 'scaleX(0)';
    if (contextUsageLabel) contextUsageLabel.innerHTML = '';
    if (contextUsageAtual) contextUsageAtual.textContent = '';
    if (contextUsageTotal) contextUsageTotal.textContent = '';
}

window.__axioRepintarContexto = function () {
    if (state.ultimoUsoContexto) tratar_context_usage(state.ultimoUsoContexto);
    else _limparUsoDeContexto();
};

async function tratar_context_limit() {
    if (lblStatus) lblStatus.textContent = 'Memória da rodada reajustada.';
    if (contextUsage) {
        contextUsage.classList.remove('context-usage-limite');
        void contextUsage.offsetWidth;
        contextUsage.classList.add('context-usage-limite');
        setTimeout(() => contextUsage.classList.remove('context-usage-limite'), 1600);
    }
}
async function tratar_workspace_activate() {

    if (escrevendoNoChat()) return;
    showWorkspaceView(true);
    clearTimeout(state.workspaceAutoHideTimer);
    state.workspaceAutoHideTimer = setTimeout(() => {
        if (terminalMode && !terminalMode.classList.contains('hidden')) {
            showWorkspaceView(false);
        }
    }, 4000);
}
async function tratar_process_started(data) {
    activateWorkspaceIcon(true);
    if (data.modo !== 'terminal') {
        wsProcessosIA.add(data.pid);
        clearTimeout(state.workspaceAutoHideTimer);

        if (terminalMode && terminalMode.classList.contains('hidden') && !escrevendoNoChat()) {
            wsAutoMostrado = true;
            showWorkspaceView(true);
        }
    }
}
async function tratar_process_finished(data) {
    if (wsProcessosIA.has(data.pid)) {
        wsProcessosIA.delete(data.pid);
        if (wsProcessosIA.size === 0 && wsAutoMostrado) {
            wsAutoMostrado = false;
            clearTimeout(state.workspaceAutoHideTimer);
            state.workspaceAutoHideTimer = setTimeout(() => {
                if (terminalMode && !terminalMode.classList.contains('hidden')) {
                    showWorkspaceView(false);
                }
            }, 4000);
        }
    }
}
async function tratar_ai_question(data) {
    if (!currentSessionQuestions.includes(data.text)) {
        currentSessionQuestions.push(data.text);
    }
    if (currentGroupBalloon) {
        currentGroupBalloon.questions = currentSessionQuestions;
    }
}
async function tratar_plan_started(data) {
    if (currentPlanContainer) {
        currentPlanContainer.remove();
    }
    currentPlanContainer = document.createElement('div');
    currentPlanContainer.className = 'flex flex-col gap-3 my-4 w-full max-w-3xl mx-auto';
    chatInnerRight.appendChild(currentPlanContainer);
    const stack = data.stack || null;
    if (stack) {
        currentPlanContainer.appendChild(_createStackCard(stack));
    }
    (data.plan || []).forEach((step, i) => {
        currentPlanContainer.appendChild(createPlanStepCard(step, i === 0, i === 0));
    });
    currentSessionPlano = (data.plan || []).map(etapaDePlano);
    currentSessionPlanoTotal = data.total || currentSessionPlano.length;
    _sincronizarEtapasDoLog();
    chatContainerRight.scrollTop = chatContainerRight.scrollHeight;
}
async function tratar_plan_updated(data) {
    if (currentPlanContainer) {
        const card = currentPlanContainer.querySelector(`[data-step-id="${data.id_etapa}"]`);
        if (card) {
            const lis = card.querySelectorAll('li');
            const concluirTodas = !!data.etapa_concluida;
            lis.forEach(li => {
                const span = li.querySelector('span');
                const nome = span ? span.textContent.trim() : li.textContent.trim();
                if (concluirTodas || nome === data.tarefa_concluida) {
                    li.classList.add('line-through', 'text-[var(--text-mutado)]');
                    const circle = li.querySelector('circle');
                    if (circle) circle.setAttribute('fill', 'var(--oliva)');
                }
            });
            if (data.etapa_concluida) {
                _setStepIcon(card, 'concluido');
                const titleEl = card.querySelector('h3');
                if (titleEl) titleEl.classList.add('line-through', 'text-[var(--text-mutado)]');
                _collapseStep(card);
            } else {
                _setStepIcon(card, 'ativo');
            }
        }
    }
    if (marcarEtapaDoPlano(currentSessionPlano, data.id_etapa, data.tarefa_concluida, data.etapa_concluida)) {
        _sincronizarEtapasDoLog();
    }
}
async function tratar_plan_step_added(data) {
    if (!data.step) return;
    if (currentPlanContainer) {
        Array.from(currentPlanContainer.querySelectorAll('[data-step-id]')).forEach(_collapseStep);
        currentPlanContainer.appendChild(createPlanStepCard(data.step, true, true));
        chatContainerRight.scrollTop = chatContainerRight.scrollHeight;
    }
    currentSessionPlano.push(etapaDePlano(data.step));
    currentSessionPlanoTotal = data.total || currentSessionPlanoTotal;
    _sincronizarEtapasDoLog();
}

function _sincronizarEtapasDoLog() {
    if (!currentGroupBalloon || !currentGroupBalloon.domElement) return;
    let bloco = currentGroupBalloon.domElement.querySelector('.log-etapas');
    if (!bloco) {
        bloco = criarBlocoEtapas();
        currentGroupBalloon.domElement.appendChild(bloco);
    }
    pintarBlocoEtapas(bloco, currentSessionPlano, currentSessionPlanoTotal);
}
async function tratar_ai_response(data) {
    currentSessionAiResponse = data.message;
    if (currentGroupBalloon) {
        currentGroupBalloon.aiResponse = data.message;
    }
    if (!currentAIMessageDiv) {
        currentAIMessageDiv = addMessage('ai', data.message);
        window.currentAIMessageDiv = currentAIMessageDiv;
        if (currentGroupBalloon) {
            currentAIMessageDiv.dataset.logId = currentGroupBalloon.id;
        }
    } else {
        currentAIMessageDiv.innerHTML = formatMessage(data.message, false);
        currentAIMessageDiv.querySelectorAll('pre code').forEach((block) => {
            if (typeof hljs !== 'undefined') hljs.highlightElement(block);
        });
        attachCodeBlockListeners(currentAIMessageDiv);
        chatContainerRight.scrollTop = chatContainerRight.scrollHeight;
    }
    if (!window.lastStatusError) lblExecuting.textContent = '';
}
async function tratar_undo_changed() {

    if (typeof atualizarBotoesUndoRedo === 'function') atualizarBotoesUndoRedo();
}
const TETO_DIFF = 400000;
function _diffDentroDoTeto(diff) {
    let total = 0;
    (diff || []).forEach(part => {
        total += String((part && part.text) || '').length;
    });
    if (total <= TETO_DIFF) return diff;
    return [{ type: 'added', text: '[' + total + ' caracteres de alteracao - demasiado grande para mostrar (ficheiro binario ou enorme). O arquivo esta no projeto: abra-o pelo explorador.]' }];
}
async function tratar_action_diff(data) {
    data = { ...data, diff: _diffDentroDoTeto(data.diff) };
    if (typeof atualizarBotoesUndoRedo === 'function') atualizarBotoesUndoRedo();
    let fileName = data.actionName || data.name || 'arquivo';
    if (fileName.indexOf(' -> ') !== -1) {
        fileName = fileName.split(' -> ').pop();
    } else if (fileName.indexOf(': ') !== -1) {
        fileName = fileName.split(': ')[1];
    }

    if (!_balaoValido()) {
        _initCurrentGroupBalloon('Editando...', false);
    } else {
        currentGroupBalloon.timeSpan.textContent = currentGroupBalloon.timestamp;
        currentGroupBalloon.titleSpan.classList.remove('italic', 'text-[var(--text-suave)]');
        currentGroupBalloon.titleSpan.textContent = 'Editando...';
    }
    if (currentGroupBalloon.spinner) currentGroupBalloon.spinner.classList.remove('hidden');


    if (!state.isShowingSessionHistory) {
        window.currentActiveLogGroup = currentGroupBalloon;
    }

    if (!currentGroupFiles.includes(fileName)) {
        currentGroupFiles.push(fileName);
    }
    let fileData = currentGroupBalloon.files.find(f => f.name === fileName);
    let isNewFile = false;
    if (!fileData) {
        fileData = {
            name: fileName,
            diffElements: []
        };
        isNewFile = true;
    }
    if (data.diff) {
        let snippetOriginalText = '';
        let snippetNewText = '';
        let fullOriginalText = '';
        let fullNewText = '';
        let originalHtml = '';
        let newHtml = '';
        let hasChanges = false;
        let hasDeletions = false;
        let hasAdditions = false;
        let deletedLines = [];
        let addedLines = [];
        let origToMod = [];
        let modToOrig = [];
        let origLine = 1;
        let modLine = 1;
        data.diff.forEach(part => {
            const n = countLines(part.text);
            if (part.type === 'unmodified') {
                originalHtml += `<span class="diff-unmodified">${escapeHtml(part.text)}</span>`;
                newHtml += `<span class="diff-unmodified">${escapeHtml(part.text)}</span>`;
                fullOriginalText += part.text;
                fullNewText += part.text;
                for (let k = 0; k < n; k++) {
                    origToMod[origLine + k] = modLine + k;
                    modToOrig[modLine + k] = origLine + k;
                }
                origLine += n;
                modLine += n;
            } else if (part.type === 'deleted' || part.type === 'modified') {
                originalHtml += `<span class="diff-deleted">${escapeHtml(part.text)}</span>`;
                snippetOriginalText += part.text;
                fullOriginalText += part.text;
                for (let k = 0; k < n; k++) deletedLines.push(origLine + k);
                origLine += n;
                hasChanges = true;
                hasDeletions = true;
            } else if (part.type === 'added') {
                newHtml += `<span class="diff-added">${escapeHtml(part.text)}</span>`;
                snippetNewText += part.text;
                fullNewText += part.text;
                for (let k = 0; k < n; k++) addedLines.push(modLine + k);
                modLine += n;
                hasChanges = true;
                hasAdditions = true;
            }
        });
        const snippetOriginalHtml = gerarSnippetHtml(data.diff, 'original');
        const snippetNewHtml = gerarSnippetHtml(data.diff, 'new');
        if (hasChanges) {
            if (data.actionType === 'moved') {
                const compareHtml = `<div class="diff-two-col"><div class="diff-col"><div class="diff-col-text">${originalHtml}</div></div><div class="diff-col"><div class="diff-col-text">${newHtml}</div></div></div>`;
                const compareSnippetHtml = `<div class="diff-two-col"><div class="diff-col"><div class="diff-col-text">${snippetOriginalHtml}</div></div><div class="diff-col"><div class="diff-col-text">${snippetNewHtml}</div></div></div>`;
                const nomeOrigem = (data.origem || '').replace(/\\/g, '/').split('/').pop();
                const nomeDestino = (data.destino || '').replace(/\\/g, '/').split('/').pop();
                const subtitulo = `${nomeOrigem} -> ${nomeDestino}`;
                fileData.diffElements.push(createChildBalloon('Codigo Movido', compareHtml, compareSnippetHtml, snippetOriginalText, snippetNewText, fileName, currentSessionTools, fullOriginalText, fullNewText, deletedLines, addedLines, origToMod, modToOrig, subtitulo));
            } else if (hasDeletions && hasAdditions) {
                const compareHtml = `<div class="diff-two-col"><div class="diff-col"><div class="diff-col-text">${originalHtml}</div></div><div class="diff-col"><div class="diff-col-text">${newHtml}</div></div></div>`;
                const compareSnippetHtml = `<div class="diff-two-col"><div class="diff-col"><div class="diff-col-text">${snippetOriginalHtml}</div></div><div class="diff-col"><div class="diff-col-text">${snippetNewHtml}</div></div></div>`;
                fileData.diffElements.push(createChildBalloon('Codigo Substituído', compareHtml, compareSnippetHtml, snippetOriginalText, snippetNewText, fileName, currentSessionTools, fullOriginalText, fullNewText, deletedLines, addedLines, origToMod, modToOrig));
            } else if (hasDeletions && !hasAdditions) {
                fileData.diffElements.push(createChildBalloon('Codigo Removido', originalHtml, snippetOriginalHtml, snippetOriginalText, null, fileName, currentSessionTools, fullOriginalText, fullNewText, deletedLines, addedLines, origToMod, modToOrig));
            } else if (!hasDeletions && hasAdditions) {
                const tituloNovo = data.actionType === 'created' ? 'Módulo Novo' : 'Codigo Novo';
                fileData.diffElements.push(createChildBalloon(tituloNovo, newHtml, snippetNewHtml, null, snippetNewText, fileName, currentSessionTools, fullOriginalText, fullNewText, deletedLines, addedLines, origToMod, modToOrig));
            }
        }
    }
    if (isNewFile) {
        currentGroupBalloon.files.push(fileData);
    }
    sincronizarArquivosEmTempoReal(currentGroupBalloon, fileData, isNewFile);
    if (currentLogsList) currentLogsList.scrollTop = 0;
}
function restaurarImagensDoTurno() {
    const ultimas = window.lastUserImages;
    window.lastUserImages = null;
    if (!ultimas || ultimas.length === 0) return;
    state.attachedImages = ultimas;
    renderImagePreviews();
}

async function tratar_cancel() {
    resetTurnUI();
    atualizarTravaDoEnvio();
    _pararPlanoEmCurso(currentPlanContainer);
    restaurarImagensDoTurno();
    currentAIMessageDiv = null;
    currentGroupBalloon = null;
    currentGroupFiles = [];
    currentSessionTools = [];
    currentSessionThoughts = [];
    currentSessionQuestions = [];
    currentSessionAiResponse = '';
    currentSessionPlano = [];
    currentSessionPlanoTotal = 0;
}
async function tratar_done(data) {
    pararAutosaveDoTurno();
    let resolverFimDoTurno = null;
    window.__axioFimDoTurno = new Promise((resolve) => { resolverFimDoTurno = resolve; });
    const avisoDeReinicio = data && data.reinicio_pendente ? String(data.reinicio_pendente) : '';
    window.__axioReinicioPendente = avisoDeReinicio;
    if (avisoDeReinicio) {
        lblStatus.textContent = avisoDeReinicio;
    } else if (!window.lastStatusError) {
        lblStatus.textContent = 'Aguardando instrução';
    }
    lblExecuting.textContent = '';
    lblExecuting.classList.remove('animate-pulse');
    _pararPlanoEmCurso(currentPlanContainer);
    state.isGenerating = false;
    state.currentTurnId = null;
    const areaDoTurno = state.areaDoTurnoDoEstado;
    state.areaDoTurnoDoEstado = '';
    resetSendButton();
    setLogsLoading(false);
    atualizarTravaDoEnvio();
    if (_balaoValido()) {
        currentGroupBalloon.timeSpan.textContent = currentGroupBalloon.timestamp;
        const inicioRealDoTurno = epochDeId(currentGroupBalloon.turnId)
            || window.currentRoundStartedAt
            || epochDeId(currentGroupBalloon.id);
        const inicioPlausivel = inicioRealDoTurno >= 1577836800000 && inicioRealDoTurno <= Date.now() + 60000;
        if (inicioPlausivel) {
            currentGroupBalloon.duration = Math.max(0, Date.now() - inicioRealDoTurno);
        } else if (!(Number(currentGroupBalloon.duration) > 0)) {
            currentGroupBalloon.duration = 0;
        }
        currentGroupBalloon.titleSpan.innerHTML = roundMetaHtml(currentGroupBalloon);
        currentGroupBalloon.titleSpan.className = 'text-[11px] text-[var(--text-mutado)] truncate leading-tight pr-6';
        if (currentGroupBalloon.spinner) currentGroupBalloon.spinner.classList.add('hidden');
        if (!(state.currentTurnLogs || []).includes(currentGroupBalloon)) {
            const mesmaVolta = state.currentTurnLogs.findIndex((g) => g && currentGroupBalloon.turnId && g.turnId === currentGroupBalloon.turnId);
            if (mesmaVolta >= 0) state.currentTurnLogs[mesmaVolta] = currentGroupBalloon;
            else state.currentTurnLogs.push(currentGroupBalloon);
        }
    }
    if (currentGroupBalloon && currentGroupBalloon.__hidratando) {
        try { await currentGroupBalloon.__hidratando; } catch (e) { /* a gravacao segue com o que houver */ }
    }
    const salvoDoTurno = await saveCurrentTurnSession(areaDoTurno);
    if (currentGroupBalloon) {
        if (salvoDoTurno && salvoDoTurno.commit && !currentGroupBalloon.commit) currentGroupBalloon.commit = salvoDoTurno.commit;
        if (salvoDoTurno && salvoDoTurno.commit_nome && !currentGroupBalloon.commitNome) currentGroupBalloon.commitNome = salvoDoTurno.commit_nome;
        registarSalvoLocal(currentGroupBalloon);
        if (currentGroupBalloon.titleSpan) currentGroupBalloon.titleSpan.innerHTML = roundMetaHtml(currentGroupBalloon);
    }
    atualizarMetaDosCardsDoHistorico();
    try {
        await sincronizarLogsComHistorico();
    } catch (erroDeSincronia) {
        console.error('Falha ao sincronizar os cards no fim do turno:', erroDeSincronia);
    }
    if (window.pendingContextClear) {
        window.pendingContextClear = false;
        try {
            await fetch('/api/clear_context', { method: 'POST', __area: areaDoTurno || undefined });
        } catch (e) { console.error(e); }
    }

    (async () => {
        try {
            await fetchSessionHistoryData();
            prefetchSessionDetails();
        } catch (e) {
            console.error('Erro ao atualizar cache do histórico:', e);
        }
    })();
    state.currentTurnLogs = [];
    state.currentTurnSummary = '';
    currentAIMessageDiv = null;
    currentGroupBalloon = null;
    currentGroupFiles = [];
    currentSessionTools = [];
    currentSessionThoughts = [];
    currentSessionQuestions = [];
    currentSessionAiResponse = '';
    currentSessionPlano = [];
    currentSessionPlanoTotal = 0;
    window.pendingUserQuestion = null;
    window.currentAIMessageDiv = null;
    window.currentGroupBalloon = null;
    guardarConversa();
    if (resolverFimDoTurno) {
        resolverFimDoTurno();
        window.__axioFimDoTurno = null;
    }
    if (data && data.reiniciar) {
        window.__axioReinicioPendente = '';
        lblStatus.textContent = 'Reiniciando a interface — a conversa continua aqui.';
        reiniciarAInterface();
    }
}

function _esperarOGuardaDoFimDoTurno() {
    return new Promise((resolve) => {
        const limite = Date.now() + 300000;
        const espiar = () => {
            const fim = window.__axioFimDoTurno;
            if (fim && typeof fim.then === 'function') {
                Promise.resolve(fim).then(() => resolve(), () => resolve());
                return;
            }
            if (!state.isGenerating) {
                resolve();
                return;
            }
            if (Date.now() > limite) {
                resolve();
                return;
            }
            setTimeout(espiar, 150);
        };
        espiar();
    });
}

function tratar_reinicio_da_interface() {
    window.__axioReinicioPendente = '';
    lblStatus.textContent = 'Guardando a rodada antes de reiniciar…';
    _esperarOGuardaDoFimDoTurno().then(() => {
        lblStatus.textContent = 'Reiniciando a interface — a conversa continua aqui.';
        setTimeout(() => reiniciarAInterface(), 300);
    });
}

function _rotuloDaFerramenta(nome) {
    return String(nome || '').replace(/^tool_/, '').replace(/_/g, ' ');
}

function limparFaixaDeAgentes() {
    const faixa = document.getElementById('agentes-faixa');
    if (!faixa) return;
    faixa.innerHTML = '';
    faixa.hidden = true;
    window._agentesInicio = 0;
    window._agentesLeva = '';
    _sincronizarSecaoDeAgentes();
}

function _sincronizarSecaoDeAgentes() {
    const faixa = document.getElementById('agentes-faixa');
    const secao = document.getElementById('context-popup-agentes');
    const contador = document.getElementById('context-usage-agentes');
    const ligado = !!state.multiAgentes;
    const itens = faixa ? faixa.querySelectorAll('.agente-item').length : 0;
    if (contador) {
        contador.hidden = !ligado;
        if (ligado) contador.textContent = String(itens + 1);
        contador.classList.toggle('context-usage-agentes-ativo', ligado && itens > 0);
    }
    if (secao) secao.hidden = !ligado || itens === 0;
}

const _btnMultiAgentes = document.getElementById('btn-multi-agentes');
if (_btnMultiAgentes) {
    _btnMultiAgentes.addEventListener('click', () => setTimeout(_sincronizarSecaoDeAgentes, 0));
}
_sincronizarSecaoDeAgentes();

function _itensDaLuva(faixa, leva) {
    const todos = [...faixa.querySelectorAll('.agente-item')];
    if (!leva) return todos.filter((i) => !i.dataset.leva);
    return todos.filter((i) => i.dataset.leva === leva);
}

function _resumoDaLuva(faixa, leva) {
    const resumos = [...faixa.querySelectorAll('.agentes-resumo')];
    if (!leva) return resumos.find((r) => !r.dataset.leva) || null;
    return resumos.find((r) => r.dataset.leva === leva) || null;
}

function _resumirLevaDeAgentes(faixa, leva) {
    const itens = _itensDaLuva(faixa, leva);
    if (!itens.length) return;
    const vivos = itens.filter((i) => i.dataset.estado !== 'concluiu' && i.dataset.estado !== 'falhou');
    if (vivos.length) {
        const resumoVivo = _resumoDaLuva(faixa, leva);
        if (resumoVivo) resumoVivo.remove();
        return;
    }
    const falharam = itens.filter((i) => i.dataset.estado === 'falhou').length;
    const segundos = window._agentesInicio
        ? ((performance.now() - window._agentesInicio) / 1000).toFixed(1)
        : '';
    let resumo = _resumoDaLuva(faixa, leva);
    if (!resumo) {
        resumo = document.createElement('span');
        resumo.className = 'agentes-resumo';
        faixa.appendChild(resumo);
    }
    if (leva) resumo.dataset.leva = leva;
    const quantos = itens.length === 1 ? '1 agente' : `${itens.length} agentes`;
    let texto = segundos ? `${quantos} · ${segundos}s` : quantos;
    if (falharam) texto += ` · ${falharam} falhou${falharam === 1 ? '' : 'ram'}`;
    resumo.textContent = texto;
}

function _gruposDaLuva(faixa) {
    const grupos = new Map();
    [...faixa.childNodes].forEach((el) => {
        if (!el || !el.classList) return;
        const item = el.classList.contains('agente-item');
        const resumo = el.classList.contains('agentes-resumo');
        if (!item && !resumo) return;
        const chave = el.dataset ? (el.dataset.leva || '') : '';
        if (!grupos.has(chave)) grupos.set(chave, { itens: [], resumos: [] });
        const grupo = grupos.get(chave);
        if (item) grupo.itens.push(el);
        else grupo.resumos.push(el);
    });
    return grupos;
}

function _comporFaixaDeAgentes(faixa) {
    if (!faixa) return;
    [...faixa.querySelectorAll('.agentes-separador')].forEach((s) => s.remove());
    const grupos = _gruposDaLuva(faixa);
    const chaves = [...grupos.keys()];
    const comItens = chaves.filter((k) => grupos.get(k).itens.length > 0);
    const orfaos = chaves.filter((k) => grupos.get(k).itens.length === 0);
    // O fio existe so ENTRE duas levas: nasce quando ja ha uma leva desenhada,
    // nunca antes da primeira (senao aparecia a risca acima do titulo Multi Agentes).
    let levasDesenhadas = 0;
    comItens.forEach((chave) => {
        const grupo = grupos.get(chave);
        if (levasDesenhadas > 0) {
            const separador = document.createElement('hr');
            separador.className = 'agentes-separador';
            if (chave) separador.dataset.leva = chave;
            faixa.appendChild(separador);
        }
        grupo.itens.forEach((i) => faixa.appendChild(i));
        grupo.resumos.forEach((r) => faixa.appendChild(r));
        levasDesenhadas += 1;
    });
    orfaos.forEach((chave) => {
        grupos.get(chave).resumos.forEach((r) => faixa.appendChild(r));
    });
}

function tratar_agente(data) {
    const faixa = document.getElementById('agentes-faixa');
    if (!faixa) return;
    const nome = String(data.nome || 'agente');
    const estado = String(data.estado || '');

    const leva = String(data.leva || data.turn_id || '');
    if (leva && leva !== window._agentesLeva) {
        const anterior = window._agentesLeva;
        if (anterior) _resumirLevaDeAgentes(faixa, anterior);
        window._agentesLeva = leva;
        window._agentesInicio = performance.now();
    } else if (!leva && estado === 'a comecar') {
        const antigos = [...faixa.querySelectorAll('.agente-item')];
        const todosParados = antigos.length > 0 && antigos.every(
            (i) => i.dataset.estado === 'concluiu' || i.dataset.estado === 'falhou'
        );
        if (!antigos.length || todosParados) {
            faixa.innerHTML = '';
            window._agentesInicio = performance.now();
        }
    }

    let item = _itensDaLuva(faixa, leva).find((i) => i.dataset.agente === nome);
    if (!item) {
        item = document.createElement('span');
        item.className = 'agente-item';
        item.dataset.agente = nome;
        if (leva) item.dataset.leva = leva;
        item.innerHTML = '<span class="agente-ponto" aria-hidden="true"></span>'
            + '<span class="agente-nome"></span>'
            + '<span class="agente-acao"></span>'
            + '<span class="agente-modelo"></span>';
        faixa.appendChild(item);
    }

    item.dataset.estado = estado;
    item.querySelector('.agente-nome').textContent = nome;

    let acao = 'a pensar';
    if (data.acao) acao = _rotuloDaFerramenta(data.acao);
    else if (estado === 'concluiu') acao = 'concluiu';
    else if (estado === 'falhou') acao = 'falhou';
    item.querySelector('.agente-acao').textContent = acao;

    if (data.modelo) item.querySelector('.agente-modelo').textContent = data.modelo;

    faixa.hidden = false;
    _resumirLevaDeAgentes(faixa, leva || window._agentesLeva || '');
    _comporFaixaDeAgentes(faixa);
    _sincronizarSecaoDeAgentes();
}

async function tratar_agentes_entregues(data) {
    const quantos = Number(data && data.quantos) || 0;
    const rotulo = quantos === 1
        ? '1 agente entregou o resumo'
        : `${quantos} agentes entregaram o resumo`;
    addMessage('system', `${rotulo} - ja esta na fila, leio entre duas chamadas.`);
}

function _estadoDosAgentes() {
    const faixa = document.getElementById('agentes-faixa');
    return {
        html: faixa ? faixa.innerHTML : '',
        escondida: faixa ? !!faixa.hidden : true,
        leva: window._agentesLeva || '',
        inicio: Number(window._agentesInicio) || 0,
    };
}

function _aplicarEstadoDosAgentes(foto) {
    const faixa = document.getElementById('agentes-faixa');
    if (!faixa) return;
    const dados = foto || {};
    faixa.innerHTML = dados.html || '';
    faixa.hidden = dados.escondida !== false;
    window._agentesLeva = dados.leva || '';
    window._agentesInicio = dados.inicio || 0;
    _comporFaixaDeAgentes(faixa);
    _sincronizarSecaoDeAgentes();
}

window.__axioEstadoDosAgentes = { ler: _estadoDosAgentes, por: _aplicarEstadoDosAgentes };

const HANDLERS = {
    status: tratar_status,
    agente: tratar_agente,
    agentes_entregues: tratar_agentes_entregues,
    executing: tratar_executing,
    tool_used: tratar_tool_used_ai_thought,
    ai_thought: tratar_tool_used_ai_thought,
    tool_sources: tratar_tool_sources,
    metrics: tratar_metrics,
    context_usage: tratar_context_usage,
    context_limit: tratar_context_limit,
    workspace_activate: tratar_workspace_activate,
    process_started: tratar_process_started,
    process_finished: tratar_process_finished,
    ai_question: tratar_ai_question,
    plan_started: tratar_plan_started,
    plan_updated: tratar_plan_updated,
    plan_step_added: tratar_plan_step_added,
    ai_response: tratar_ai_response,
    undo_changed: tratar_undo_changed,
    action_diff: tratar_action_diff,
    cancel: tratar_cancel,
    done: tratar_done,
    error: tratar_error,
    instrucao_lida: tratar_instrucao_lida,
    despertador: tratarDespertador,
    persistente: tratarPersistente,
    reinicio_da_interface: tratar_reinicio_da_interface,
    turno_em_curso: tratar_turno_em_curso,
};

function resetEstadoDoTurno() {
    limparFaixaDeAgentes();
    limparPersistenteDaRodada();
    currentAIMessageDiv = null;
    currentGroupBalloon = null;
    currentGroupFiles = [];
    currentSessionTools = [];
    currentSessionThoughts = [];
    currentSessionQuestions = [];
    currentSessionAiResponse = '';
    currentSessionPlano = [];
    currentSessionPlanoTotal = 0;
    wsProcessosIA.clear();
    wsAutoMostrado = false;
}

function estadoDoTurno() {
    return {
        aiDiv: currentAIMessageDiv,
        balao: currentGroupBalloon,
        arquivos: currentGroupFiles.slice(),
        ferramentas: currentSessionTools.slice(),
        pensamentos: currentSessionThoughts.slice(),
        perguntas: currentSessionQuestions.slice(),
        resposta: currentSessionAiResponse,
        plano: currentSessionPlano.slice(),
        planoTotal: currentSessionPlanoTotal,
        processos: Array.from(wsProcessosIA),
        autoMostrado: wsAutoMostrado,
        ultimaDiv: window.lastUserMessageDiv || null,
        ultimoTexto: window.lastUserMessageText || '',
        pergunta: window.pendingUserQuestion || null,
        inicio: window.currentRoundStartedAt || 0,
    };
}

function aplicarEstadoDoTurno(estado) {
    const e = estado || {};
    currentAIMessageDiv = e.aiDiv || null;
    currentGroupBalloon = (e.balao && e.balao.id && e.balao.timeSpan && e.balao.titleSpan)
        ? e.balao : null;
    window.currentActiveLogGroup = currentGroupBalloon;
    window.currentGroupBalloon = currentGroupBalloon;
    currentGroupFiles = Array.isArray(e.arquivos) ? e.arquivos.slice() : [];
    currentSessionTools = Array.isArray(e.ferramentas) ? e.ferramentas.slice() : [];
    currentSessionThoughts = Array.isArray(e.pensamentos) ? e.pensamentos.slice() : [];
    currentSessionQuestions = Array.isArray(e.perguntas) ? e.perguntas.slice() : [];
    currentSessionAiResponse = e.resposta || '';
    currentSessionPlano = Array.isArray(e.plano) ? e.plano.slice() : [];
    currentSessionPlanoTotal = e.planoTotal || 0;
    wsProcessosIA.clear();
    (e.processos || []).forEach(p => wsProcessosIA.add(p));
    wsAutoMostrado = !!e.autoMostrado;
    window.lastUserMessageDiv = e.ultimaDiv || null;
    window.lastUserMessageText = e.ultimoTexto || '';
    window.pendingUserQuestion = e.pergunta || null;
    window.currentRoundStartedAt = e.inicio || 0;
}

window.__axioEstadoDoTurno = { ler: estadoDoTurno, por: aplicarEstadoDoTurno };


    function addMessage(role, text) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${role}`;
        let prefix = '';
        if (role === 'ai') {
            const agentName = 'Axio Coder';
            const agentColor = 'text-[var(--oliva)]';
            prefix = `<div class="flex items-center gap-2 mb-1"><span class="${agentColor} font-bold cursor-pointer hover:underline" onclick="event.stopPropagation(); const logId = this.closest('.message').dataset.logId; if(logId) { const log = window.sessionLogsData.find(l => l.id === logId); if(log) { if(document.getElementById('panel-log-session').classList.contains('panel-col-closed')) document.getElementById('btn-open-log').click(); setTimeout(() => log.domElement.click(), 100); } }" title="Ver análise desta resposta">${agentName}</span><button class="btn-copy-msg text-[var(--text-mutado)] hover:text-[var(--text-branco)] transition-colors" title="Copiar mensagem"><svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg></button></div>`;
        }
        msgDiv._textoOriginal = text;
        if (role === 'ai' || role === 'user') {
            msgDiv.innerHTML = prefix + formatMessage(text, role === 'user');
            msgDiv.querySelectorAll('pre code').forEach((block) => {
                if (typeof hljs !== 'undefined') hljs.highlightElement(block);
            });
            attachCodeBlockListeners(msgDiv);
        } else {
            msgDiv.textContent = text;
        }
        if (role === 'user') {
            chatInnerLeft.appendChild(msgDiv);
            chatContainerLeft.scrollTop = chatContainerLeft.scrollHeight;
        } else {
            chatInnerRight.appendChild(msgDiv);
            chatContainerRight.scrollTop = chatContainerRight.scrollHeight;
        }
        reavaliarBuscaChat();
        return msgDiv;
    }

    const SAIDA_CONVERSA = 300;

    function limparConversa() {
        esquecerConversa();
        const paineis = [
            [chatInnerLeft, chatContainerLeft],
            [chatInnerRight, chatContainerRight],
        ].filter(par => par[0] && par[0].children.length);
        if (!paineis.length) return false;
        const saidas = paineis.map(par => {
            const nos = Array.from(par[0].children);
            nos.forEach(no => no.classList.add('conversa-saindo'));
            return { nos, rolagem: par[1] };
        });
        currentAIMessageDiv = null;
        currentPlanContainer = null;
        window.currentAIMessageDiv = null;
        setTimeout(() => {
            saidas.forEach(saida => {
                saida.nos.forEach(no => no.remove());
                if (saida.rolagem) saida.rolagem.scrollTop = 0;
            });
        }, SAIDA_CONVERSA);
        return true;
    }

    function attachCodeBlockListeners(container) {
        const originalCodeIcon = `<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>`;
        container.querySelectorAll('.copy-code-btn').forEach(btn => {
            if (btn.dataset.listenerAttached) return;
            btn.dataset.listenerAttached = 'true';
            btn.addEventListener('click', (e) => {
                e.stopPropagation();
                const codeBlock = btn.closest('.code-block-container').querySelector('code');
                if (codeBlock) {
                    navigator.clipboard.writeText(codeBlock.textContent);
                    btn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4 text-[var(--oliva)]" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" /></svg>`;
                    setTimeout(() => { btn.innerHTML = originalCodeIcon; }, 2000);
                }
            });
        });
    }
    function countLines(text) {
        if (!text) return 0;
        const parts = text.split('\n');
        if (parts.length && parts[parts.length - 1] === '') parts.pop();
        return parts.length;
    }
    
    


    function setStopButton() {
        if (btnSend) {
            btnSend.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor"><rect x="3" y="3" width="14" height="14" rx="2" /></svg>`;
            btnSend.classList.remove('opacity-50', 'cursor-default');
        }
        if (inputText && !inputText.disabled) {
            inputText.placeholder = 'Instrução ao vivo: escreva e dê Enter';
        }
    }

