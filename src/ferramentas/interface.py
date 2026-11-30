"""
Interface pública das ferramentas da Mel.
Define os contratos (tipos e assinaturas) que as ações devem implementar.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from pathlib import Path


@dataclass
class ResultadoAcao:
    """Resultado padronizado de qualquer ação executada."""
    status: str  # "ok", "erro", "confirmacao", "em_andamento"
    mensagem: str
    dados: Optional[Dict[str, Any]] = None
    erro: Optional[str] = None
    requer_confirmacao: bool = False
    acao_id: Optional[str] = None


class FerramentaBase(ABC):
    """Classe base abstrata para todas as ferramentas."""
    
    @property
    @abstractmethod
    def nome(self) -> str:
        """Nome único da ferramenta."""
        pass
    
    @property
    @abstractmethod
    def descricao(self) -> str:
        """Descrição do que a ferramenta faz."""
        pass
    
    @classmethod
    def get_nome(cls) -> str:
        """Retorna o nome da ferramenta (para uso no decorator)."""
        raise NotImplementedError
    
    @classmethod
    def get_descricao(cls) -> str:
        """Retorna a descrição da ferramenta (para uso no decorator)."""
        raise NotImplementedError
    
    @abstractmethod
    def executar(self, **kwargs) -> ResultadoAcao:
        """Executa a ação principal da ferramenta."""
        pass
    
    @abstractmethod
    def validar_parametros(self, **kwargs) -> tuple[bool, str]:
        """Valida os parâmetros antes da execução."""
        pass


# Tipos de parâmetros para cada ferramenta

@dataclass
class ParametrosAbrirApp:
    """Parâmetros para abrir_app."""
    app: str
    args: Optional[List[str]] = None


@dataclass
class ParametrosExecutarComando:
    """Parâmetros para executar_comando."""
    comando: List[str]
    cwd: Optional[str] = None
    timeout: Optional[int] = None
    captura_saida: bool = True


@dataclass
class ParametrosCapturarTela:
    """Parâmetros para capturar_tela."""
    arquivo_saida: Optional[str] = None
    formato: str = "png"
    regiao: Optional[tuple[int, int, int, int]] = None  # x, y, largura, altura


@dataclass
class ParametrosLerArquivo:
    """Parâmetros para ler_arquivo."""
    caminho: str
    encoding: str = "utf-8"
    max_tamanho: Optional[int] = None


@dataclass
class ParametrosEscreverArquivo:
    """Parâmetros para escrever_arquivo."""
    caminho: str
    conteudo: str
    encoding: str = "utf-8"
    confirmacao: bool = False
    sobrescrever: bool = False


@dataclass
class ParametrosApagarArquivo:
    """Parâmetros para apagar_arquivo."""
    caminho: str
    confirmacao: bool = False


# Registro de ferramentas disponíveis
FERRAMENTAS_DISPONIVEIS: Dict[str, type] = {}


def registrar_ferramenta(cls: type) -> type:
    """Decorator para registrar uma ferramenta."""
    FERRAMENTAS_DISPONIVEIS[cls.get_nome()] = cls
    return cls


def obter_ferramenta(nome: str) -> Optional[type]:
    """Obtém uma classe de ferramenta pelo nome."""
    return FERRAMENTAS_DISPONIVEIS.get(nome)


def listar_ferramentas() -> List[str]:
    """Lista os nomes de todas as ferramentas registradas."""
    return list(FERRAMENTAS_DISPONIVEIS.keys())


def executar_ferramenta(nome: str, **kwargs) -> Dict[str, Any]:
    """
    Executa uma ferramenta registrada e devolve um dicionário serializável.
    Usado pelo Núcleo / Integrador (tool use).
    """
    cls = obter_ferramenta(nome)
    if cls is None:
        return {"erro": f"Ferramenta não encontrada: {nome}", "status": "erro"}
    instancia = cls()
    resultado = instancia.executar(**kwargs)
    return {
        "status": getattr(resultado.status, "value", resultado.status),
        "mensagem": resultado.mensagem,
        "dados": resultado.dados,
        "erro": resultado.erro,
        "requer_confirmacao": resultado.requer_confirmacao,
        "acao_id": resultado.acao_id,
    }
