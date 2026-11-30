"""
Barramento de eventos da Mel.

Compatível com contracts/CONTRATOS.md:
- Estados do avatar: idle | ouvindo | pensando | falando | feliz | confusa | alerta | dormindo
- Eventos em JSON:
  {"tipo": "estado", "valor": "pensando"}
  {"tipo": "fala", "texto": "...", "audio_path": "..."}
  {"tipo": "acao", "nome": "abrir_app", "status": "ok|erro|confirmacao|em_andamento", "detalhe": "...", "inicio": "AAAA-MM-DDTHH:MM:SS"}
"""
import json
import threading
import time
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional
from dataclasses import dataclass, asdict


class EstadoAvatar(str, Enum):
    """Estados válidos do avatar conforme CONTRATOS.md."""
    IDLE = "idle"
    OUVINDO = "ouvindo"
    PENSANDO = "pensando"
    FALANDO = "falando"
    FELIZ = "feliz"
    CONFUSA = "confusa"
    ALERTA = "alerta"
    DORMINDO = "dormindo"


class TipoEvento(str, Enum):
    """Tipos de eventos do barramento."""
    ESTADO = "estado"
    FALA = "fala"
    ACAO = "acao"


@dataclass
class EventoEstado:
    """Evento de mudança de estado do avatar."""
    tipo: str = TipoEvento.ESTADO.value
    valor: str = EstadoAvatar.IDLE.value

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


@dataclass
class EventoFala:
    """Evento de fala da Mel."""
    tipo: str = TipoEvento.FALA.value
    texto: str = ""
    audio_path: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


@dataclass
class EventoAcao:
    """Evento de ação/execução de ferramenta."""
    tipo: str = TipoEvento.ACAO.value
    nome: str = ""
    status: str = "em_andamento"  # ok | erro | confirmacao | em_andamento
    detalhe: str = ""
    inicio: str = ""

    def __post_init__(self):
        if not self.inicio:
            self.inicio = datetime.now().isoformat()

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)


class BarramentoEventos:
    """
    Barramento de eventos thread-safe para comunicação entre componentes.
    
    Publica eventos de estado, fala e ação conforme CONTRATOS.md.
    Permite registro de callbacks para consumo assíncrono.
    """
    
    def __init__(self):
        self._callbacks: Dict[TipoEvento, List[Callable[[Any], None]]] = {
            TipoEvento.ESTADO: [],
            TipoEvento.FALA: [],
            TipoEvento.ACAO: [],
        }
        self._lock = threading.RLock()
        self._historico: List[str] = []
        self._max_historico = 1000
    
    def registrar_callback(self, tipo: TipoEvento, callback: Callable[[Any], None]) -> None:
        """Registra um callback para receber eventos de um tipo específico."""
        with self._lock:
            self._callbacks[tipo].append(callback)
    
    def remover_callback(self, tipo: TipoEvento, callback: Callable[[Any], None]) -> None:
        """Remove um callback registrado."""
        with self._lock:
            if callback in self._callbacks[tipo]:
                self._callbacks[tipo].remove(callback)
    
    def emitir_estado(self, estado: EstadoAvatar) -> None:
        """Emite evento de mudança de estado do avatar."""
        evento = EventoEstado(valor=estado.value)
        self._publicar(TipoEvento.ESTADO, evento)
    
    def emitir_fala(self, texto: str, audio_path: str = "") -> None:
        """Emite evento de fala com texto e caminho de áudio opcional."""
        evento = EventoFala(texto=texto, audio_path=audio_path)
        self._publicar(TipoEvento.FALA, evento)
    
    def emitir_acao(self, nome: str, status: str, detalhe: str = "") -> None:
        """Emite evento de ação de ferramenta."""
        evento = EventoAcao(nome=nome, status=status, detalhe=detalhe)
        self._publicar(TipoEvento.ACAO, evento)
    
    def _publicar(self, tipo: TipoEvento, evento: Any) -> None:
        """Publica evento para todos os callbacks registrados."""
        json_evento = evento.to_json()
        
        with self._lock:
            self._historico.append(json_evento)
            if len(self._historico) > self._max_historico:
                self._historico.pop(0)
            callbacks = list(self._callbacks[tipo])
        
        for callback in callbacks:
            try:
                callback(evento)
            except Exception:
                # Evita que erro em callback quebre o barramento
                pass
    
    def obter_historico(self, tipo: Optional[TipoEvento] = None, limite: int = 100) -> List[str]:
        """Retorna histórico de eventos, opcionalmente filtrado por tipo."""
        with self._lock:
            if tipo is None:
                return self._historico[-limite:]
            # Filtrar por tipo (precisa parsear JSON)
            resultado = []
            for evento_json in reversed(self._historico):
                try:
                    evento = json.loads(evento_json)
                    if evento.get("tipo") == tipo.value:
                        resultado.append(evento_json)
                        if len(resultado) >= limite:
                            break
                except json.JSONDecodeError:
                    continue
            return list(reversed(resultado))
    
    def limpar_historico(self) -> None:
        """Limpa o histórico de eventos."""
        with self._lock:
            self._historico.clear()


# Instância global do barramento (singleton)
_barramento_global: Optional[BarramentoEventos] = None
_barramento_lock = threading.Lock()


def obter_barramento() -> BarramentoEventos:
    """Retorna a instância singleton do barramento de eventos."""
    global _barramento_global
    if _barramento_global is None:
        with _barramento_lock:
            if _barramento_global is None:
                _barramento_global = BarramentoEventos()
    return _barramento_global


def resetar_barramento() -> BarramentoEventos:
    """Recria o singleton (útil em testes e demos mockadas)."""
    global _barramento_global
    with _barramento_lock:
        _barramento_global = BarramentoEventos()
        return _barramento_global


def emitir_estado_global(estado: EstadoAvatar) -> None:
    """Função de conveniência para emitir estado via barramento global."""
    obter_barramento().emitir_estado(estado)


def emitir_fala_global(texto: str, audio_path: str = "") -> None:
    """Função de conveniência para emitir fala via barramento global."""
    obter_barramento().emitir_fala(texto, audio_path)


def emitir_acao_global(nome: str, status: str, detalhe: str = "") -> None:
    """Função de conveniência para emitir ação via barramento global."""
    obter_barramento().emitir_acao(nome, status, detalhe)
