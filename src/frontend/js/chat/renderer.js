import { vistaDe } from './colunas.js';
import { renderGitPanel, sincronizarBotaoEnvio, podeRestaurar, restaurarTarefa } from './git_panel.js';
import {
    chatContainerLeft,
    chatContainerRight,
    inputFooter,
    inputFooterInner,
    inputText,
    btnSend,
    btnPlus,
    plusMenu,
    btnOpenLog,
    btnModeSelect,
    modeSubmenu,
    btnAiSelect,
    aiSubmenu,
    panelLogSession,
    btnCloseLogSession,
    btnDockLogSession,
    btnDockFiles,
    btnDockCode,
    btnSessionHistory,
    btnHistorySearch,
    panelCol2,
    panelCol3,
    codeViewContainer,
    btnCloseCol2,
    btnCloseCol2History,
    btnCloseCol3History,
    btnShowTools,
    btnShowThoughts,
    btnShowQuestion,
    btnShowToolsHistory,
    btnShowThoughtsHistory,
    btnShowQuestionHistory,
    btnShowGitHistory,
    btnGitDoc,
    btnGitEnviarHistory,
    btnWorkspace,
    btnEditor,
    terminalMode,
    btnCopyThoughts,
    btnCopyTools,
    btnCopyToolsHistory,
    btnUndo,
    btnRedo,
    lblUndoCount,
    lblRedoCount,
    btnEyeDiff,
    restoreConfirmPopup,
    btnCancelRestore,
    btnConfirmRestoreYes,
    contextUsage,
    contextUsageLabel,
    contextUsagePopup,
    contextSessaoFill,
    confirmClearContextPopup,
    btnCancelClearContext,
    btnClearContextSemSalvar,
    btnConfirmClearContext,
    alertPopup,
    alertPopupContent,
    btnCloseAlert,
    confirmPopup,
    btnConfirmOk,
    btnConfirmCancel,
    editorView,
    wrap,
    settingsModal,
    chatMode,
    glossaryChip,
    btnProjectInfo,
    btnProjectNotes,
    btnNotesAdd,
    btnNotesWand,
    btnCloseProjectInfo,
    inspectTooltip,
    btnSettings,
    inputVertexKey,
    vertexJsonInput,
    inputDeepseekKey,
    inputGeminiKey,
    inputTavilyKey,
    btnDeepseekToggle,
    btnGeminiToggle,
    btnRevealKeys,
    btnVertexClear
} from './dom.js';
import { state } from './state.js';
import { svgDoPonto, svgDoAviao } from './icones.js';
import { atualizarBotoesUndoRedo, atualizarIconeOlho, executarUndoRedo, marcarLinhasAlteradas, normalizeFsPath, restaurarPastaSelecionada, rolarParaDestaque } from './files.js';
import { preloadSessionHistory, toggleSessionHistory } from './historico/painel.js';
import { toggleHistorySearchInline } from './historico/busca.js';
import { registrarRepinturaCol3 } from './historico/acoes.js';
import { registrarRestauroDaTarefa, registrarSincronizacaoDoEnvio } from './historico/cards.js';
import { closeRestoreConfirmPopup, performSessionRestore } from './historico/restauro.js';
import { atualizarHintInspect, avancarItemInspect, desativarInspect, esconderInspectTooltip, executarItemInspect, ligarInspectAoMenu, renderizarInspect, selecionarItemInspect, suprimirTooltipNativo } from './inspect.js';
import { closeCol3, closeHistory, closeHistoryPanel, closeLogDock, closePanelCol, isHistoryOpen, isLogDockOpen, openLogDock, openLogDockInWorkspace, syncCopyButtons, syncDocTopBar, toggleLogColumn } from './layout.js';
import { renderThoughts, renderTools, sendMessage, showQuestionPanel, sortToolArgsKeys, startSSE } from './messages.js';
import { atenderPedido, pedidoPendente } from './pills.js';
import { restaurarConversa } from './conversa_viva.js';
import { abrirMemoriaDeContexto, aplicarEstadoReveal, aplicarEstadoToggleDeepseek, aplicarEstadoToggleGemini, aplicarEstadoToggleVertex, atualizarBotaoLimparVertex, closeSettingsModal, limparErroDeepseek, limparErroGemini, mostrarErroDeepseek, mostrarErroGemini, openSettingsModal, salvarConfiguracoes, validarChaveDeepseek, validarChaveStudio } from './settings.js';
import { apagarContextoSemSalvar, applyGlossaryChip, clearContextMemory, closeClearContextPopup, confirmarEscolha, contextPopupVisivel, esconderChip, esconderIconTooltip, fecharConfirmPopup, loadGlossary, mostrarIconTooltip, posicionarContextUsageUI, posicionarIconTooltip, recolherContextPopup, renderCurrentSessionLogs, resizeChatInput, showAlert, showGlossaryChip, syncMenuIcons, syncWorkspaceTopBar, toggleWorkspaceView } from './ui.js';
import { abrirCamada, camadaSuspensa, fecharCamada, houveRestauracaoRecente, registrarCamada } from './camadas.js';
import { copiarTexto } from './clipboard.js';
import { abrirProjetoInfo, fecharProjetoInfo, projetoInfoAberto } from './projeto.js';
import { alternarCamadaNotas, criarNota, traduzirNota } from './projeto_notas.js';
import './menu_conversa.js';
import './busca_chat.js';

    let rodapeEscondido = false;
    chatContainerLeft.addEventListener('scroll', () => {
        const currentScrollTop = chatContainerLeft.scrollTop;
        const distanciaDoFundo = chatContainerLeft.scrollHeight - currentScrollTop - chatContainerLeft.clientHeight;
        if (currentScrollTop < state.lastScrollTop - 4 && distanciaDoFundo > 120) rodapeEscondido = true;
        else if (distanciaDoFundo < 24) rodapeEscondido = false;
        const opacidade = rodapeEscondido ? '0' : '1';
        if (inputFooter.style.opacity !== opacidade) inputFooter.style.opacity = opacidade;
        inputFooterInner.style.pointerEvents = rodapeEscondido ? 'none' : 'auto';
        state.lastScrollTop = currentScrollTop;
    });
    
    const modeOptions = document.querySelectorAll('.mode-option');
    const aiOptions = document.querySelectorAll('.ai-option');

    const cliqueEmOutraCamada = (alvo) => {
        if (!alvo || typeof alvo.closest !== 'function') return false;
        if (btnPlus && (btnPlus.contains(alvo) || (plusMenu && plusMenu.contains(alvo)))) return true;
        return !!alvo.closest('#btn-despertador-icone, .despertador-linha, .despertador-barra');
    };

    if (btnPlus && plusMenu) {
        let plusQuerAberto = false;
        const esconderPlus = () => {
            plusMenu.classList.remove('menu-open');
            if (modeSubmenu) modeSubmenu.classList.remove('menu-open');
            if (aiSubmenu) aiSubmenu.classList.remove('menu-open');
        };
        registrarCamada('plus', {
            aberta: () => plusQuerAberto,
            mostrar: () => plusMenu.classList.add('menu-open'),
            esconder: esconderPlus
        });
        btnPlus.addEventListener('click', (e) => {
            e.stopPropagation();
            if (plusQuerAberto && camadaSuspensa('plus')) {
                abrirCamada('plus');
                return;
            }
            if (plusQuerAberto) {
                plusQuerAberto = false;
                fecharCamada('plus');
                return;
            }
            plusQuerAberto = true;
            if (glossaryChip) glossaryChip.classList.remove('balao-visible');
            if (contextUsageLabel) contextUsageLabel.classList.remove('balao-visible');
            abrirCamada('plus');
        });

        document.addEventListener('click', (e) => {
            if (!plusQuerAberto) return;
            if (plusMenu.contains(e.target) || btnPlus.contains(e.target)) return;
            plusQuerAberto = false;
            fecharCamada('plus');
        });
    }
    const areaDasOpcoes = () => {
        if (typeof window.__axioAreaAtiva === 'function') return window.__axioAreaAtiva() || 'principal';
        try {
            const guardado = JSON.parse(localStorage.getItem('axio-workspaces') || '{}');
            return guardado.ativa || 'principal';
        } catch (err) {
            return 'principal';
        }
    };
    const lerOpcaoDaArea = (nome, padrao) => {
        try {
            const proprio = localStorage.getItem(`${nome}:${areaDasOpcoes()}`);
            if (proprio !== null) return proprio;
            const global = localStorage.getItem(nome);
            return global !== null ? global : padrao;
        } catch (err) {
            return padrao;
        }
    };
    const guardarOpcaoDaArea = (nome, valor) => {
        try { localStorage.setItem(`${nome}:${areaDasOpcoes()}`, valor); } catch (err) {}
    };
    let pintarMulti = () => {};
    const btnMultiAgentes = document.getElementById('btn-multi-agentes');
    if (btnMultiAgentes) {
        pintarMulti = () => {
            btnMultiAgentes.classList.toggle('aceso', !!state.multiAgentes);
            btnMultiAgentes.title = state.multiAgentes
                ? 'Multi Agentes: ligado'
                : 'Multi Agentes: desligado';
        };
        state.multiAgentes = lerOpcaoDaArea('axio-multi-agentes', '0') === '1';
        pintarMulti();
        btnMultiAgentes.addEventListener('click', (e) => {
            e.stopPropagation();
            state.multiAgentes = !state.multiAgentes;
            guardarOpcaoDaArea('axio-multi-agentes', state.multiAgentes ? '1' : '0');
            pintarMulti();
            if (plusMenu) plusMenu.classList.remove('menu-open');
        });
    }

    const btnModoPersistente = document.getElementById('btn-modo-persistente');
    if (btnModoPersistente) {
        const areaDoPersistente = () => {
            if (typeof window.__axioAreaAtiva === 'function') return window.__axioAreaAtiva() || 'principal';
            try {
                const guardado = JSON.parse(localStorage.getItem('axio-workspaces') || '{}');
                return guardado.ativa || 'principal';
            } catch (err) {
                return 'principal';
            }
        };
        const chaveDoPersistente = (area) => 'axio-modo-persistente:' + (area || 'principal');
        const lerPersistente = () => {
            try { return localStorage.getItem(chaveDoPersistente(areaDoPersistente())) === '1'; } catch (err) { return false; }
        };
        const pintarPersistente = () => {
            btnModoPersistente.classList.toggle('aceso', !!state.persistente);
            btnModoPersistente.title = state.persistente
                ? 'Modo persistente: ligado neste projeto — continua sozinho ate a missao terminar'
                : 'Modo persistente: desligado neste projeto';
        };
        state.persistente = lerPersistente();
        pintarPersistente();
        btnModoPersistente.addEventListener('click', (e) => {
            e.stopPropagation();
            state.persistente = !state.persistente;
            try { localStorage.setItem(chaveDoPersistente(areaDoPersistente()), state.persistente ? '1' : '0'); } catch (err) {}
            pintarPersistente();
            if (plusMenu) plusMenu.classList.remove('menu-open');
        });
        const sincronizarPersistente = () => {
            state.persistente = lerPersistente();
            pintarPersistente();
        };
        document.addEventListener('workspace:mudou', sincronizarPersistente);
        document.addEventListener('workspace:fechada', sincronizarPersistente);
    }

    let pintarModo = () => {};
    if (btnModeSelect && modeSubmenu) {
        pintarModo = () => {
            modeOptions.forEach(opt => {
                opt.classList.toggle('text-[var(--oliva)]', opt.dataset.mode === state.currentMode);
            });
            const escolhido = [...modeOptions].find(opt => opt.dataset.mode === state.currentMode);
            btnModeSelect.title = `Modo de Operação: ${escolhido ? escolhido.textContent : state.currentMode}`;
        };
        state.currentMode = lerOpcaoDaArea('axio-modo-operacao', 'auto');
        btnModeSelect.addEventListener('click', (e) => {
            e.stopPropagation();
            modeSubmenu.classList.toggle('menu-open');
            if (aiSubmenu) aiSubmenu.classList.remove('menu-open');
        });
        modeOptions.forEach(option => {
            option.addEventListener('click', (e) => {
                state.currentMode = e.target.dataset.mode;
                guardarOpcaoDaArea('axio-modo-operacao', state.currentMode);
                modeSubmenu.classList.remove('menu-open');
                plusMenu.classList.remove('menu-open');
                pintarModo();
            });
        });
        pintarModo();
    }
    let pintarModelo = () => {};
    if (btnAiSelect && aiSubmenu) {
        pintarModelo = () => {
            aiOptions.forEach(opt => {
                opt.classList.toggle('text-[var(--oliva)]', opt.dataset.model === state.selectedModel);
            });
            const escolhido = [...aiOptions].find(opt => opt.dataset.model === state.selectedModel);
            btnAiSelect.title = `Seleção da IA: ${escolhido ? escolhido.textContent : state.selectedModel}`;
        };
        state.selectedModel = lerOpcaoDaArea('axio-selected-model', 'deepseek');
        btnAiSelect.addEventListener('click', (e) => {
            e.stopPropagation();
            aiSubmenu.classList.toggle('menu-open');
            if (modeSubmenu) modeSubmenu.classList.remove('menu-open');
        });
        aiOptions.forEach(option => {
            option.addEventListener('click', (e) => {
                state.selectedModel = e.target.dataset.model;
                guardarOpcaoDaArea('axio-selected-model', state.selectedModel);
                aiSubmenu.classList.remove('menu-open');
                plusMenu.classList.remove('menu-open');
                pintarModelo();
            });
        });
        pintarModelo();
    }
    const sincronizarOpcoesDaArea = () => {
        state.multiAgentes = lerOpcaoDaArea('axio-multi-agentes', '0') === '1';
        state.selectedModel = lerOpcaoDaArea('axio-selected-model', 'deepseek');
        state.currentMode = lerOpcaoDaArea('axio-modo-operacao', 'auto');
        pintarMulti();
        pintarModelo();
        pintarModo();
    };
    document.addEventListener('workspace:mudou', sincronizarOpcoesDaArea);
    document.addEventListener('workspace:fechada', sincronizarOpcoesDaArea);
    if (btnWorkspace) {
        btnWorkspace.addEventListener('click', () => {

            const vaiAbrirTerminal = terminalMode && terminalMode.classList.contains('hidden');
            if (vaiAbrirTerminal) recolherPaineisLaterais();
            toggleWorkspaceView();
        });
    }
    if (btnEditor) {
        btnEditor.addEventListener('click', () => {
            const wsOpen = terminalMode && !terminalMode.classList.contains('hidden');
            const ponte = window.WorkspaceView;
            const view = (ponte && typeof ponte.getView === 'function') ? ponte.getView() : 'chat';
            if (view === 'chat') {
                closePanelCol(panelCol2);
                closeCol3();
                openLogDock();
                if (ponte && typeof ponte.abrirDoc === 'function') ponte.abrirDoc();
            } else {
                if (ponte && typeof ponte.alternarDoc === 'function') ponte.alternarDoc();
                if (!wsOpen && ponte && typeof ponte.setActive === 'function') ponte.setActive(false);
            }
        });
    }

    function pintarBotoesCol3(botoes, ativo, vista) {
        Object.keys(botoes).forEach(tipo => {
            _botoesDoTipo(botoes[tipo]).forEach(b => {
                b.classList.toggle('text-[var(--oliva)]', tipo === ativo);
                b.classList.toggle('text-[var(--text-mutado)]', tipo !== ativo);
            });
        });
        syncCopyButtons(vista, ativo);
    }
    function _botoesDoTipo(valor) {
        return (Array.isArray(valor) ? valor : [valor]).filter(Boolean);
    }
    function alternarPainelCol3(tipo, vista, botoes) {
        if (!vista) return;
        const ativo = tipo === 'thoughts' ? state.isShowingThoughts
            : tipo === 'question' ? state.isShowingQuestions
            : tipo === 'git' ? state.isShowingGit
            : state.isShowingTools;
        if (ativo && vista.col3Aberta()) {
            state.isShowingThoughts = false;
            state.isShowingQuestions = false;
            state.isShowingTools = false;
            state.isShowingGit = false;
            vista.fecharCol3();
            pintarBotoesCol3(botoes, null, vista);
            return;
        }
        vista.abrirCol3();
        state.isShowingThoughts = tipo === 'thoughts';
        state.isShowingQuestions = tipo === 'question';
        state.isShowingTools = tipo === 'tools';
        state.isShowingGit = tipo === 'git';
        syncDocTopBar();
        if (tipo === 'question') {
            showQuestionPanel(window.currentActiveLogGroup || {}, vista);
            pintarBotoesCol3(botoes, tipo, vista);
            return;
        }

        if (vista.id === 'dock') {
            if (btnUndo) btnUndo.classList.add('hidden');
            if (btnRedo) btnRedo.classList.add('hidden');
            if (lblUndoCount) lblUndoCount.classList.add('hidden');
            if (lblRedoCount) lblRedoCount.classList.add('hidden');
            atualizarBotoesUndoRedo();
        }
        const titulo = vista.titulo;
        if (titulo) {
            titulo.textContent = tipo === 'thoughts' ? 'Raciocínio do Coder' : tipo === 'git' ? 'GitHub' : 'Ferramentas Usadas';
            titulo.onclick = null;
            titulo.ondblclick = null;
            titulo.title = '';
            titulo.classList.remove('cursor-pointer', 'hover:underline', 'text-[var(--oliva)]');
            titulo.classList.add('text-[var(--text)]');
        }
        pintarBotoesCol3(botoes, tipo, vista);
        if (tipo === 'thoughts') renderThoughts(vista);
        else if (tipo === 'git') renderGitPanel(vista);
        else renderTools(vista);
    }

    function ligarBotoesCol3(botoes, idVista) {
        Object.keys(botoes).forEach(tipo => {
            _botoesDoTipo(botoes[tipo]).forEach(b => {
                b.addEventListener('click', (e) => {
                    e.stopPropagation();
                    const vista = vistaDe(idVista);

                    if (vista) vista.aoFecharCol3 = () => pintarBotoesCol3(botoes, null, vista);
                    alternarPainelCol3(tipo, vista, botoes);
                });
            });
        });
    }
    btnShowGitHistory.innerHTML = svgDoPonto('h-5 w-5 icon-header-action');
    btnGitDoc.innerHTML = svgDoPonto('h-4 w-4');
    btnGitEnviarHistory.innerHTML = svgDoAviao('h-5 w-5 icon-header-action');
    ligarBotoesCol3({ question: btnShowQuestion, thoughts: btnShowThoughts, tools: btnShowTools }, 'dock');

    ligarBotoesCol3({ question: btnShowQuestionHistory, thoughts: btnShowThoughtsHistory, tools: btnShowToolsHistory, git: [btnShowGitHistory, btnGitDoc] }, 'historico');

    function repintarPainelCol3(vista, grupo) {
        if (state.isShowingGit) return renderGitPanel(vista);
        if (state.isShowingThoughts) return renderThoughts(vista);
        if (state.isShowingQuestions) return showQuestionPanel(grupo || {}, vista);
        if (state.isShowingTools) return renderTools(vista);
    }
    registrarRepinturaCol3(repintarPainelCol3);
    registrarRestauroDaTarefa({ pode: podeRestaurar, restaurar: restaurarTarefa });
    registrarSincronizacaoDoEnvio(sincronizarBotaoEnvio);

    if (btnEyeDiff) {
        btnEyeDiff.addEventListener('click', (e) => {
            e.stopPropagation();
            state.isEyeMode = !state.isEyeMode;
            atualizarIconeOlho();
            if (state.currentOpenedDiff && !state.isShowingTools && !state.isShowingThoughts && !state.isShowingQuestions) {
                codeViewContainer.innerHTML = (state.isEyeMode && state.currentOpenedDiff.snippetHtml)
                    ? state.currentOpenedDiff.snippetHtml
                    : state.currentOpenedDiff.fullHtml;

                marcarLinhasAlteradas(codeViewContainer, state.currentOpenedDiff);
                rolarParaDestaque();
                if (window.WorkspaceView && typeof window.WorkspaceView.setFocusMode === 'function') {
                    window.WorkspaceView.setFocusMode(state.isEyeMode);
                }
            }
        });
    }

    function _copiarPainelAtivo(botao) {
        if (!botao) return;
        const originalToolsIcon = `<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>`;
        botao.addEventListener('click', (e) => {
            e.stopPropagation();
            let clipboardText = '';
            if (state.isShowingQuestions) {

                if (state.currentViewingQuestions && state.currentViewingQuestions.length > 0) {
                    state.currentViewingQuestions.forEach((q, i) => {
                        let plainText = q.replace(/<[^>]*>/g, '');
                        plainText = plainText.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/&quot;/g, '"');
                        clipboardText += plainText;
                        if (i < state.currentViewingQuestions.length - 1) {
                            clipboardText += '\n\n---\n\n';
                        }
                    });
                    const expanded = !!document.querySelector('.ai-answer-wrap.ai-answer-open');
                    if (expanded && state.currentViewingAiResponse) {
                        let answerText = state.currentViewingAiResponse.replace(/<[^>]*>/g, '');
                        answerText = answerText.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/&quot;/g, '"');
                        clipboardText += '\n\n---\n\n' + answerText;
                    }
                } else {
                    clipboardText = 'Nenhuma pergunta registrada neste turno.';
                }
            } else if (state.isShowingThoughts) {
                if (state.currentViewingThoughts && state.currentViewingThoughts.length > 0) {
                    state.currentViewingThoughts.forEach((t, i) => {
                        let plainText = t.replace(/<[^>]*>/g, '');
                        plainText = plainText.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&').replace(/&quot;/g, '"');
                        clipboardText += plainText;
                        if (i < state.currentViewingThoughts.length - 1) {
                            clipboardText += '\n\n---\n\n';
                        }
                    });
                } else {
                    clipboardText = 'Nenhum raciocínio registrado neste turno.';
                }
            } else {
                if (state.currentViewingTools && state.currentViewingTools.length > 0) {
                    state.currentViewingTools.forEach(t => {
                        clipboardText += `FERRAMENTA: ${t.name}\n`;
                        if (t.args && Object.keys(t.args).length > 0) {
                            const chavesOrdenadas = sortToolArgsKeys(Object.keys(t.args));
                            chavesOrdenadas.forEach(key => {
                                let val = t.args[key];
                                let displayVal = typeof val === 'string' ? val : JSON.stringify(val);
                                if (displayVal.includes('\n')) {
                                    clipboardText += `-> ${key}:\n${displayVal}\n`;
                                } else {
                                    clipboardText += `-> ${key}: ${displayVal}\n`;
                                }
                            });
                        } else {
                            clipboardText += `-> Sem argumentos (Chamada simples)\n`;
                        }
                        if (t.urls && t.urls.length > 0) {
                            t.urls.forEach(url => {
                                clipboardText += `-> ${url}\n`;
                            });
                        }
                        clipboardText += `------------------------------------------------------------\n\n`;
                    });
                } else {
                    clipboardText = 'Nenhuma ferramenta associada a este turno.';
                }
            }
            copiarTexto(clipboardText.trim());
            botao.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5 text-[var(--oliva)]" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" /></svg>`;
            setTimeout(() => { botao.innerHTML = originalToolsIcon; }, 2000);
        });
    }
    _copiarPainelAtivo(btnCopyThoughts);
    _copiarPainelAtivo(btnCopyTools);
    _copiarPainelAtivo(btnCopyToolsHistory);



    if (btnUndo) {
        btnUndo.addEventListener('click', (e) => {
            e.stopPropagation();
            executarUndoRedo('undo');
        });
    }

    if (btnRedo) {
        btnRedo.addEventListener('click', (e) => {
            e.stopPropagation();
            executarUndoRedo('redo');
        });
    }

    window.sessionLogsData = [];
    btnCloseAlert.addEventListener('click', () => {
        alertPopup.classList.remove('opacity-100', 'pointer-events-auto');
        alertPopup.classList.add('opacity-0', 'pointer-events-none');
        alertPopupContent.classList.remove('scale-100');
        alertPopupContent.classList.add('scale-95');
    });

    if (btnConfirmOk) {
        btnConfirmOk.addEventListener('click', (e) => {
            e.stopPropagation();
            confirmarEscolha();
        });
    }
    if (btnConfirmCancel) {
        btnConfirmCancel.addEventListener('click', (e) => {
            e.stopPropagation();
            fecharConfirmPopup();
        });
    }
    if (confirmPopup) confirmPopup.addEventListener('click', (e) => e.stopPropagation());

    if (btnCancelClearContext) btnCancelClearContext.addEventListener('click', closeClearContextPopup);
    if (btnClearContextSemSalvar) btnClearContextSemSalvar.addEventListener('click', apagarContextoSemSalvar);
    if (btnConfirmClearContext) btnConfirmClearContext.addEventListener('click', clearContextMemory);

    btnCancelRestore.addEventListener('click', (e) => {
        e.stopPropagation();
        closeRestoreConfirmPopup();
    });

    btnConfirmRestoreYes.addEventListener('click', async (e) => {
        e.stopPropagation();
        await performSessionRestore();
    });

    restoreConfirmPopup.addEventListener('click', (e) => e.stopPropagation());
    
    btnOpenLog.addEventListener('click', (e) => {
        e.stopPropagation();
        const editorVisible = editorView && !editorView.classList.contains('hidden');
        const isOpen = isLogDockOpen() && editorVisible;
        if (!isOpen) {
            closeHistory();
            openLogDockInWorkspace();
            renderCurrentSessionLogs();
        } else {
            closeLogDock();
            syncMenuIcons();
        }
        syncWorkspaceTopBar();
    });
    
    if (btnCloseLogSession) {
        btnCloseLogSession.addEventListener('click', () => {
            closePanelCol(panelLogSession);
            closePanelCol(panelCol2);
            closeCol3();
            closeLogDock();
            syncMenuIcons();
            syncWorkspaceTopBar();
        });
    }

    function recolherPaineisLaterais() {
        if (isHistoryOpen()) {
            closeHistoryPanel();
        }
        if (projetoInfoAberto()) {
            fecharProjetoInfo();
        }
    }

    document.addEventListener('click', (e) => {

        const path = (typeof e.composedPath === 'function') ? e.composedPath() : [];
        const hit = (el) => !!el && path.includes(el);
        const clickedOnModal = hit(restoreConfirmPopup) || hit(confirmClearContextPopup) || hit(confirmPopup) ||
                               hit(alertPopup) || hit(settingsModal);
        if (clickedOnModal) return;
        const clickedLeftColumn = hit(chatMode) || hit(terminalMode);
        const clickedDocContent = hit(wrap) || hit(chatContainerRight);
        if (!clickedLeftColumn && !clickedDocContent) return;

        const col3Hist = vistaDe('historico');
        const col3HistAberta = !!col3Hist && col3Hist.col3Aberta();
        const clicouNaCamadaHistorico = path.some(el => el && el.id === 'panel-col-3-history');
        const clicouNaCamadaNotas = path.some(el => el && el.id === 'panel-col-3-notes');
        if (clicouNaCamadaNotas) return;
        if (hit(wrap) && !hit(chatContainerRight) && (clicouNaCamadaHistorico || col3HistAberta || state.codigoDoHistoricoNoEditor)) return;
        recolherPaineisLaterais();
    });

    if(btnCloseCol2) btnCloseCol2.addEventListener('click', () => {
        closePanelCol(panelCol2);
        closeCol3();
    });

    if(btnCloseCol2History) btnCloseCol2History.addEventListener('click', () => {
        const vista = vistaDe('historico');
        if (vista) vista.fecharCol2();
    });

    if(btnCloseCol3History) btnCloseCol3History.addEventListener('click', () => {
        const vista = vistaDe('historico');
        if (vista) vista.fecharCol3();
    });

    if (btnDockLogSession) btnDockLogSession.addEventListener('click', () => toggleLogColumn(panelLogSession));
    if (btnDockFiles) btnDockFiles.addEventListener('click', () => toggleLogColumn(panelCol2));
    if (btnDockCode) btnDockCode.addEventListener('click', () => toggleLogColumn(panelCol3));

    inputText.addEventListener('input', resizeChatInput);

    inputText.addEventListener('keydown', function(e) {
        if (e.repeat) return;
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            // Com uma pill de pedido pendente, o Enter vale como o OK dela:
            // segue o texto do campo e as imagens anexadas como resposta ao
            // pedido (mesma logica de atenderPedido), em vez de mandar uma
            // mensagem normal e deixar a pill a espera.
            const pendente = pedidoPendente();
            if (pendente) {
                atenderPedido(pendente.id);
                return;
            }
            // Com a rodada a correr e o campo vazio, o Enter nao cancela: cancelar e o botao Stop.
            if (state.isGenerating && !(inputText && inputText.value.trim()) && !(state.attachedImages && state.attachedImages.length)) {
                return;
            }
            sendMessage();
        }
    });
    
    btnSend.addEventListener('click', sendMessage);
    window.glossary = [];


    inputText.addEventListener('input', showGlossaryChip);
    inputText.addEventListener('keydown', function(e) {
        if (e.key === 'Tab' && state.glossaryMatchCurrent && !state.inspectAtivo) {
            e.preventDefault();
            applyGlossaryChip();
        } else if (e.key === 'Escape') {
            esconderChip();
        }
    });

    if (glossaryChip) glossaryChip.addEventListener('click', applyGlossaryChip);

    if (contextUsage && contextUsageLabel && contextUsagePopup) {
        document.body.appendChild(contextUsageLabel);
        document.body.appendChild(contextUsagePopup);

        const tituloDoContexto = contextUsagePopup.querySelector('.context-popup-label');
        if (tituloDoContexto) {
            tituloDoContexto.classList.add('context-popup-label-clicavel');
            tituloDoContexto.addEventListener('click', (e) => {
                e.stopPropagation();
                recolherContextPopup();
                abrirMemoriaDeContexto();
            });
        }
        if (contextSessaoFill) {
            contextSessaoFill.addEventListener('mouseenter', () => {
                const uso = state.ultimoUsoContexto;
                if (!uso) return;
                mostrarIconTooltip(contextSessaoFill, Math.round(Number(uso.percent) || 0) + '%', true);
            });
            contextSessaoFill.addEventListener('mouseleave', esconderIconTooltip);
        }

        registrarCamada('contexto', {
            aberta: () => !!state.contextPopupExpanded,
            mostrar: () => {
                posicionarContextUsageUI();
                contextUsagePopup.classList.add('balao-visible');
            },
            esconder: () => {
                contextUsagePopup.classList.remove('balao-visible');
            }
        });

        window.addEventListener('resize', () => {
            if (contextPopupVisivel()) posicionarContextUsageUI();
        });

        contextUsage.addEventListener('mouseenter', () => {
            if (state.contextPopupExpanded) return;
            if (glossaryChip) glossaryChip.classList.remove('balao-visible');
            posicionarContextUsageUI();
            contextUsageLabel.classList.add('balao-visible');
        });
        contextUsage.addEventListener('mouseleave', () => {
            if (state.contextPopupExpanded) return;
            contextUsageLabel.classList.remove('balao-visible');
        });
        contextUsage.addEventListener('click', () => {
            contextUsageLabel.classList.remove('balao-visible');
            if (glossaryChip) glossaryChip.classList.remove('balao-visible');
            if (state.contextPopupExpanded && camadaSuspensa('contexto')) {
                abrirCamada('contexto');
                return;
            }
            state.contextPopupExpanded = !state.contextPopupExpanded;
            if (state.contextPopupExpanded) abrirCamada('contexto');
            else fecharCamada('contexto');
        });

        document.addEventListener('click', (e) => {
            if (!state.contextPopupExpanded) return;
            if (contextUsage.contains(e.target) || contextUsagePopup.contains(e.target)) return;
            if (cliqueEmOutraCamada(e.target)) return;
            if (houveRestauracaoRecente()) return;
            recolherContextPopup();
        });
    }

    function setupInfoToggles(infoSelector, textSelector) {
        document.querySelectorAll(infoSelector).forEach(info => {
            info.addEventListener('click', (e) => {
                e.stopPropagation();
                const targetId = info.getAttribute('data-info-target');
                const target = targetId ? document.getElementById(targetId) : null;
                if (!target) return;
                const abrir = !target.classList.contains('open');
                document.querySelectorAll(textSelector).forEach(t => {
                    if (!t.hasAttribute('data-sempre-aberto')) t.classList.remove('open');
                });
                document.querySelectorAll(infoSelector).forEach(i => i.classList.remove('active'));
                if (abrir) {
                    target.classList.add('open');
                    info.classList.add('active');
                }
                document.dispatchEvent(new CustomEvent('axio-info-mudou'));
            });
        });
    }

    setupInfoToggles('.context-popup-info', '.context-popup-info-text');

    setupInfoToggles('.settings-info', '.settings-info-text');


    document.addEventListener('mouseover', function(e) {
        if (state.inspectAtivo) return;
        const jaNoTooltip = e.target.closest && e.target.closest('[data-tt]');
        if (jaNoTooltip) {
            posicionarIconTooltip(jaNoTooltip);
            return;
        }
        const el = e.target.closest ? e.target.closest('[title]') : null;
        if (!el) return;
        if (el.tagName === 'IFRAME' || el.tagName === 'OBJECT' || el.tagName === 'EMBED') return;
        if (el.id === 'context-usage') return;
        if (el.closest && el.closest('#inspect-tooltip')) return;
        const txt = el.getAttribute('title');
        if (!txt) return;
        el.setAttribute('data-tt', txt);
        el.removeAttribute('title');
        mostrarIconTooltip(el, txt);
    }, true);

    document.addEventListener('mouseout', function(e) {
        const el = e.target.closest ? e.target.closest('[data-tt]') : null;
        if (!el) return;
        const related = e.relatedTarget;
        if (related && el.contains(related)) return;
        el.setAttribute('title', el.getAttribute('data-tt'));
        el.removeAttribute('data-tt');
        esconderIconTooltip();
    }, true);

    document.addEventListener('mouseover', suprimirTooltipNativo, true);

    ligarInspectAoMenu();

    if (inspectTooltip) {
        inspectTooltip.addEventListener('mouseover', function(e) {
            const itemEl = e.target.closest ? e.target.closest('.inspect-item') : null;
            if (itemEl) {
                const idx = parseInt(itemEl.getAttribute('data-idx'), 10);
                if (!isNaN(idx)) selecionarItemInspect(idx);
            }
        });
    }

    document.addEventListener('mousemove', function(e) {
        if (!state.inspectAtivo || !inspectTooltip) return;
        if (e.shiftKey) {

            esconderInspectTooltip();
            return;
        }
        if (state.inspectLocked) return;
        if (inspectTooltip.contains(e.target)) return;
        const el = e.target;
        state.inspectLastX = e.clientX;
        state.inspectLastY = e.clientY;
        state.inspectCurrentEl = el;
        renderizarInspect(el, e.clientX, e.clientY);
    });

    document.addEventListener('click', function(e) {
        if (!state.inspectAtivo) return;
        if (e.shiftKey) {

            esconderInspectTooltip();
            return;
        }
        e.preventDefault();
        e.stopPropagation();
        if (inspectTooltip && inspectTooltip.contains(e.target)) {
            const itemEl = e.target.closest ? e.target.closest('.inspect-item') : null;
            if (itemEl) {
                const idx = parseInt(itemEl.getAttribute('data-idx'), 10);
                if (!isNaN(idx)) executarItemInspect(idx);
            }
            return;
        }
        if (!state.inspectLocked) {
            state.inspectLocked = true;
            if (inspectTooltip) {
                inspectTooltip.classList.add('inspect-locked');
                atualizarHintInspect('Clique em um item para copiar/abrir · Shift+clique: interagir · Esc: sair');
            }
            return;
        }
        state.inspectLocked = false;
        if (inspectTooltip) inspectTooltip.classList.remove('inspect-locked');
        state.inspectLastX = e.clientX;
        state.inspectLastY = e.clientY;
        state.inspectCurrentEl = e.target;
        renderizarInspect(e.target, e.clientX, e.clientY);
    }, true);

    document.addEventListener('keydown', function(e) {
        if (!state.inspectAtivo) return;
        if (e.key === 'Tab') {
            e.preventDefault();
            avancarItemInspect();
        } else if (e.key === 'Enter') {
            e.preventDefault();
            executarItemInspect(state.inspectItemIndex);
        } else if (e.key === 'Escape') {
            desativarInspect();
        }
    });

    loadGlossary();

    if (btnSettings) {
        btnSettings.addEventListener('click', (e) => {
            e.stopPropagation();
            openSettingsModal();
        });
    }

    if (settingsModal) {
        settingsModal.addEventListener('click', (e) => {
            if (e.target === settingsModal) {
                closeSettingsModal();
            }
        });
    }

    if (btnProjectInfo) {
        btnProjectInfo.addEventListener('click', (e) => {
            e.stopPropagation();
            if (projetoInfoAberto()) fecharProjetoInfo();
            else abrirProjetoInfo();
        });
    }

    if (btnSessionHistory) {
        btnSessionHistory.addEventListener('click', fecharProjetoInfo);
    }

    if (btnProjectNotes) btnProjectNotes.addEventListener('click', alternarCamadaNotas);
    if (btnNotesAdd) btnNotesAdd.addEventListener('click', criarNota);
    if (btnNotesWand) btnNotesWand.addEventListener('click', traduzirNota);

    if (btnCloseProjectInfo) btnCloseProjectInfo.addEventListener('click', fecharProjetoInfo);

    if (btnDeepseekToggle) btnDeepseekToggle.addEventListener('click', async () => {
        const ativar = !state.settingsDeepseekEnabled;
        if (ativar) {
            const chave = inputDeepseekKey ? inputDeepseekKey.value.trim() : '';
            if (!validarChaveDeepseek(chave)) {
                mostrarErroDeepseek();
                return;
            }
            limparErroDeepseek();
        }
        aplicarEstadoToggleDeepseek(ativar);
        await salvarConfiguracoes({ alertar: false });
    });
    if (btnGeminiToggle) btnGeminiToggle.addEventListener('click', async () => {
        const ativar = !state.settingsGeminiEnabled;
        if (ativar) {
            if (state.settingsVertexMode) {
                if (!state.settingsVertexJsonData) {
                    mostrarErroGemini();
                    return;
                }
            } else {
                const chave = inputGeminiKey ? inputGeminiKey.value.trim() : '';
                if (!validarChaveStudio(chave)) {
                    mostrarErroGemini();
                    return;
                }
            }
            limparErroGemini();
        }
        aplicarEstadoToggleGemini(ativar);
        await salvarConfiguracoes({ alertar: false });
    });
    if (inputTavilyKey) {
        inputTavilyKey.addEventListener('change', async () => {
            await salvarConfiguracoes({ alertar: false });
        });
    }
    document.querySelectorAll('#modelo-provedor .busca-pill').forEach((botao) => {
        botao.addEventListener('click', async () => {
            const paraVertex = botao.dataset.modelo === 'vertex';
            if (paraVertex === state.settingsVertexMode) return;
            aplicarEstadoToggleVertex(paraVertex);
            await salvarConfiguracoes({ alertar: false });
        });
    });
    if (btnRevealKeys) btnRevealKeys.addEventListener('click', () => aplicarEstadoReveal(!state.settingsRevealKeys));
    if (btnVertexClear) btnVertexClear.addEventListener('click', async () => {
        state.settingsVertexJsonName = '';
        state.settingsVertexJsonData = null;
        if (inputVertexKey) inputVertexKey.value = '';
        atualizarBotaoLimparVertex();
        await salvarConfiguracoes({ alertar: false });
    });
    if (inputVertexKey && vertexJsonInput) {
        inputVertexKey.addEventListener('click', () => {
            if (!state.settingsGeminiEnabled) vertexJsonInput.click();
        });
        vertexJsonInput.addEventListener('change', () => {
            const file = vertexJsonInput.files && vertexJsonInput.files[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = () => {
                try {
                    const json = JSON.parse(reader.result);
                    state.settingsVertexJsonName = file.name;
                    state.settingsVertexJsonData = json;
                    inputVertexKey.value = file.name;
                    atualizarBotaoLimparVertex();
                    limparErroGemini();
                } catch (err) {
                    showAlert('Ficheiro JSON inválido. Selecione a conta de serviço do Vertex AI.');
                }
            };
            reader.readAsText(file);
        });
    }
    
    restaurarPastaSelecionada();
    restaurarConversa();

    if (btnSessionHistory) {
        btnSessionHistory.addEventListener('click', (e) => {
            e.stopPropagation();
            toggleSessionHistory();
        });
    }
    if (btnHistorySearch) {
        btnHistorySearch.addEventListener('click', (e) => {
            e.stopPropagation();
            toggleHistorySearchInline();
        });
    }

    if ('requestIdleCallback' in window) {
        requestIdleCallback(() => preloadSessionHistory(), { timeout: 4000 });
    } else {
        setTimeout(preloadSessionHistory, 1500);
    }

    startSSE();


    function allSessionGroups() {
        const groups = [];
        if (window.currentGroupBalloon) groups.push(window.currentGroupBalloon);
        if (window.currentActiveLogGroup) groups.push(window.currentActiveLogGroup);
        (window.sessionLogsData || []).forEach(g => groups.push(g));
        return groups.filter((g, i, arr) => arr.indexOf(g) === i);
    }

    window.addEventListener('axio-fs-renamed', (e) => {
        const { oldPath, newPath } = e.detail || {};
        if (!oldPath || !newPath) return;
        const oldN = normalizeFsPath(oldPath);
        const newN = normalizeFsPath(newPath);
        allSessionGroups().forEach(g => {
            (g.files || []).forEach(fd => {
                const n = normalizeFsPath(fd.name);
                if (n === oldN || n.startsWith(oldN + '/')) {
                    fd.name = newN + n.slice(oldN.length);
                    if (fd._headerEl) {
                        const span = fd._headerEl.querySelector('span:first-child');
                        if (span) span.textContent = fd.name;
                    }
                }
            });
        });
    });

    function handleFsDeleteRestore(e, isDeleted) {
        const path = normalizeFsPath(e.detail && e.detail.path);
        if (!path) return;
        allSessionGroups().forEach(g => {
            (g.files || []).forEach(fd => {
                const n = normalizeFsPath(fd.name);
                if (n === path || n.startsWith(path + '/')) {
                    fd.deleted = isDeleted;
                    if (fd._headerEl) {
                        if (isDeleted) fd._headerEl.classList.add('file-deleted');
                        else fd._headerEl.classList.remove('file-deleted');
                    }
                }
            });
        });
    }

    window.addEventListener('axio-fs-deleted', (e) => handleFsDeleteRestore(e, true));
    window.addEventListener('axio-fs-restored', (e) => handleFsDeleteRestore(e, false));

    window.addEventListener('axio-editor-file-open', () => {
        state.codigoDoHistoricoNoEditor = false;
        ['dock', 'historico', 'notas'].forEach(id => {
            const vista = vistaDe(id);
            if (vista && vista.col3Aberta()) vista.fecharCol3();
        });
        syncDocTopBar();
    });

    window.addEventListener('axio-view-change', (e) => {
        state.vistaDocAtual = e.detail ? e.detail.view : null;
        syncDocTopBar();
    });