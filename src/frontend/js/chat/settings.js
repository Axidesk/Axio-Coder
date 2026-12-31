import { state } from './state.js';
import * as dom from './dom.js';
import { showAlert, showConfirm } from './ui.js';
import { surgirTexto, trocarVista } from './troca_suave.js';
import { contar } from './texto.js';
import { carregarCofre, ligarEventosCofre, precarregarCofre } from './cofre.js';
import { carregarMcp, precarregarMcp, fecharMenus, ajustarRecuoDasAcoes } from './mcp.js';
import { carregarUsoDados, precarregarUsoDados } from './uso_dados.js';
import { carregarMemorias, fecharVistaDeMemorias, abrirAbaDeMemorias, mostrarAbaDeMemorias, precarregarMemorias, precarregarTextosDeMemorias } from './memorias.js';
import { precarregarConhecimento } from './uso_dados_conhecimento.js';
import { carregarConectores, precarregarConectores } from './conectores.js';
import { carregarCatalogoSkills, precarregarCatalogoSkills } from './skills_catalogo.js';
import { lerDoCache, pedirEmCache, precarregar } from './precarga.js';
import { AUTOR_DA_CASA, LOGO_DA_CASA, seloDeItem } from './selo.js';
import {
    SVG_CADEADO,
    SVG_CADEADO_ABERTO,
    SVG_OLHO,
    SVG_OLHO_RISCADO,
    SVG_SETA_MENU,
} from './icones.js';
import { formatMessage } from './markdown.js';
import { abaAtiva, criarFiltro } from './filtro_lista.js';

const { btnRevealKeys, inputDeepseekKey, inputGeminiKey, inputTavilyKey } = dom;
const inputVideoKey = document.getElementById('input-video-key');
const inputCloudConta = document.getElementById('input-cloud-conta');
const inputCloudChave = document.getElementById('input-cloud-chave');


    export function openSettingsModal() {
        if (!dom.settingsModal) return;
        dom.settingsModal.classList.remove('opacity-0', 'pointer-events-none');
        dom.settingsModal.classList.add('opacity-100', 'pointer-events-auto');
        if (dom.settingsModalContent) {
            dom.settingsModalContent.classList.remove('scale-95');
            dom.settingsModalContent.classList.add('scale-100');
        }
        loadSettingsData();
        mostrarPrevia(false);
        const ativa = document.querySelector('[data-settings-tab].active');
        const aba = ativa ? ativa.dataset.settingsTab : 'apis';
        if (btnRevealKeys) btnRevealKeys.classList.toggle('hidden', aba !== 'apis');
        const olhoMcp = document.getElementById('btn-mcp-revelar');
        if (olhoMcp) olhoMcp.classList.toggle('hidden', aba !== 'mcp');
        if (aba === 'cofre') carregarCofre();
        if (aba === 'conectores') carregarConectores();
        if (aba === 'memorias') {
            carregarMemorias();
            abrirAbaDeMemorias();
        }
        if (aba === 'apis') ajustarAlturaDoTopoDasApis();
    }
    export function closeSettingsModal() {
        if (!dom.settingsModal) return;
        fecharVistaDeMemorias();
        dom.settingsModal.classList.remove('opacity-100', 'pointer-events-auto');
        dom.settingsModal.classList.add('opacity-0', 'pointer-events-none');
        if (dom.settingsModalContent) {
            dom.settingsModalContent.classList.remove('scale-100');
            dom.settingsModalContent.classList.add('scale-95');
        }
    }
    let _aCarregarSettings = null;
    let _cacheSettings = null;
    let _cacheCreditos = null;

    export function loadSettingsData() {
        _aCarregarSettings = Promise.all([_lerSettingsDoServidor(), _lerCloudflare()]);
        return _aCarregarSettings;
    }

    function _preencherCampo(campo, valor) {
        if (!campo || campo === document.activeElement) return;
        campo.value = valor;
    }

    function _aplicarSettings(dados) {
        const ds = dados.deepseek || {};
        const gem = dados.gemini || {};
        const tv = dados.tavily || {};
        const busca = dados.busca || {};
        const vd = dados.videos || {};
        _preencherCampo(dom.inputDeepseekKey, ds.api_key || '');
        state.settingsDeepseekEnabled = !!ds.enabled;
        state.settingsVertexMode = gem.mode === 'vertex';
        state.settingsStudioApiKey = gem.studio_api_key || '';
        state.settingsVertexJsonName = gem.vertex_json_name || '';
        state.settingsVertexJsonData = gem.vertex_json || null;
        state.settingsGeminiEnabled = !!gem.enabled || !!(gem.studio_api_key || '').trim() || !!gem.vertex_json;
        _preencherCampo(dom.inputGeminiKey, state.settingsStudioApiKey || '');
        _preencherCampo(dom.inputVertexKey, state.settingsVertexJsonName || '');
        _preencherCampo(dom.inputTavilyKey, tv.api_key || '');
        _preencherCampo(inputVideoKey, vd.api_key || '');
        aplicarEstadoToggleVertex(state.settingsVertexMode);
        aplicarEstadoToggleDeepseek(state.settingsDeepseekEnabled);
        aplicarEstadoToggleGemini(state.settingsGeminiEnabled);
        aplicarProvedorDeBusca(busca.provedor || 'auto');
        aplicarImagensPremium(!!(dados.imagens || {}).premium);
        aplicarVideosAtivo(!!vd.ativo);
        aplicarGpuLocal(((dados.gpu || {}).local) !== false);
        atualizarBotaoLimparVertex();
        _pintarOlhinhoDasChaves();
        atualizarTipoInputs();
        pintarBaloes();
        state.settingsCarregado = true;
    }

    async function _lerSettingsDoServidor() {
        if (_cacheSettings) _aplicarSettings(_cacheSettings.dados);
        try {
            const resp = await fetch('/api/settings');
            if (!resp.ok) {
                state.settingsCarregado = false;
                return false;
            }
            const dados = await resp.json();
            const assinatura = JSON.stringify(dados);
            if (!_cacheSettings || assinatura !== _cacheSettings.assinatura) {
                _cacheSettings = { dados, assinatura };
                _aplicarSettings(dados);
            }
            state.settingsCarregado = true;
            _pintarCreditos();
            return true;
        } catch (e) {
            state.settingsCarregado = false;
            console.log('settings: servidor indisponivel', e);
            return false;
        }
    }

    async function _pintarCreditos() {
        if (!document.querySelector('.creditos-lista')) return;
        if (_cacheCreditos) _pintarDadosDeCredito(_cacheCreditos.dados);
        try {
            const resp = await fetch('/api/creditos');
            const dados = await resp.json();
            if (!dados || !dados.ok) return;
            const assinatura = JSON.stringify(dados);
            if (_cacheCreditos && assinatura === _cacheCreditos.assinatura) return;
            _cacheCreditos = { dados, assinatura };
            _pintarDadosDeCredito(dados);
        } catch (e) {
            console.log('settings: creditos indisponiveis', e);
        }
    }

    function _pintarDadosDeCredito(dados) {
        if (!dados || !dados.ok) return;
        _pintarSaldoDeCreditos(dados.saldo);
        _pintarListasDeGastos(dados);
        ajustarAlturaDoTopoDasApis();
    }

    function _pintarListasDeGastos(dados) {
        document.querySelectorAll('.creditos-lista').forEach((lista) => {
            const google = lista.dataset.provedor === 'google';
            const linhas = google ? (dados.lista_google || []) : (dados.lista || []);
            _montarListaDeGastos(linhas, lista, google ? 'google' : 'deepseek');
        });
    }

    export function precarregarSettings() {
        return Promise.all([
            fetch('/api/settings').then((resp) => resp.json()).then((dados) => {
                _cacheSettings = { dados, assinatura: JSON.stringify(dados) };
            }),
            fetch('/api/creditos').then((resp) => resp.json()).then((dados) => {
                if (dados && dados.ok) _cacheCreditos = { dados, assinatura: JSON.stringify(dados) };
            }),
        ]).catch(() => {});
    }

    function _pintarSaldoDeCreditos(saldo) {
        const alvo = document.getElementById('creditos-saldo');
        if (!alvo) return;
        const caixa = document.getElementById('creditos-global');
        alvo.classList.remove('alto', 'medio', 'baixo', 'carregar');
        alvo.removeAttribute('href');
        alvo.removeAttribute('target');
        alvo.removeAttribute('rel');
        if (caixa) caixa.classList.remove('visivel');
        if (!saldo || !saldo.ok) {
            alvo.textContent = '';
            alvo.title = (saldo && saldo.erro) || 'Sem chave da API para medir o saldo';
            return;
        }
        const valor = Number(saldo.saldo) || 0;
        const moeda = String(saldo.moeda || 'USD');
        const simbolo = moeda === 'USD' ? '$' : (moeda === 'EUR' ? '€' : '');
        if (caixa) caixa.classList.add('visivel');
        if (valor <= 0) {
            alvo.textContent = 'Carregar';
            alvo.href = 'https://platform.deepseek.com/top_up';
            alvo.target = '_blank';
            alvo.rel = 'noopener';
            alvo.title = 'Sem saldo na API. Abre o painel da DeepSeek para carregar créditos.';
            alvo.classList.add('carregar');
            return;
        }
        alvo.textContent = simbolo ? `${simbolo}${valor.toFixed(2)}` : `${valor.toFixed(2)} ${moeda}`;
        alvo.title = `Saldo global · lido ${saldo.lido_em || ''}`;
        alvo.classList.toggle('alto', valor > 1);
        alvo.classList.toggle('medio', valor > 0.15 && valor <= 1);
        alvo.classList.toggle('baixo', valor <= 0.15);
    }

    const SVG_PASTA = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 7v10a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-6l-2-2H5a2 2 0 00-2 2z"/></svg>';

    // Um projeto que gastou $0,003 aparecia como "$0.00" - indistinguivel de um
    // contador zerado. Abaixo de um centavo mostram-se quatro casas.
    function _formatarValorDeCredito(valor) {
        const numero = Number(valor) || 0;
        return numero > 0 && numero < 0.01 ? numero.toFixed(4) : numero.toFixed(2);
    }

    let linhaDeCreditoSelecionada = null;

    function _montarListaDeGastos(linhas, alvo, provedor) {
        alvo.innerHTML = '';
        if (!linhas.length) {
            const vazio = document.createElement('div');
            vazio.className = 'creditos-vazio';
            vazio.textContent = 'Nenhum gasto registado ainda.';
            alvo.appendChild(vazio);
            return;
        }
        linhas.forEach((linha) => {
            const item = document.createElement('div');
            item.className = 'creditos-linha';
            const chave = provedor + ':' + linha.chave;
            if (chave === linhaDeCreditoSelecionada) item.classList.add('selecionada');
            item.addEventListener('click', () => {
                const jaEstava = item.classList.contains('selecionada');
                alvo.querySelectorAll('.creditos-linha.selecionada').forEach((outra) => outra.classList.remove('selecionada'));
                if (jaEstava) {
                    linhaDeCreditoSelecionada = null;
                    return;
                }
                item.classList.add('selecionada');
                linhaDeCreditoSelecionada = chave;
            });

            const nome = document.createElement('span');
            nome.className = 'creditos-nome';
            nome.textContent = `\\${linha.nome}`;
            nome.title = `${linha.caminho || linha.chave}\n${linha.entrada} tokens de entrada, ${linha.saida} de saída\natualizado ${linha.atualizado}`;

            const valor = document.createElement('span');
            valor.className = 'creditos-valor';
            valor.textContent = `$${_formatarValorDeCredito(linha.valor)}`;

            const apagar = document.createElement('button');
            apagar.type = 'button';
            apagar.className = 'creditos-lixeira';
            apagar.title = 'Apagar só esta linha do contador';
            apagar.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M9 7V5h6v2"/><path d="M6 7l1 13h10l1-13"/></svg>';
            apagar.addEventListener('click', (evento) => {
                evento.stopPropagation();
                _pedirApagarLinha(linha, provedor);
            });

            const pasta = document.createElement('span');
            pasta.className = 'creditos-pasta';
            pasta.innerHTML = SVG_PASTA;

            item.append(pasta, nome, valor, apagar);
            alvo.appendChild(item);
        });
    }

    function _pedirApagarLinha(linha, provedor) {
        const texto = `Apagar o contador de \\${linha.nome} ($${_formatarValorDeCredito(linha.valor)})? A pasta e os arquivos não são tocados.`;
        showConfirm(texto, 'Apagar', () => _apagarLinhaDeCredito(linha, provedor));
    }

    async function _apagarLinhaDeCredito(linha, provedor) {
        try {
            const resp = await fetch('/api/creditos/apagar', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ projeto: linha.chave, provedor: provedor || 'deepseek' }),
            });
            const dados = await resp.json();
            if (!dados || !dados.ok) {
                showAlert((dados && dados.erro) || 'Não consegui apagar a linha.');
                return;
            }
            linhaDeCreditoSelecionada = null;
            _pintarListasDeGastos(dados);
            _cacheCreditos = null;
        } catch (e) {
            showAlert('A ligação ao servidor falhou.');
        }
    }

    export function aplicarEstadoToggleVertex(ativo) {
        state.settingsVertexMode = !!ativo;
        document.querySelectorAll('#modelo-provedor .busca-pill').forEach((botao) => {
            const aceso = (botao.dataset.modelo === 'vertex') === state.settingsVertexMode;
            botao.classList.toggle('on', aceso);
            botao.setAttribute('aria-checked', aceso ? 'true' : 'false');
        });
        if (dom.studioField) {
            dom.studioField.classList.toggle('active', !state.settingsVertexMode);
        }
        if (dom.vertexField) {
            dom.vertexField.classList.toggle('active', state.settingsVertexMode);
        }
        atualizarBloqueioGemini();
    }
    export function aplicarEstadoToggleDeepseek(ativo) {
        state.settingsDeepseekEnabled = !!ativo;
        if (dom.btnDeepseekToggle) {
            dom.btnDeepseekToggle.classList.toggle('on', state.settingsDeepseekEnabled);
            dom.btnDeepseekToggle.setAttribute('aria-checked', state.settingsDeepseekEnabled ? 'true' : 'false');
            dom.btnDeepseekToggle.title = state.settingsDeepseekEnabled ? 'Desativar' : 'Ativar';
        }
        if (dom.inputDeepseekKey) {
            dom.inputDeepseekKey.readOnly = state.settingsDeepseekEnabled;
            dom.inputDeepseekKey.classList.toggle('desativado', !state.settingsDeepseekEnabled);
        }
    }
    const CAMPOS_DO_SERVICO = {
        busca: () => [inputTavilyKey],
        cloudflare: () => [inputCloudConta, inputCloudChave],
        video: () => [inputVideoKey]
    };
    export function aplicarServico(nome, ativo) {
        if (nome === 'gpu') {
            const botao = document.getElementById('btn-servico-gpu');
            if (botao) {
                botao.classList.toggle('on', !!ativo);
                botao.setAttribute('aria-pressed', ativo ? 'true' : 'false');
                botao.textContent = ativo ? 'Desativar GPU' : 'Ativar GPU';
            }
        }
        const campos = CAMPOS_DO_SERVICO[nome];
        if (campos) campos().filter(Boolean).forEach((campo) => { campo.readOnly = !!ativo; });
        pintarBalao(nome);
    }

    export function aplicarProvedorDeBusca(valor) {
        state.settingsBuscaProvedor = valor === 'deepseek' ? 'deepseek' : 'auto';
        aplicarServico('busca', state.settingsBuscaProvedor === 'auto');
    }
    export function aplicarEstadoToggleGemini(ativo) {
        state.settingsGeminiEnabled = !!ativo;
        if (dom.btnGeminiToggle) {
            dom.btnGeminiToggle.classList.toggle('on', state.settingsGeminiEnabled);
            dom.btnGeminiToggle.setAttribute('aria-checked', state.settingsGeminiEnabled ? 'true' : 'false');
            dom.btnGeminiToggle.title = state.settingsGeminiEnabled ? 'Desativar' : 'Ativar';
        }
        document.querySelectorAll('#modelo-provedor .busca-pill').forEach((botao) => {
            botao.classList.toggle('locked', state.settingsGeminiEnabled);
        });
        atualizarBloqueioGemini();
        atualizarBotaoLimparVertex();
    }
    export function aplicarImagensPremium(ativo) {
        state.settingsImagensPremium = !!ativo;
        aplicarServico('imagem', state.settingsImagensPremium);
        aplicarServico('cloudflare', !state.settingsImagensPremium);
    }

    export function aplicarVideosAtivo(ativo) {
        state.settingsVideosAtivo = !!ativo;
        aplicarServico('video', state.settingsVideosAtivo);
    }

    export function aplicarGpuLocal(ativo) {
        state.settingsGpuLocal = !!ativo;
        aplicarServico('gpu', state.settingsGpuLocal);
    }

    export function atualizarBotaoLimparVertex() {
        if (dom.btnVertexClear) {
            const temArquivo = !!state.settingsVertexJsonData;
            const bloqueado = state.settingsGeminiEnabled;
            dom.btnVertexClear.classList.toggle('show', temArquivo && !bloqueado);
        }
    }
    export async function salvarConfiguracoes(opcoes = {}) {
        if (!state.settingsCarregado) {
            await (_aCarregarSettings || loadSettingsData());
            if (!state.settingsCarregado) {
                showAlert('Nao consegui ler as configuracoes do servidor. Nada foi gravado, para as chaves nao serem apagadas.');
                return false;
            }
        }
        const deepseekKey = normalizarChaveDeepseek(dom.inputDeepseekKey ? dom.inputDeepseekKey.value : '');
        state.settingsStudioApiKey = dom.inputGeminiKey ? dom.inputGeminiKey.value.trim() : '';
        if (opcoes.validarVertex !== false && state.settingsVertexMode && !state.settingsVertexJsonData) {
            if (opcoes.alertar !== false) {
                showAlert('Selecione o ficheiro JSON da conta de serviço do Vertex AI antes de salvar.');
            }
            return false;
        }
        const geminiPayload = {
            mode: state.settingsVertexMode ? 'vertex' : 'studio',
            studio_api_key: state.settingsStudioApiKey,
            vertex_json_name: state.settingsVertexJsonName,
            vertex_json: state.settingsVertexJsonData,
            enabled: state.settingsGeminiEnabled
        };
        const tavilyKey = dom.inputTavilyKey ? dom.inputTavilyKey.value.trim() : '';
        const payload = {
            deepseek: { api_key: deepseekKey, enabled: state.settingsDeepseekEnabled },
            gemini: geminiPayload,
            tavily: { api_key: tavilyKey, enabled: !!tavilyKey },
            busca: { provedor: state.settingsBuscaProvedor },
            imagens: { premium: !!state.settingsImagensPremium },
            videos: { ativo: !!state.settingsVideosAtivo, api_key: inputVideoKey ? inputVideoKey.value.trim() : '' }
        };
        try {
            const resp = await fetch('/api/settings', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const resultado = await resp.json();
            if (resp.ok && resultado.ok) {
                return true;
            }
            if (opcoes.alertar !== false) {
                showAlert('Erro ao salvar: ' + ((resultado && resultado.error) || 'resposta inválida'));
            }
            return false;
        } catch (err) {
            if (opcoes.alertar !== false) {
                showAlert('Erro ao salvar configurações: ' + err.message);
            }
            return false;
        }
    }
    
    export async function temChaveConfigurada() {
        if (!_cacheSettings) {
            try {
                const resp = await fetch('/api/settings');
                if (resp.ok) {
                    const dados = await resp.json();
                    _cacheSettings = { dados, assinatura: JSON.stringify(dados) };
                }
            } catch (e) {
                return true;
            }
        }
        const dados = (_cacheSettings && _cacheSettings.dados) || {};
        const ds = (dados.deepseek || {}).api_key || '';
        const gem = dados.gemini || {};
        return !!(ds.trim() || (gem.studio_api_key || '').trim() || gem.vertex_json);
    }

    export async function ativarChaveDoBoasVindas(provedor, valor) {
        const chave = (valor || '').trim();
        if (provedor === 'google') {
            if (!validarChaveStudio(chave)) return false;
        } else if (!validarChaveDeepseek(normalizarChaveDeepseek(chave))) {
            return false;
        }
        await loadSettingsData();
        if (provedor === 'google') {
            state.settingsVertexMode = false;
            if (dom.inputGeminiKey) dom.inputGeminiKey.value = chave;
            limparErroGemini();
            aplicarEstadoToggleGemini(true);
        } else {
            if (dom.inputDeepseekKey) dom.inputDeepseekKey.value = normalizarChaveDeepseek(chave);
            limparErroDeepseek();
            aplicarEstadoToggleDeepseek(true);
        }
        pintarBaloes();
        const ok = await salvarConfiguracoes({ alertar: false });
        if (ok) _cacheSettings = null;
        return ok;
    }

    export function atualizarBloqueioGemini() {
        if (dom.inputGeminiKey) {
            dom.inputGeminiKey.readOnly = state.settingsGeminiEnabled;
            dom.inputGeminiKey.classList.toggle('locked', state.settingsGeminiEnabled);
            dom.inputGeminiKey.classList.toggle('desativado', !state.settingsGeminiEnabled);
        }
        if (dom.inputVertexKey) {
            dom.inputVertexKey.classList.toggle('locked', state.settingsGeminiEnabled);
        }
    }
    function atualizarTipoInputs() {
        const revelar = state.settingsRevealKeys;
        const campos = [inputDeepseekKey, inputTavilyKey, inputGeminiKey, inputVideoKey, inputCloudChave];
        campos.forEach((campo) => {
            if (campo) campo.type = revelar ? 'text' : 'password';
        });
    }
    function _pintarOlhinhoDasChaves() {
        if (!btnRevealKeys) return;
        btnRevealKeys.classList.toggle('on', state.settingsRevealKeys);
        btnRevealKeys.setAttribute('aria-pressed', state.settingsRevealKeys ? 'true' : 'false');
        btnRevealKeys.title = state.settingsRevealKeys ? 'Ocultar chaves' : 'Mostrar chaves';
        btnRevealKeys.innerHTML = state.settingsRevealKeys ? SVG_OLHO_RISCADO : SVG_OLHO;
    }
    export function aplicarEstadoReveal(ativo) {
        state.settingsRevealKeys = !!ativo;
        localStorage.setItem('axio-reveal-keys', state.settingsRevealKeys ? '1' : '0');
        _pintarOlhinhoDasChaves();
        const inputs = [inputDeepseekKey, inputTavilyKey, inputGeminiKey, inputVideoKey, inputCloudChave];
        const elegiveis = inputs.filter(Boolean);
        const ghosts = [];
        elegiveis.forEach((inp) => {
            if (!inp.value) return;
            const wrap = inp.parentElement;
            if (!wrap || !wrap.classList.contains('settings-input-wrap')) return;
            const ghost = document.createElement('div');
            ghost.className = 'settings-input-ghost';
            ghost.textContent = inp.type === 'password' ? '•'.repeat(inp.value.length) : inp.value;
            wrap.appendChild(ghost);
            ghosts.push(ghost);
        });
        atualizarTipoInputs();
        requestAnimationFrame(() => {
            requestAnimationFrame(() => {
                ghosts.forEach((ghost) => ghost.classList.add('ghost-fade-out'));
                setTimeout(() => {
                    ghosts.forEach((ghost) => ghost.remove());
                }, 300);
            });
        });
    }
    export function mostrarErroDeepseek() {
        if (dom.inputDeepseekKey) dom.inputDeepseekKey.classList.add('error');
        if (dom.deepseekError) dom.deepseekError.classList.remove('hidden');
    }
    export function limparErroDeepseek() {
        if (dom.inputDeepseekKey) dom.inputDeepseekKey.classList.remove('error');
        if (dom.deepseekError) dom.deepseekError.classList.add('hidden');
    }
    export function mostrarErroGemini() {
        if (state.settingsVertexMode && dom.inputVertexKey) dom.inputVertexKey.classList.add('error');
        if (!state.settingsVertexMode && dom.inputGeminiKey) dom.inputGeminiKey.classList.add('error');
        if (dom.geminiError) dom.geminiError.classList.remove('hidden');
    }
    export function limparErroGemini() {
        if (dom.inputVertexKey) dom.inputVertexKey.classList.remove('error');
        if (dom.inputGeminiKey) dom.inputGeminiKey.classList.remove('error');
        if (dom.geminiError) dom.geminiError.classList.add('hidden');
    }
    export function validarChaveDeepseek(v) {
        const chave = (v || '').trim();
        if (!chave) return false;
        if (chave.startsWith('sk-')) return chave.length >= 20;
        return /^[0-9a-f]{32}$/i.test(chave);
    }
    export function normalizarChaveDeepseek(v) {
        const chave = (v || '').trim();
        if (chave && !chave.startsWith('sk-') && /^[0-9a-f]{32}$/i.test(chave)) {
            return 'sk-' + chave;
        }
        return chave;
    }

    export function validarChaveStudio(v) {
        return !!v && (v.startsWith('AQ.') || v.startsWith('AIza')) && v.length >= 20;
    }



export function mostrarAbaSettings(nome) {
    document.querySelectorAll('[data-settings-tab]').forEach((botao) => {
        botao.classList.toggle('active', botao.dataset.settingsTab === nome);
    });
    const paineis = document.querySelectorAll('[data-settings-panel]');
    let escolhido = null;
    paineis.forEach((painel) => {
        if (painel.dataset.settingsPanel === nome) escolhido = painel;
    });
    trocarVista(paineis, escolhido);
    if (dom.btnCofreRevelar) dom.btnCofreRevelar.classList.toggle('hidden', nome !== 'cofre');
    if (btnRevealKeys) btnRevealKeys.classList.toggle('hidden', nome !== 'apis');
    const olhoMcp = document.getElementById('btn-mcp-revelar');
    if (olhoMcp) olhoMcp.classList.toggle('hidden', nome !== 'mcp');
    if (nome === 'cofre') carregarCofre();
    if (nome === 'skills') carregarSkills();
    if (nome === 'mcp') carregarMcp();
    if (nome === 'conectores') carregarConectores();
    if (nome === 'dados') carregarUsoDados();
    if (nome === 'memorias') {
        carregarMemorias();
        precarregarTextosDeMemorias();
        abrirAbaDeMemorias();
    }
    if (nome === 'apis') {
        _pintarCreditos();
        ajustarAlturaDoTopoDasApis();
    }
}

export function abrirMemoriaDeContexto() {
    openSettingsModal();
    mostrarAbaSettings('memorias');
    mostrarAbaDeMemorias('contexto');
}

let _abaDeApis = 'deepseek';

function mostrarAbaDeApis(alvo) {
    const escolhida = ['deepseek', 'google'].includes(alvo) ? alvo : 'deepseek';
    _abaDeApis = escolhida;
    document.querySelectorAll('[data-api-aba]').forEach((botao) => {
        botao.classList.toggle('ativa', botao.dataset.apiAba === escolhida);
    });
    const vistas = ['deepseek', 'google'].map((nome) => document.getElementById('api-vista-' + nome));
    trocarVista(vistas, document.getElementById('api-vista-' + escolhida));
    pintarBaloes();
}

function ajustarAlturaDoTopoDasApis() {
    const painel = document.querySelector('[data-settings-panel="apis"]');
    if (!painel) return;
    const abertos = [];
    painel.querySelectorAll('.settings-info-text.open:not([data-sempre-aberto]), .api-opcionais-clip.aberto').forEach((el) => {
        abertos.push({ el, classe: el.classList.contains('settings-info-text') ? 'open' : 'aberto', transicao: el.style.transition });
        el.style.transition = 'none';
        if (el.classList.contains('settings-info-text')) el.classList.remove('open');
        else el.classList.remove('aberto');
    });
    painel.offsetHeight;
    let maior = 0;
    let maiorBalao = 0;
    let maiorCartao = 0;
    ['deepseek', 'google'].forEach((nome) => {
        const vista = document.getElementById('api-vista-' + nome);
        if (!vista) return;
        const eraEscondida = vista.classList.contains('hidden');
        if (eraEscondida) {
            vista.style.visibility = 'hidden';
            vista.classList.remove('hidden');
        }
        const topo = vista.querySelector('.api-topo');
        if (topo) {
            const antes = topo.style.minHeight;
            topo.style.minHeight = '0px';
            maior = Math.max(maior, topo.getBoundingClientRect().height);
            topo.style.minHeight = antes;
        }
        const baloes = vista.querySelector('.settings-info-baloes');
        if (baloes) {
            const antesBaloes = baloes.style.minHeight;
            baloes.style.minHeight = '0px';
            maiorBalao = Math.max(maiorBalao, baloes.getBoundingClientRect().height);
            baloes.style.minHeight = antesBaloes;
        }
        vista.querySelectorAll('.api-cartao').forEach((cartao) => {
            const antesCartao = cartao.style.minHeight;
            cartao.style.minHeight = '0px';
            maiorCartao = Math.max(maiorCartao, cartao.getBoundingClientRect().height);
            cartao.style.minHeight = antesCartao;
        });
        if (eraEscondida) {
            vista.classList.add('hidden');
            vista.style.visibility = '';
        }
    });
    abertos.forEach(({ el, classe, transicao }) => {
        el.classList.add(classe);
        el.style.transition = transicao;
    });
    if (maiorBalao > 0) {
        document.documentElement.style.setProperty('--cfg-api-balao', Math.ceil(maiorBalao * 100) / 100 + 'px');
    }
    if (maiorCartao > 0) {
        document.documentElement.style.setProperty('--cfg-api-cartao', Math.ceil(maiorCartao * 100) / 100 + 'px');
    }
    if (maior > 0) {
        const novo = Math.ceil(maior * 100) / 100 + 'px';
        const atual = document.documentElement.style.getPropertyValue('--cfg-api-topo');
        document.documentElement.style.setProperty('--cfg-api-topo', novo);
        if (novo !== atual && !ajustarAlturaDoTopoDasApis._reagendar) {
            ajustarAlturaDoTopoDasApis._reagendar = setTimeout(() => {
                ajustarAlturaDoTopoDasApis._reagendar = 0;
                ajustarAlturaDoTopoDasApis();
            }, 300);
        }
    }
}

function cartaoDeSkill(skill) {
    const cartao = document.createElement('div');
    cartao.className = 'mcp-cartao skills-cartao' + (skill.ligada ? '' : ' desligado');
    cartao.dataset.skill = skill.nome;

    const daCasa = (skill.autor || '').trim().toLowerCase() === AUTOR_DA_CASA.toLowerCase();
    const topo = document.createElement('div');
    topo.className = 'mcp-cartao-topo mcp-abre';
    topo.appendChild(seloDeItem(skill.nome, daCasa ? LOGO_DA_CASA : '', daCasa));

    const texto = document.createElement('div');
    texto.className = 'mcp-cartao-texto';
    const titulo = document.createElement('div');
    titulo.className = 'mcp-cartao-titulo';
    titulo.textContent = skill.nome;
    texto.appendChild(titulo);
    const sub = document.createElement('div');
    sub.className = 'mcp-cartao-sub';
    sub.textContent = skill.ligada ? 'Ligado' : 'Desligado';
    texto.appendChild(sub);
    topo.appendChild(texto);

    const acoes = document.createElement('div');
    acoes.className = 'mcp-cartao-acoes';
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = 'conectores-botao mcp-menu-botao';
    botao.dataset.acao = 'menu';
    botao.title = 'Opções';
    const rotulo = document.createElement('span');
    rotulo.className = 'conectores-rotulo';
    rotulo.textContent = 'Adicionado';
    botao.appendChild(rotulo);
    const seta = document.createElement('span');
    seta.className = 'mcp-menu-seta';
    seta.innerHTML = SVG_SETA_MENU;
    botao.appendChild(seta);
    acoes.appendChild(botao);

    const menu = document.createElement('div');
    menu.className = 'mcp-menu hidden';
    const visualizar = document.createElement('button');
    visualizar.type = 'button';
    visualizar.className = 'mcp-menu-item';
    visualizar.dataset.acao = 'visualizar';
    visualizar.textContent = 'Visualizar';
    const energia = document.createElement('button');
    energia.type = 'button';
    energia.className = 'mcp-menu-item';
    energia.dataset.acao = 'alternar';
    energia.textContent = skill.ligada ? 'Desativar' : 'Ativar';
    const remover = document.createElement('button');
    remover.type = 'button';
    remover.className = 'mcp-menu-item perigo';
    remover.dataset.acao = 'remover';
    remover.textContent = 'Remover';
    menu.append(visualizar, energia, remover);
    acoes.appendChild(menu);
    topo.appendChild(acoes);
    cartao.appendChild(topo);

    const resumo = document.createElement('div');
    resumo.className = 'mcp-form hidden';
    const caixa = document.createElement('div');
    caixa.className = 'mcp-form-resumo';
    const descricao = document.createElement('div');
    descricao.className = 'mcp-form-desc';
    descricao.textContent = skill.descricao || '(sem descrição)';
    caixa.appendChild(descricao);
    const meta = document.createElement('div');
    meta.className = 'mcp-form-meta';
    const partes = [`${skill.kb} KB`];
    if ((skill.autor || '').trim()) partes.push(skill.autor.trim());
    if ((skill.projeto || '').trim()) partes.push(skill.projeto.trim());
    if (skill.extras && skill.extras.length) partes.push(skill.extras.join(', '));
    meta.textContent = partes.join(' · ');
    caixa.appendChild(meta);
    resumo.appendChild(caixa);
    cartao.appendChild(resumo);
    return cartao;
}

const corpoDaSkill = {};

async function dadosDaSkill(nome) {
    const resp = await fetch(`/api/skills/ver?nome=${encodeURIComponent(nome)}`);
    const dados = await resp.json();
    if (!dados.ok) throw new Error(dados.error || 'falha ao ler a skill');
    return dados;
}

function mostrarMensagemPrevia(texto) {
    const previa = document.getElementById('skills-previa');
    if (!previa) return;
    previa.innerHTML = '';
    const aviso = document.createElement('div');
    aviso.className = 'skills-previa-vazio';
    aviso.textContent = texto;
    previa.appendChild(aviso);
}

function acoesDaPrevia() {
    const acoes = document.createElement('div');
    acoes.className = 'skills-previa-acoes hidden';
    const guardar = document.createElement('button');
    guardar.type = 'button';
    guardar.className = 'conectores-botao';
    guardar.dataset.acao = 'guardar-skill';
    guardar.textContent = 'Guardar';
    const cancelar = document.createElement('button');
    cancelar.type = 'button';
    cancelar.className = 'conectores-botao';
    cancelar.dataset.acao = 'cancelar-skill';
    cancelar.textContent = 'Cancelar';
    acoes.append(guardar, cancelar);
    return acoes;
}

function pintarPrevia(previa, nome, corpo) {
    previa.dataset.mostrando = nome;
    previa.dataset.editando = '';
    previa.innerHTML = '';
    const conteudo = document.createElement('div');
    conteudo.className = 'skills-previa-conteudo';
    conteudo.innerHTML = formatMessage(corpo || '', true);
    previa.appendChild(conteudo);
    previa.appendChild(acoesDaPrevia());
    surgirTexto(previa);
}

function mostrarPrevia(mostrar) {
    const divisor = document.getElementById('skills-divisor');
    const previa = document.getElementById('skills-previa');
    const corpo = document.getElementById('skills-corpo');
    if (divisor) divisor.classList.toggle('hidden', !mostrar);
    if (previa) previa.classList.toggle('hidden', !mostrar);
    if (corpo) corpo.classList.toggle('skills-corpo-cheia', !mostrar);
}

function previaEstaAberta(nome) {
    const previa = document.getElementById('skills-previa');
    return !!previa && !previa.classList.contains('hidden') && previa.dataset.mostrando === nome;
}

async function visualizarSkill(nome) {
    if (previaEstaAberta(nome)) {
        mostrarPrevia(false);
        return;
    }
    mostrarPrevia(true);
    await selecionarSkill(nome, true);
}

async function selecionarSkill(nome, forcar) {
    const previa = document.getElementById('skills-previa');
    if (!previa || !nome) return;
    if (!forcar && previa.dataset.mostrando === nome && !previa.dataset.editando) return;
    if (previa.dataset.editando && previa.dataset.editando !== nome) {
        const area = document.querySelector('#skills-previa .skills-editor');
        const original = corpoDaSkill[previa.dataset.editando];
        if (area && original && area.value !== original.corpo) {
            if (!confirm('Descartar as alterações que não foram salvas?')) return;
        }
    }
    previa.dataset.mostrando = nome;
    previa.dataset.editando = '';
    mostrarMensagemPrevia('A carregar...');
    const guardada = corpoDaSkill[nome];
    if (guardada) {
        pintarPrevia(previa, nome, guardada.corpo);
        return;
    }
    try {
        const dados = await dadosDaSkill(nome);
        corpoDaSkill[nome] = dados;
        if (previa.dataset.mostrando !== nome) return;
        pintarPrevia(previa, nome, dados.corpo);
    } catch (e) {
        if (previa.dataset.mostrando !== nome) return;
        mostrarMensagemPrevia(`Não consegui abrir esta skill: ${e.message}`);
    }
}

async function entrarEmEdicao(nome) {
    const previa = document.getElementById('skills-previa');
    if (!previa || !nome) return;
    if (previa.dataset.editando === nome) return;
    let dados = corpoDaSkill[nome];
    if (!dados) {
        try {
            dados = await dadosDaSkill(nome);
            corpoDaSkill[nome] = dados;
        } catch (e) {
            showAlert('Não consegui abrir esta skill: ' + e.message);
            return;
        }
    }
    if (previa.dataset.mostrando !== nome) return;
    previa.dataset.editando = nome;
    previa.innerHTML = '';
    const area = document.createElement('textarea');
    area.className = 'skills-editor';
    area.spellcheck = false;
    area.value = dados.corpo || '';
    previa.appendChild(area);
    const acoes = acoesDaPrevia();
    acoes.classList.remove('hidden');
    previa.appendChild(acoes);
    area.focus();
}

function cancelarEdicao(nome) {
    const previa = document.getElementById('skills-previa');
    if (!previa) return;
    const dados = corpoDaSkill[nome];
    pintarPrevia(previa, nome, dados ? dados.corpo : '');
}

async function guardarEdicao(nome) {
    const area = document.querySelector('#skills-previa .skills-editor');
    if (!area) return;
    const dados = corpoDaSkill[nome] || {};
    const resp = await fetch('/api/skills/editar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nome, descricao: dados.descricao || '', corpo: area.value }),
    });
    const resposta = await resp.json();
    if (!resposta.ok) throw new Error(resposta.error || 'falha ao salvar');
    corpoDaSkill[nome] = { ...dados, corpo: area.value };
    const previa = document.getElementById('skills-previa');
    if (previa && previa.dataset.mostrando === nome) pintarPrevia(previa, nome, area.value);
    await carregarSkills();
}

function pintarCadeado(travada) {
    const botao = document.getElementById('btn-skills-cadeado');
    if (!botao) return;
    botao.classList.remove('hidden');
    botao.classList.toggle('aceso', travada);
    botao.setAttribute('aria-pressed', travada ? 'true' : 'false');
    botao.title = travada
        ? 'Cadeado fechado: as skills ficam como estão. Clique para me dar autonomia.'
        : 'Cadeado aberto: eu posso criar, desligar e remover skills sozinho. Clique para travar.';
    botao.innerHTML = travada ? SVG_CADEADO : SVG_CADEADO_ABERTO;
}

const filtroDeSkills = criarFiltro({
    chave: 'axio.skills.soLigadas',
    idBotao: 'btn-skills-todas',
    idLista: 'skills-corpo',
    seletorItem: '.skills-cartao',
    classeOculta: 'desligado',
    tituloLigado: 'Mostrar todas as skills',
    tituloDesligado: 'Mostrar apenas as skills ligadas',
});

function aplicarFiltro() {
    filtroDeSkills.aplicar();
}

export async function carregarSkills() {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return;
    if (abaAtiva('data-skills-aba', 'disponivel') === 'disponivel') carregarCatalogoSkills().catch(() => {});
    const guardado = lerDoCache('/api/skills');
    if (guardado) _mostrarSkills(guardado);
    try {
        const dados = await pedirEmCache('/api/skills');
        if (!dados.ok) throw new Error(dados.error || 'falha ao ler as skills');
        _mostrarSkills(dados);
    } catch (e) {
        if (corpo.childElementCount) return;
        corpo.innerHTML = '';
        const erro = document.createElement('div');
        erro.className = 'skills-vazio';
        erro.textContent = `Não consegui ler as skills: ${e.message}`;
        corpo.appendChild(erro);
    }
}

function _mostrarSkills(dados) {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return;
    _cabecalhoDasSkills(dados);
    const assinatura = JSON.stringify(dados);
    if (assinatura === _desenhoDasSkills && corpo.childElementCount) {
        aplicarFiltro();
        return;
    }
    _desenhoDasSkills = assinatura;
    _pintarSkills(dados);
}

function _pintarSkills(dados) {
    const corpo = document.getElementById('skills-corpo');
    if (!corpo) return;
    const skills = dados.skills || [];
    filtroDeSkills.pintar();
    corpo.innerHTML = '';
    if (!skills.length) {
        const vazio = document.createElement('div');
        vazio.className = 'mcp-vazio';
        vazio.textContent = 'Nenhuma skill ainda. A pasta é ' + (dados.pasta || '.axio/skills') + ' - cada skill é uma pasta com um SKILL.md.';
        corpo.appendChild(vazio);
        return;
    }
    skills.forEach((skill) => {
        const cartao = cartaoDeSkill(skill);
        corpo.appendChild(cartao);
        ajustarRecuoDasAcoes(cartao);
    });
    aplicarFiltro();
}

function _cabecalhoDasSkills(dados) {
    const contagem = document.getElementById('skills-contagem');
    const skills = dados.skills || [];
    const ligadas = skills.filter((s) => s.ligada).length;
    if (contagem) contagem.textContent = skills.length ? `${ligadas} de ${contar(skills.length, 'ligada', 'ligadas')}` : '';
    const botaoFiltro = document.getElementById('btn-skills-todas');
    if (botaoFiltro) botaoFiltro.classList.toggle('hidden', !skills.length);
    pintarCadeado(!!dados.travada);
}

export function precarregarSkills() {
    return pedirEmCache('/api/skills');
}

let _desenhoDasSkills = '';

async function alternarSkill(nome, ligada) {
    const resp = await fetch('/api/skills/alternar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nome, ligada }),
    });
    const dados = await resp.json();
    if (!dados.ok) throw new Error(dados.error || 'falha ao alternar');
    if (dados.nota) showAlert('Skill ligada. ' + dados.nota);
    await carregarSkills();
}


async function alternarCadeado() {
    const botao = document.getElementById('btn-skills-cadeado');
    const travadaAgora = !!botao && botao.getAttribute('aria-pressed') === 'true';
    const resp = await fetch('/api/skills/cadeado', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ travada: !travadaAgora }),
    });
    const dados = await resp.json();
    if (!dados.ok) throw new Error(dados.error || 'falha ao alternar o cadeado');
    pintarCadeado(!!dados.travada);
}

function removerSkill(nome) {
    showConfirm(`Remover a skill "${nome}"? A pasta dela é apagada.`, 'Remover', async () => {
        try {
            const resp = await fetch('/api/skills/remover', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ nome }),
            });
            const dados = await resp.json();
            if (!dados.ok) throw new Error(dados.error || 'falha ao remover');
            const previa = document.getElementById('skills-previa');
            if (previa && previa.dataset.mostrando === nome) mostrarPrevia(false);
            document.dispatchEvent(new CustomEvent('axio-skills-mudaram'));
        } catch (e) {
            showAlert(e.message);
        }
    });
}

const skillsCorpo = document.getElementById('skills-corpo');
if (skillsCorpo) {
    skillsCorpo.addEventListener('click', async (evento) => {
        const cartao = evento.target.closest('.skills-cartao');
        if (!cartao) return;
        const nome = cartao.dataset.skill;
        const menuBotao = evento.target.closest('[data-acao="menu"]');
        if (menuBotao) {
            const caixa = menuBotao.parentElement;
            const menu = caixa ? caixa.querySelector('.mcp-menu') : null;
            if (!menu) return;
            const estavaFechado = menu.classList.contains('hidden');
            fecharMenus();
            menu.classList.toggle('hidden', !estavaFechado);
            menuBotao.classList.toggle('aberto', estavaFechado);
            const itemVisualizar = menu.querySelector('[data-acao="visualizar"]');
            if (itemVisualizar) itemVisualizar.textContent = previaEstaAberta(nome) ? 'Ocultar' : 'Visualizar';
            if (estavaFechado) {
                menu.classList.remove('cima');
                const area = document.getElementById('skills-corpo');
                if (area && menu.getBoundingClientRect().bottom > area.getBoundingClientRect().bottom) menu.classList.add('cima');
            }
            return;
        }
        const acao = evento.target.closest('.mcp-menu [data-acao]');
        if (acao) {
            fecharMenus();
            try {
                if (acao.dataset.acao === 'visualizar') await visualizarSkill(nome);
                else if (acao.dataset.acao === 'alternar') await alternarSkill(nome, cartao.classList.contains('desligado'));
                else if (acao.dataset.acao === 'remover') removerSkill(nome);
            } catch (e) {
                showAlert(e.message);
            }
            return;
        }
        if (evento.target.closest('.mcp-cartao-acoes')) return;
        if (evento.target.closest('.mcp-cartao-topo')) {
            ajustarRecuoDasAcoes(cartao);
            const resumo = cartao.querySelector('.mcp-form');
            if (resumo) resumo.classList.toggle('hidden');
        }
    });
}

const skillsPrevia = document.getElementById('skills-previa');
if (skillsPrevia) {
    skillsPrevia.addEventListener('click', async (evento) => {
        const botao = evento.target.closest('.skills-previa-acoes [data-acao]');
        if (botao) {
            const nome = skillsPrevia.dataset.mostrando;
            try {
                if (botao.dataset.acao === 'guardar-skill') await guardarEdicao(nome);
                else if (botao.dataset.acao === 'cancelar-skill') cancelarEdicao(nome);
            } catch (e) {
                showAlert(e.message);
            }
            return;
        }
        if (evento.target.closest('.skills-editor')) return;
        if (skillsPrevia.dataset.editando) return;
        const nome = skillsPrevia.dataset.mostrando;
        if (nome) await entrarEmEdicao(nome);
    });
}

const btnSkillsTodas = document.getElementById('btn-skills-todas');
if (btnSkillsTodas) {
    btnSkillsTodas.addEventListener('click', () => {
        filtroDeSkills.alternar();
        aplicarFiltro();
    });
}

document.addEventListener('axio-skills-mudaram', () => {
    carregarSkills();
});

document.addEventListener('axio-skills-aba', (evento) => {
    if (evento.detail === 'adicionado') carregarSkills();
});

const btnSkillsCadeado = document.getElementById('btn-skills-cadeado');
if (btnSkillsCadeado) {
    btnSkillsCadeado.addEventListener('click', async () => {
        try {
            await alternarCadeado();
        } catch (e) {
            showAlert(e.message);
        }
    });
}

document.querySelectorAll('[data-settings-tab]').forEach((botao) => {
    botao.addEventListener('click', () => mostrarAbaSettings(botao.dataset.settingsTab));
});

document.querySelectorAll('[data-api-aba]').forEach((botao) => {
    botao.addEventListener('click', () => mostrarAbaDeApis(botao.dataset.apiAba));
});

async function gravarPreferencia(corpo, desfazer) {
    try {
        const resp = await fetch('/api/settings/parcial', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(corpo)
        });
        const resultado = await resp.json();
        if (!resp.ok || !resultado.ok) throw new Error((resultado && resultado.error) || 'resposta invalida');
    } catch (erro) {
        desfazer();
        showAlert('Nao consegui gravar a preferencia: ' + erro.message);
    }
}

function mostrarErroServico(nomeCampo, texto) {
    const input = document.querySelector('[data-balao="' + nomeCampo + '"] .settings-balao-entrada .settings-input');
    if (input) input.classList.add('error');
    const alvo = document.getElementById('servico-erro');
    if (!alvo) {
        showAlert(texto);
        return;
    }
    alvo.textContent = texto;
    alvo.classList.remove('hidden');
}

function limparErroServico() {
    document.querySelectorAll('.settings-input.error').forEach((campo) => {
        campo.classList.remove('error');
    });
    const alvo = document.getElementById('servico-erro');
    if (!alvo) return;
    alvo.textContent = '';
    alvo.classList.add('hidden');
}

const SERVICOS = {
    busca: {
        campo: 'busca',
        estah: () => state.settingsBuscaProvedor === 'auto',
        por: (ligado) => {
            state.settingsBuscaProvedor = ligado ? 'auto' : 'deepseek';
            aplicarServico('busca', ligado);
        },
        corpo: (ligado) => ({ busca: { provedor: ligado ? 'auto' : 'deepseek' } }),
        falta: () => {
            const chave = dom.inputTavilyKey ? dom.inputTavilyKey.value.trim() : '';
            return chave ? '' : 'Insira a chave do Tavily antes de ligar a pesquisa.';
        }
    },
    imagem: {
        campo: 'imagem',
        estah: () => state.settingsImagensPremium,
        por: (ligado) => aplicarImagensPremium(ligado),
        corpo: (ligado) => ({ imagens: { premium: ligado } }),
        falta: () => {
            const studio = dom.inputGeminiKey ? dom.inputGeminiKey.value.trim() : '';
            if (studio || state.settingsVertexJsonData) return '';
            return 'Insira a chave do Gemini antes de ligar a geração de imagens.';
        }
    },
    cloudflare: {
        campo: 'cloudflare',
        estah: () => !state.settingsImagensPremium,
        por: (ligado) => aplicarImagensPremium(!ligado),
        corpo: (ligado) => ({ imagens: { premium: !ligado } }),
        falta: () => {
            const conta = inputCloudConta ? inputCloudConta.value.trim() : '';
            const chave = inputCloudChave ? inputCloudChave.value.trim() : '';
            if (conta && chave) return '';
            return 'Insira a conta e o token do Cloudflare antes de ligar.';
        }
    },
    video: {
        campo: 'video',
        estah: () => state.settingsVideosAtivo,
        por: (ligado) => {
            state.settingsVideosAtivo = ligado;
            aplicarServico('video', ligado);
        },
        corpo: (ligado) => ({ videos: { ativo: ligado } }),
        falta: () => {
            const chave = inputVideoKey ? inputVideoKey.value.trim() : '';
            return chave ? '' : 'Insira a chave do fal.ai antes de ligar o gerador de vídeo.';
        }
    },
    gpu: {
        campo: 'deepseek',
        estah: () => state.settingsGpuLocal,
        por: (ligado) => aplicarGpuLocal(ligado),
        corpo: (ligado) => ({ gpu: { local: ligado } }),
        falta: () => ''
    }
};

async function alternarServico(nome) {
    const servico = SERVICOS[nome];
    if (!servico) return;
    const ligar = !servico.estah();
    if (ligar) {
        const falta = servico.falta();
        if (falta) {
            mostrarErroServico(servico.campo, falta);
            return;
        }
    }
    limparErroServico();
    servico.por(ligar);
    await gravarPreferencia(servico.corpo(ligar), () => servico.por(!ligar));
}

const btnGpu = document.getElementById('btn-servico-gpu');
if (btnGpu) btnGpu.addEventListener('click', () => alternarServico('gpu'));

function balaoDe(nome) {
    return document.querySelector('.settings-info-balao[data-balao="' + nome + '"]');
}

const BALOES = {
    deepseek: {
        temChave: () => !!(dom.inputDeepseekKey && dom.inputDeepseekKey.value.trim()),
        ativo: () => !!state.settingsDeepseekEnabled
    },
    google: {
        temChave: () => !!((dom.inputGeminiKey && dom.inputGeminiKey.value.trim()) || state.settingsVertexJsonData),
        ativo: () => !!state.settingsGeminiEnabled
    },
    busca: {
        temChave: () => !!(dom.inputTavilyKey && dom.inputTavilyKey.value.trim()),
        ativo: () => state.settingsBuscaProvedor === 'auto'
    },
    imagem: {
        temChave: () => !!((dom.inputGeminiKey && dom.inputGeminiKey.value.trim()) || state.settingsVertexJsonData),
        ativo: () => !!state.settingsImagensPremium
    },
    cloudflare: {
        temChave: () => !!(inputCloudConta && inputCloudConta.value.trim() && inputCloudChave && inputCloudChave.value.trim()),
        ativo: () => !state.settingsImagensPremium
    },
    video: {
        temChave: () => !!(inputVideoKey && inputVideoKey.value.trim()),
        ativo: () => !!state.settingsVideosAtivo
    },
    vertex: {
        temChave: () => !!state.settingsVertexJsonData,
        ativo: () => true
    }
};

function pintarBalao(nome) {
    const balao = balaoDe(nome);
    const info = BALOES[nome];
    if (!balao || !info) return;
    const temChave = !!info.temChave();
    if (balao.dataset.estado !== 'entrada') {
        balao.dataset.estado = temChave ? 'chave' : 'sem';
    }
    const estado = balao.dataset.estado;
    const conectar = balao.querySelector('.settings-balao-conectar');
    const entrada = balao.querySelector('.settings-balao-entrada');
    const link = balao.querySelector('.settings-balao-link');
    const inserir = balao.querySelector('[data-acao="inserir-chave"]');
    const alternar = balao.querySelector('.settings-balao-toggle');
    const selo = balao.querySelector('.settings-balao-estado');
    const ativo = !!info.ativo();
    if (conectar) conectar.classList.toggle('hidden', estado === 'entrada');
    if (entrada) entrada.classList.toggle('hidden', estado !== 'entrada');
    if (link) link.classList.toggle('hidden', temChave);
    if (inserir) inserir.classList.toggle('hidden', temChave && ativo);
    if (alternar) {
        alternar.classList.toggle('hidden', !temChave);
        alternar.textContent = ativo ? 'Desativar' : 'Ativar';
    }
    if (selo) selo.classList.toggle('hidden', !(temChave && ativo));
}

function pintarBaloes() {
    Object.keys(BALOES).forEach(pintarBalao);
}

function abrirEntradaDoBalao(nome) {
    const balao = balaoDe(nome);
    if (!balao || !balao.querySelector('.settings-balao-entrada')) return;
    limparErroServico();
    limparErroDeepseek();
    limparErroGemini();
    balao.dataset.estado = 'entrada';
    pintarBalao(nome);
    const campo = balao.querySelector('.settings-balao-entrada .settings-input');
    if (campo) campo.focus();
}

async function voltarDoBalao(nome) {
    const balao = balaoDe(nome);
    const info = BALOES[nome];
    if (!balao || !info) return;
    balao.dataset.estado = '';
    const tem = info.temChave();
    pintarBalao(nome);
    if (!tem) return;
    if (nome === 'deepseek') {
        if (!validarChaveDeepseek(dom.inputDeepseekKey.value.trim())) {
            balao.dataset.estado = 'entrada';
            pintarBalao(nome);
            mostrarErroDeepseek();
            return;
        }
        limparErroDeepseek();
        aplicarEstadoToggleDeepseek(true);
    } else if (nome === 'google') {
        if (!state.settingsVertexJsonData && !validarChaveStudio(dom.inputGeminiKey.value.trim())) {
            balao.dataset.estado = 'entrada';
            pintarBalao(nome);
            mostrarErroGemini();
            return;
        }
        limparErroGemini();
        aplicarEstadoToggleGemini(true);
    } else if (nome === 'busca') {
        limparErroServico();
        state.settingsBuscaProvedor = 'auto';
        aplicarServico('busca', true);
    } else if (nome === 'cloudflare') {
        limparErroServico();
        await salvarCloudflare();
        state.settingsImagensPremium = false;
        aplicarImagensPremium(false);
    } else if (nome === 'video') {
        limparErroServico();
        state.settingsVideosAtivo = true;
        aplicarServico('video', true);
    }
    await salvarConfiguracoes({ alertar: false });
    pintarBaloes();
}

function posicionarMenuDoBalao(botao, menu) {
    const caixa = botao.getBoundingClientRect();
    const tamanho = menu.getBoundingClientRect();
    const area = botao.closest('#settings-modal-content') || document.body;
    const origem = area.getBoundingClientRect();
    const acima = caixa.top - tamanho.height - 6;
    const topo = acima >= origem.top ? acima : caixa.bottom + 6;
    menu.style.left = Math.round(Math.max(origem.left, caixa.right - tamanho.width) - origem.left) + 'px';
    menu.style.top = Math.round(topo - origem.top) + 'px';
}

async function alternarChaveDoBalao(nome) {
    const info = BALOES[nome];
    if (!info || !info.temChave()) {
        abrirEntradaDoBalao(nome);
        return;
    }
    const ligar = !info.ativo();
    if (nome === 'deepseek') {
        if (ligar && !validarChaveDeepseek(dom.inputDeepseekKey.value.trim())) {
            mostrarErroDeepseek();
            return;
        }
        if (ligar) limparErroDeepseek();
        aplicarEstadoToggleDeepseek(ligar);
        pintarBaloes();
        await salvarConfiguracoes({ alertar: false });
        return;
    }
    if (nome === 'google') {
        if (ligar && !state.settingsVertexJsonData && !validarChaveStudio(dom.inputGeminiKey.value.trim())) {
            mostrarErroGemini();
            return;
        }
        if (ligar) limparErroGemini();
        aplicarEstadoToggleGemini(ligar);
        pintarBaloes();
        await salvarConfiguracoes({ alertar: false });
        return;
    }
    await alternarServico(nome);
    pintarBaloes();
}

Object.keys(BALOES).forEach((nome) => {
    const balao = balaoDe(nome);
    if (!balao) return;
    const conectar = balao.querySelector('.settings-balao-conectar');
    const menu = balao.querySelector('.settings-balao-menu');
    const alternar = balao.querySelector('.settings-balao-toggle');
    const voltar = balao.querySelector('.settings-balao-voltar');
    if (conectar && menu) {
        conectar.addEventListener('click', (evento) => {
            evento.stopPropagation();
            const abrir = menu.classList.contains('hidden');
            fecharMenus();
            menu.classList.toggle('hidden', !abrir);
            conectar.classList.toggle('aberto', abrir);
            conectar.setAttribute('aria-expanded', abrir ? 'true' : 'false');
            if (abrir) posicionarMenuDoBalao(conectar, menu);
        });
        const inserir = menu.querySelector('[data-acao="inserir-chave"]');
        if (inserir) {
            inserir.addEventListener('click', (evento) => {
                evento.stopPropagation();
                fecharMenus();
                conectar.classList.remove('aberto');
                conectar.setAttribute('aria-expanded', 'false');
                if (nome === 'imagem') {
                    mostrarAbaDeApis('google');
                    abrirEntradaDoBalao('google');
                    return;
                }
                abrirEntradaDoBalao(nome);
            });
        }
        const link = menu.querySelector('.settings-balao-link');
        if (link) link.addEventListener('click', () => fecharMenus());
        if (alternar) {
            alternar.addEventListener('click', async (evento) => {
                evento.stopPropagation();
                await alternarChaveDoBalao(nome);
                pintarBaloes();
                if (!menu.classList.contains('hidden')) posicionarMenuDoBalao(conectar, menu);
            });
        }
    }
    if (voltar) voltar.addEventListener('click', () => voltarDoBalao(nome));
});

pintarBaloes();

const balaoVertex = balaoDe('vertex');
const anexarVertex = balaoVertex ? balaoVertex.querySelector('[data-acao="anexar-chave"]') : null;
const vertexJsonInput = document.getElementById('vertex-json-input');
if (anexarVertex && vertexJsonInput) {
    anexarVertex.addEventListener('click', (evento) => {
        evento.stopPropagation();
        fecharMenus();
        const botao = balaoVertex.querySelector('.settings-balao-conectar');
        if (botao) {
            botao.classList.remove('aberto');
            botao.setAttribute('aria-expanded', 'false');
        }
        vertexJsonInput.click();
    });
    vertexJsonInput.addEventListener('change', () => {
        const file = vertexJsonInput.files && vertexJsonInput.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = async () => {
            try {
                const json = JSON.parse(reader.result);
                state.settingsVertexJsonName = file.name;
                state.settingsVertexJsonData = json;
                state.settingsVertexMode = true;
                limparErroGemini();
                aplicarEstadoToggleGemini(true);
                pintarBaloes();
                await salvarConfiguracoes({ alertar: false });
            } catch (erro) {
                showAlert('Ficheiro JSON inválido. Selecione a conta de serviço do Vertex AI.');
            }
            vertexJsonInput.value = '';
        };
        reader.readAsText(file);
    });
}

const blocoOpcionais = document.getElementById('bloco-api-opcionais');
const btnOpcionais = document.getElementById('btn-explorar-opcionais');

function alternarOpcionais(abrir) {
    if (!blocoOpcionais || !btnOpcionais) return;
    const aberto = typeof abrir === 'boolean' ? abrir : !blocoOpcionais.classList.contains('aberto');
    blocoOpcionais.classList.toggle('aberto', aberto);
    btnOpcionais.classList.toggle('on', aberto);
    btnOpcionais.textContent = aberto ? 'Ocultar' : 'Explorar';
    btnOpcionais.setAttribute('aria-expanded', aberto ? 'true' : 'false');
    btnOpcionais.title = aberto ? 'Ocultar os serviços opcionais' : 'Mostrar os serviços opcionais';
    if (aberto) {
        pintarBaloes();
        return;
    }
    limparErroServico();
    fecharMenus();
    ['busca', 'imagem', 'cloudflare', 'video'].forEach((nome) => {
        const balao = balaoDe(nome);
        if (balao && balao.dataset.estado === 'entrada') {
            balao.dataset.estado = '';
            pintarBalao(nome);
        }
    });
}

if (btnOpcionais) btnOpcionais.addEventListener('click', () => alternarOpcionais());


async function salvarCloudflare() {
    const corpo = {
        id: 'cloudflare',
        titulo: 'Cloudflare',
        categoria: 'api',
        campos: {
            conta: inputCloudConta ? inputCloudConta.value.trim() : '',
            chave: inputCloudChave ? inputCloudChave.value.trim() : '',
        },
    };
    try {
        const resp = await fetch('/api/cofre', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(corpo),
        });
        const dados = await resp.json();
        if (!resp.ok || !dados.ok) {
            showAlert('Nao guardei a conta do Cloudflare: ' + (dados.error || 'resposta invalida'));
        }
    } catch (erro) {
        showAlert('Nao guardei a conta do Cloudflare: ' + erro.message);
    }
}

async function _lerCloudflare() {
    try {
        const resp = await fetch('/api/cofre?revelar=1');
        if (!resp.ok) return;
        const dados = await resp.json();
        const entrada = (dados.entradas || []).find((item) => item.id === 'cloudflare');
        const campos = (entrada && entrada.campos) || {};
        _preencherCampo(inputCloudConta, campos.conta || '');
        _preencherCampo(inputCloudChave, campos.chave || '');
        pintarBalao('cloudflare');
    } catch (e) {
        console.log('cloudflare: cofre indisponivel', e);
    }
}

if (inputVideoKey) {
    inputVideoKey.addEventListener('change', async () => {
        await salvarConfiguracoes({ alertar: false });
    });
}

[inputCloudConta, inputCloudChave].forEach((campo) => {
    if (!campo) return;
    campo.addEventListener('change', salvarCloudflare);
});

[dom.inputTavilyKey, inputVideoKey].forEach((campo) => {
    if (!campo) return;
    campo.addEventListener('input', limparErroServico);
});

ligarEventosCofre();
_pintarOlhinhoDasChaves();
atualizarTipoInputs();

precarregar([precarregarSettings, precarregarCofre, precarregarSkills, precarregarCatalogoSkills, precarregarMcp, precarregarConectores, precarregarUsoDados, precarregarMemorias, precarregarTextosDeMemorias, precarregarConhecimento]);