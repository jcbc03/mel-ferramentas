// Mel Avatar - Componente principal
// Estados: idle, ouvindo, pensando, falando, feliz, confusa, alerta, dormindo

import { listen } from '@tauri-apps/api/event';
import { invoke } from '@tauri-apps/api/core';

/**
 * Gerenciador do Avatar da Mel
 * Controla estados, animações, lip sync e interações
 */
class MelAvatar {
    constructor() {
        this.state = 'idle';
        this.muted = false;
        this.paused = false;
        this.dragging = false;
        this.dragOffset = { x: 0, y: 0 };
        
        // Elementos DOM
        this.wrapper = document.getElementById('avatarWrapper');
        this.svg = document.getElementById('avatarSvg');
        this.group = document.getElementById('avatarGroup');
        this.estadoIndicador = document.getElementById('estadoIndicador');
        this.btnMudo = document.getElementById('btnMudo');
        this.btnPausar = document.getElementById('btnPausar');
        this.btnFechar = document.getElementById('btnFechar');
        
        // Elementos SVG para animação
        this.olhoEsq = document.getElementById('olho-esq');
        this.olhoDir = document.getElementById('olho-dir');
        this.pupilaEsq = this.olhoEsq?.querySelector('.pupila');
        this.pupilaDir = this.olhoDir?.querySelector('.pupila');
        this.irisEsq = this.olhoEsq?.querySelector('.iris');
        this.irisDir = this.olhoDir?.querySelector('.iris');
        this.bocaPath = document.getElementById('boca-path');
        this.sobrancelhaEsq = document.getElementById('sobrancelha-esq');
        this.sobrancelhaDir = document.getElementById('sobrancelha-dir');
        this.bochechas = document.getElementById('bochechas');
        
        // Visemas para lip sync
        this.visemaAtual = 'sil';
        this.visemaFrames = [];
        this.visemaIndex = 0;
        this.visemaPlaying = false;
        this.visemaStartTime = 0;
        
        // Timers
        this.blinkTimer = null;
        this.breathingEnabled = true;
        this.visemaAnimationFrame = null;
        
        // Configurações
        this.config = {
            blinkIntervalMin: 3000,  // 3 segundos
            blinkIntervalMax: 6000,  // 6 segundos
            blinkDuration: 150,
            transitionDuration: 300,
            breathingDuration: 4000,
            lipSyncFps: 30,
        };
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.startBreathing();
        this.startRandomBlink();
        this.setupTauriListeners();
        this.updateEstadoIndicador();
        
        // Estado inicial
        this.setState('idle');
        
        console.log('Mel Avatar inicializado');
    }
    
    setupEventListeners() {
        // Arrastar janela
        this.wrapper.addEventListener('mousedown', (e) => this.startDrag(e));
        document.addEventListener('mousemove', (e) => this.onDrag(e));
        document.addEventListener('mouseup', () => this.endDrag());
        
        // Touch para mobile
        this.wrapper.addEventListener('touchstart', (e) => this.startDrag(e.touches[0]), { passive: false });
        document.addEventListener('touchmove', (e) => this.onDrag(e.touches[0]), { passive: false });
        document.addEventListener('touchend', () => this.endDrag());
        
        // Controles
        this.btnMudo.addEventListener('click', () => this.toggleMudo());
        this.btnPausar.addEventListener('click', () => this.togglePausar());
        this.btnFechar.addEventListener('click', () => this.close());
        
        // Teclado
        document.addEventListener('keydown', (e) => this.handleKeydown(e));
        
        // Previne seleção de texto durante drag
        this.wrapper.addEventListener('dragstart', (e) => e.preventDefault());
    }
    
    async setupTauriListeners() {
        try {
            // Escuta eventos do barramento do Núcleo
            await listen('estado', (event) => {
                const estado = event.payload?.valor || event.payload;
                if (estado) this.setState(estado);
            });
            
            await listen('fala', (event) => {
                const { texto, audio_path } = event.payload || {};
                if (texto) this.onFala(texto, audio_path);
            });
            
            await listen('visemes', (event) => {
                const visemes = event.payload;
                if (visemes && Array.isArray(visemes)) {
                    this.setVisemes(visemes);
                }
            });
            
            // Escuta comandos de controle
            await listen('mudo', (event) => {
                this.setMuted(event.payload);
            });
            
            await listen('pausar', (event) => {
                this.setPaused(event.payload);
            });
        } catch (error) {
            console.warn('Tauri events não disponíveis (modo standalone):', error.message);
            // Modo standalone com eventos simulados
            this.setupMockEvents();
        }
    }
    
    setupMockEvents() {
        // Para testes sem backend - simula eventos a cada poucos segundos
        const estados = ['idle', 'ouvindo', 'pensando', 'falando', 'feliz', 'confusa', 'alerta', 'dormindo'];
        let index = 0;
        
        setInterval(() => {
            if (!this.paused) {
                this.setState(estados[index]);
                index = (index + 1) % estados.length;
            }
        }, 4000);
        
        // Simula fala com visemas
        setInterval(() => {
            if (this.state === 'falando' && !this.paused) {
                this.simulateVisemes('Olá, eu sou a Mel, sua assistente virtual!');
            }
        }, 8000);
    }
    
    // === CONTROLE DE ESTADO ===
    
    setState(novoEstado) {
        const estadosValidos = ['idle', 'ouvindo', 'pensando', 'falando', 'feliz', 'confusa', 'alerta', 'dormindo'];
        
        if (!estadosValidos.includes(novoEstado)) {
            console.warn(Estado inválido: );
            return;
        }
        
        if (this.state === novoEstado) return;
        
        const estadoAnterior = this.state;
        this.state = novoEstado;
        
        // Atualiza classe no wrapper para CSS
        this.wrapper.className = 'avatar-wrapper';
        this.wrapper.classList.add(vatar-state-);
        
        // Inicia/para animações específicas do estado
        this.onStateChange(estadoAnterior, novoEstado);
        
        // Atualiza indicador visual
        this.updateEstadoIndicador();
        
        // Notifica backend (se disponível)
        this.notifyStateChange(novoEstado);
        
        console.log(Estado alterado:  → );
    }
    
    onStateChange(anterior, novo) {
        // Para lip sync anterior
        this.stopVisemaAnimation();
        
        // Configurações por estado
        switch (novo) {
            case 'falando':
                this.startVisemaAnimation();
                break;
            case 'dormindo':
                this.stopBreathing();
                this.stopRandomBlink();
                break;
            case 'idle':
                if (anterior === 'dormindo') {
                    this.startBreathing();
                    this.startRandomBlink();
                }
                break;
        }
        
        // Animação de transição suave
        this.animateTransition();
    }
    
    animateTransition() {
        // Pequena escala para dar feedback visual da transição
        this.group.style.transition = 	ransform ms cubic-bezier(0.4, 0, 0.2, 1);
        this.group.style.transform = 'scale(1.02)';
        
        setTimeout(() => {
            this.group.style.transform = 'scale(1)';
        }, this.config.transitionDuration / 2);
    }
    
    updateEstadoIndicador() {
        const labels = {
            idle: 'IDLE',
            ouvindo: 'OUVINDO',
            pensando: 'PENSANDO',
            falando: 'FALANDO',
            feliz: 'FELIZ',
            confusa: 'CONFUSA',
            alerta: 'ALERTA',
            dormindo: 'DORMINDO',
        };
        this.estadoIndicador.textContent = labels[this.state] || this.state.toUpperCase();
    }
    
    async notifyStateChange(estado) {
        try {
            await invoke('set_state', { state: estado });
        } catch (error) {
            // Ignora erros se Tauri não estiver disponível
        }
    }
    
    // === RESPIRAÇÃO CONTÍNUA ===
    
    startBreathing() {
        if (!this.breathingEnabled) return;
        this.group.classList.add('respirar');
    }
    
    stopBreathing() {
        this.group.classList.remove('respirar');
    }
    
    // === PISCADA ALEATÓRIA (3-6s no idle) ===
    
    startRandomBlink() {
        this.stopRandomBlink();
        this.scheduleBlink();
    }
    
    stopRandomBlink() {
        if (this.blinkTimer) {
            clearTimeout(this.blinkTimer);
            this.blinkTimer = null;
        }
    }
    
    scheduleBlink() {
        if (this.state === 'dormindo') return; // Não pisca dormindo
        
        const interval = Math.random() * 
            (this.config.blinkIntervalMax - this.config.blinkIntervalMin) + 
            this.config.blinkIntervalMin;
        
        this.blinkTimer = setTimeout(() => {
            this.blink();
            this.scheduleBlink();
        }, interval);
    }
    
    blink() {
        if (this.state === 'dormindo') return;
        
        [this.olhoEsq, this.olhoDir].forEach(olho => {
            if (olho) {
                olho.classList.add('piscar');
                setTimeout(() => olho.classList.remove('piscar'), this.config.blinkDuration);
            }
        });
    }
    
    // === LIP SYNC / VISEMAS ===
    
    setVisemes(visemes) {
        this.visemaFrames = visemes;
        this.visemaIndex = 0;
        this.visemaStartTime = performance.now();
        
        if (this.state === 'falando') {
            this.startVisemaAnimation();
        }
    }
    
    startVisemaAnimation() {
        this.visemaPlaying = true;
        this.animateVisemas();
    }
    
    stopVisemaAnimation() {
        this.visemaPlaying = false;
        if (this.visemaAnimationFrame) {
            cancelAnimationFrame(this.visemaAnimationFrame);
            this.visemaAnimationFrame = null;
        }
        // Volta para visema de silêncio
        this.applyVisema('sil', 0);
    }
    
    animateVisemas() {
        if (!this.visemaPlaying || this.visemaFrames.length === 0) return;
        
        const now = performance.now();
        const elapsed = (now - this.visemaStartTime) / 1000; // segundos
        
        // Encontra frame atual baseado no tempo
        while (this.visemaIndex < this.visemaFrames.length - 1) {
            const nextFrame = this.visemaFrames[this.visemaIndex + 1];
            if (nextFrame.tempo > elapsed) break;
            this.visemaIndex++;
        }
        
        const frame = this.visemaFrames[this.visemaIndex];
        if (frame) {
            this.applyVisema(frame.visema, frame.amplitude);
        }
        
        // Continua animação
        if (this.visemaIndex < this.visemaFrames.length - 1) {
            this.visemaAnimationFrame = requestAnimationFrame(() => this.animateVisemas());
        } else {
            // Fim da fala
            setTimeout(() => {
                if (this.state === 'falando') {
                    this.setState('idle');
                }
            }, 500);
        }
    }
    
    applyVisema(visema, amplitude) {
        if (this.visemaAtual === visema && amplitude < 0.1) return;
        this.visemaAtual = visema;
        
        // Mapeia visema para forma da boca
        const bocaShapes = {
            'sil': { d: 'M150,280 Q200,310 250,280', width: 3 },
            'PP': { d: 'M150,280 Q200,305 250,280', width: 3 },  // p, b, m - boca fechada
            'FF': { d: 'M160,285 Q200,295 240,285', width: 2 },  // f, v - lábios tocando dentes
            'DD': { d: 'M155,280 Q200,300 245,280', width: 3 },  // t, d, n, l
            'kk': { d: 'M150,280 Q200,308 250,280', width: 3 },  // k, g
            'CH': { d: 'M155,280 Q200,302 245,280', width: 3 },  // ch, sh
            'SS': { d: 'M155,280 Q200,298 245,280', width: 2 },  // s, z
            'NN': { d: 'M155,280 Q200,300 245,280', width: 3 },  // n, nh
            'RR': { d: 'M150,280 Q200,305 250,280', width: 3 },  // r, rr
            'AA': { d: 'M140,280 Q200,325 260,280', width: 4 },  // a - boca bem aberta
            'E': { d: 'M145,280 Q200,315 255,280', width: 3 },   // e
            'I': { d: 'M150,280 Q200,305 250,280', width: 2 },   // i - boca mais fechada
            'O': { d: 'M160,275 Q200,320 240,275', width: 3 },   // o - boca arredondada
            'U': { d: 'M165,278 Q200,315 235,278', width: 2 },   // u - boca pequena arredondada
        };
        
        const shape = bocaShapes[visema] || bocaShapes['sil'];
        
        // Aplica amplitude (abre mais a boca se amplitude alta)
        let d = shape.d;
        if (amplitude > 0.5 && visema !== 'sil') {
            // Aumenta a abertura baseada na amplitude
            d = d.replace(/320|325|315/, (match) => Math.min(parseInt(match) + 10 * amplitude, 340));
        }
        
        if (this.bocaPath) {
            this.bocaPath.setAttribute('d', d);
            this.bocaPath.setAttribute('stroke-width', shape.width * (0.5 + amplitude));
        }
        
        // Anima dentes para visemas abertos
        const dentes = document.getElementById('dentes');
        if (dentes) {
            dentes.style.opacity = ['AA', 'E', 'O'].includes(visema) && amplitude > 0.3 ? '1' : '0';
        }
    }
    
    // Simula visemas para teste
    simulateVisemes(texto) {
        const generator = new LipSyncGenerator({ fps: 30 });
        const data = generator.gerar_do_texto(texto, 3.0);
        this.setVisemes(data.frames);
    }
    
    // === CONTROLES ===
    
    toggleMudo() {
        this.muted = !this.muted;
        this.btnMudo.classList.toggle('ativo', this.muted);
        this.btnMudo.title = this.muted ? 'Ativar som' : 'Silenciar';
        this.btnMudo.querySelector('svg').innerHTML = this.muted 
            ? '<path d=\"M11 5L6 9H2v6h4l5 4V5z\"/><line x1=\"23\" y1=\"9\" x2=\"17\" y2=\"15\"/><line x1=\"17\" y1=\"9\" x2=\"23\" y2=\"15\"/>'
            : '<path d=\"M11 5L6 9H2v6h4l5 4V5z\"/>';
        this.notifyControl('mudo', this.muted);
    }
    
    setMuted(muted) {
        if (this.muted !== muted) {
            this.toggleMudo();
        }
    }
    
    togglePausar() {
        this.paused = !this.paused;
        this.btnPausar.classList.toggle('ativo', this.paused);
        this.btnPausar.title = this.paused ? 'Retomar' : 'Pausar';
        
        if (this.paused) {
            this.stopBreathing();
            this.stopRandomBlink();
            this.stopVisemaAnimation();
        } else {
            if (this.state !== 'dormindo') {
                this.startBreathing();
                this.startRandomBlink();
            }
            if (this.state === 'falando') {
                this.startVisemaAnimation();
            }
        }
        this.notifyControl('pausar', this.paused);
    }
    
    setPaused(paused) {
        if (this.paused !== paused) {
            this.togglePausar();
        }
    }
    
    async notifyControl(control, value) {
        try {
            await invoke(set_, { [control]: value });
        } catch (error) {
            // Ignora
        }
    }
    
    close() {
        // Esconde a janela (Tauri)
        try {
            const { appWindow } = await import('@tauri-apps/api/window');
            const window = appWindow;
            window.hide();
        } catch (error) {
            console.log('Fechar solicitado (modo standalone)');
        }
    }
    
    // === ARRASTAR JANELA ===
    
    startDrag(e) {
        if (e.target.closest('.btn-controle')) return; // Não arrasta se clicar nos botões
        
        this.dragging = true;
        this.wrapper.classList.add('dragging');
        
        const rect = this.wrapper.getBoundingClientRect();
        this.dragOffset.x = e.clientX - rect.left;
        this.dragOffset.y = e.clientY - rect.top;
        
        e.preventDefault();
    }
    
    onDrag(e) {
        if (!this.dragging) return;
        
        const x = e.clientX - this.dragOffset.x;
        const y = e.clientY - this.dragOffset.y;
        
        // Move a janela via Tauri
        this.moveWindow(x, y);
    }
    
    endDrag() {
        this.dragging = false;
        this.wrapper.classList.remove('dragging');
    }
    
    async moveWindow(x, y) {
        try {
            const { appWindow } = await import('@tauri-apps/api/window');
            const window = appWindow;
            await window.setPosition(new { x: Math.round(x), y: Math.round(y) });
        } catch (error) {
            // Modo standalone - apenas log
        }
    }
    
    // === TECLADO ===
    
    handleKeydown(e) {
        switch (e.key) {
            case 'Escape':
                this.close();
                break;
            case ' ':
                if (e.target === document.body) {
                    e.preventDefault();
                    this.togglePausar();
                }
                break;
            case 'm':
            case 'M':
                if (e.target === document.body) {
                    this.toggleMudo();
                }
                break;
            case '1': this.setState('idle'); break;
            case '2': this.setState('ouvindo'); break;
            case '3': this.setState('pensando'); break;
            case '4': this.setState('falando'); break;
            case '5': this.setState('feliz'); break;
            case '6': this.setState('confusa'); break;
            case '7': this.setState('alerta'); break;
            case '8': this.setState('dormindo'); break;
        }
    }
    
    // === API PÚBLICA ===
    
    // Para uso externo (barramento, etc.)
    onFala(texto, audioPath) {
        this.setState('falando');
        if (audioPath) {
            // TODO: tocar áudio
        }
        this.simulateVisemes(texto);
    }
    
    getState() {
        return this.state;
    }
    
    isMuted() {
        return this.muted;
    }
    
    isPaused() {
        return this.paused;
    }
}

// Gerador de Lip Sync simplificado (port do Python)
class LipSyncGenerator {
    constructor(options = {}) {
        this.fps = options.fps || 30;
        this.frameDuration = 1 / this.fps;
    }
    
    gerar_do_texto(texto, duracao_estimada = null) {
        const frames = [];
        const palavras = texto.trim().split(/\s+/);
        
        if (!duracao_estimada) {
            duracao_estimada = Math.max(palavras.length * 0.35, 1.0);
        }
        
        const tempoPorPalavra = duracao_estimada / palavras.length;
        let tempoAtual = 0;
        
        // Frame inicial de silêncio
        frames.push({ tempo: 0, visema: 'sil', amplitude: 0, fonema: '', palavra: '' });
        
        for (const palavra of palavras) {
            const visema = this.palavraParaVisema(palavra);
            const numFrames = Math.max(1, Math.round(tempoPorPalavra / this.frameDuration));
            
            for (let i = 0; i < numFrames; i++) {
                const t = tempoAtual + i * this.frameDuration;
                const progresso = i / Math.max(numFrames - 1, 1);
                const amplitude = this.envelopePalavra(progresso);
                
                frames.push({
                    tempo: Math.round(t * 1000) / 1000,
                    visema,
                    amplitude: Math.round(amplitude * 1000) / 1000,
                    fonema: '',
                    palavra
                });
            }
            tempoAtual += numFrames * this.frameDuration;
        }
        
        // Frame final
        frames.push({ 
            tempo: Math.round(tempoAtual * 1000) / 1000, 
            visema: 'sil', 
            amplitude: 0, 
            fonema: '', 
            palavra: '' 
        });
        
        return { frames, duracao_total: tempoAtual, fps: this.fps, texto_original: texto };
    }
    
    palavraParaVisema(palavra) {
        const limpa = palavra.toLowerCase().replace(/[^a-zãõáéíóúâêôàçü]/g, '');
        if (!limpa) return 'sil';
        
        // Pega a última vogal (geralmente a tônica)
        const vogais = limpa.match(/[aãáâeéêiíoóôõuúü]/g);
        if (vogais) {
            const ultima = vogais[vogais.length - 1];
            const mapa = {
                'a': 'AA', 'ã': 'AA', 'á': 'AA', 'â': 'AA',
                'e': 'E', 'é': 'E', 'ê': 'E',
                'i': 'I', 'í': 'I',
                'o': 'O', 'ó': 'O', 'ô': 'O', 'õ': 'O',
                'u': 'U', 'ú': 'U', 'ü': 'U',
            };
            return mapa[ultima] || 'AA';
        }
        
        // Consoantes
        const primeira = limpa[0];
        const consoantes = {
            'p': 'PP', 'b': 'PP', 'm': 'PP',
            'f': 'FF', 'v': 'FF',
            't': 'DD', 'd': 'DD', 'n': 'DD', 'l': 'DD',
            'k': 'kk', 'g': 'kk', 'c': 'kk', 'q': 'kk',
            's': 'SS', 'z': 'SS', 'x': 'SS',
            'r': 'RR', 'h': 'RR',
            'j': 'CH', 'ch': 'CH', 'sh': 'CH',
        };
        return consoantes[primeira] || 'sil';
    }
    
    envelopePalavra(progresso) {
        // ADSR simplificado
        if (progresso < 0.1) return progresso / 0.1;        // Attack
        if (progresso < 0.7) return 1.0;                     // Sustain
        return 1.0 - (progresso - 0.7) / 0.3;                // Release
    }
}

// Inicialização
let melAvatar = null;

document.addEventListener('DOMContentLoaded', () => {
    melAvatar = new MelAvatar();
    
    // Expõe globalmente para testes
    window.melAvatar = melAvatar;
    window.LipSyncGenerator = LipSyncGenerator;
    
    console.log('Mel Avatar pronto! Use window.melAvatar para testar.');
    console.log('Estados: idle, ouvindo, pensando, falando, feliz, confusa, alerta, dormindo');
    console.log('Teclas: 1-8 para estados, Espaço=pausar, M=mudo, ESC=fechar');
});

// Exporta para módulos
export { MelAvatar, LipSyncGenerator };