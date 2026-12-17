"""
Módulo de Aprendizado Avançado - Sylph 
=================================================
Sistemas de aprendizado contínuo e evolucional para rede neural artificial.

Este módulo implementa:
- Aprendizado Contínuo: Adaptação em tempo real baseada em fluxo de dados
- Aprendizado Evolucional: Otimização através de algoritmos genéticos e neuroevolução

Versão: 2.0.1
Autor: Sistema Sylph
Data: Março 2026
"""

import logging
from pathlib import Path
from typing import Optional, Dict, Any, Union, Callable, TypeVar, cast
from functools import wraps
import time
import importlib

# Configuração de logging específica para o módulo
_logger = logging.getLogger(__name__)
_logger.setLevel(logging.INFO)
_logger.addHandler(logging.NullHandler())  # Evita warning "No handlers found"

# Adiciona um handler console apenas se não existir nenhum handler
if not _logger.handlers or isinstance(_logger.handlers[0], logging.NullHandler):
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(
        '%(asctime)s | %(name)-20s | %(levelname)-7s | %(message)s',
        datefmt='%H:%M:%S'
    ))
    _logger.addHandler(console_handler)

# Versão do módulo
__version__ = "2.0.1"
__author__ = "Sistema Sylph"
__license__ = "Proprietary - Sylph Research"
__copyright__ = "Copyright 2026, Sylph Systems"

# Dependências requeridas (nome -> versão mínima)
_REQUIRED_PACKAGES = {
    "numpy": "1.21.0",
    "scikit-learn": "1.0.0",
    "pandas": "1.3.0",
    "deap": "1.3.1",
}

# Flags de disponibilidade dos submódulos
_APRENDIZADO_CONTINUO_AVAILABLE = False
_APRENDIZADO_EVOLUCIONAL_AVAILABLE = False
AprendizadoContinuo = None
AprendizadoEvolucional = None


def _version_to_tuple(version_str: str) -> tuple:
    """Converte string de versão para tupla de inteiros para comparação."""
    import re
    # Remove sufixos como 'dev', 'rc', etc. e extrai apenas números
    clean = re.sub(r'([0-9]+(?:\.[0-9]+)*).*', r'\1', version_str)
    return tuple(int(x) for x in clean.split('.') if x.isdigit())


def _check_package_version(package_name: str, min_version: str) -> bool:
    """Verifica se um pacote está instalado e tem versão >= mínima."""
    try:
        module = importlib.import_module(package_name)
        # Tenta obter a versão de diferentes atributos comuns
        version_str = getattr(module, '__version__', None)
        if version_str is None:
            version_str = getattr(module, 'version', None)
        if version_str is None:
            # Para alguns pacotes como sklearn
            if package_name == 'scikit-learn':
                try:
                    from sklearn import __version__ as sk_version
                    version_str = sk_version
                except ImportError:
                    pass
        if version_str:
            return _version_to_tuple(version_str) >= _version_to_tuple(min_version)
        else:
            # Se não consegue determinar versão, assume que está ok
            _logger.warning(f"Não foi possível determinar a versão de {package_name}, assumindo compatível.")
            return True
    except ImportError:
        return False


def _check_dependencies() -> Dict[str, bool]:
    """
    Verifica todas as dependências necessárias.
    
    Returns:
        Dicionário com status de cada pacote (True se ok, False se faltando/desatualizado)
    """
    status = {}
    for package, min_version in _REQUIRED_PACKAGES.items():
        ok = _check_package_version(package, min_version)
        status[package] = ok
        if not ok:
            _logger.warning(
                f"Dependência {package} (>= {min_version}) não encontrada ou desatualizada. "
                f"Funcionalidades de aprendizado podem ser limitadas."
            )
    return status


def _try_import_submodules():
    """Tenta importar os submódulos de aprendizado contínuo e evolucional."""
    global AprendizadoContinuo, _APRENDIZADO_CONTINUO_AVAILABLE
    global AprendizadoEvolucional, _APRENDIZADO_EVOLUCIONAL_AVAILABLE
    
    try:
        continuo = importlib.import_module("rede_neural.continuo")
        AprendizadoContinuo = getattr(continuo, "AprendizadoContinuo", None)
        _APRENDIZADO_CONTINUO_AVAILABLE = AprendizadoContinuo is not None
    except ImportError:
        _APRENDIZADO_CONTINUO_AVAILABLE = False

    try:
        evolucional = importlib.import_module("rede_neural.evolucional")
        AprendizadoEvolucional = getattr(evolucional, "AprendizadoEvolucional", None)
        _APRENDIZADO_EVOLUCIONAL_AVAILABLE = AprendizadoEvolucional is not None
    except ImportError:
        _APRENDIZADO_EVOLUCIONAL_AVAILABLE = False


# Verifica dependências e submódulos (executado na importação)
_dependencies_status = _check_dependencies()
_try_import_submodules()


# Tipo para os sistemas de aprendizado
SistemaTipo = Union['AprendizadoContinuo', 'AprendizadoEvolucional']


class SistemaAprendizadoFactory:
    """Fábrica para criação de sistemas de aprendizado (padrão Singleton opcional)."""
    
    _instances: Dict[str, SistemaTipo] = {}
    _use_singleton = False
    
    @classmethod
    def configure(cls, use_singleton: bool = False) -> None:
        """
        Configura o comportamento da fábrica.
        
        Args:
            use_singleton: Se True, reutiliza instâncias já criadas para o mesmo tipo/config.
        """
        cls._use_singleton = use_singleton
    
    @classmethod
    def criar_sistema(cls, tipo: str, config: Optional[Dict[str, Any]] = None) -> SistemaTipo:
        """
        Cria (ou obtém) um sistema de aprendizado baseado no tipo especificado.
        
        Args:
            tipo: 'continuo' ou 'evolucional'
            config: Configurações opcionais para o sistema
            
        Returns:
            Instância do sistema de aprendizado
            
        Raises:
            ValueError: Se o tipo for inválido
            ImportError: Se o módulo necessário não estiver disponível
        """
        config = config or {}
        tipo = tipo.lower()
        
        if tipo == 'continuo':
            if not _APRENDIZADO_CONTINUO_AVAILABLE:
                raise ImportError("Módulo AprendizadoContinuo não disponível. Verifique as dependências.")
            if cls._use_singleton and 'continuo' in cls._instances:
                return cls._instances['continuo']
            instance = AprendizadoContinuo(**config)  # type: ignore
            if cls._use_singleton:
                cls._instances['continuo'] = instance
            return instance
        
        elif tipo == 'evolucional':
            if not _APRENDIZADO_EVOLUCIONAL_AVAILABLE:
                raise ImportError("Módulo AprendizadoEvolucional não disponível. Verifique as dependências.")
            if cls._use_singleton and 'evolucional' in cls._instances:
                return cls._instances['evolucional']
            instance = AprendizadoEvolucional(**config)  # type: ignore
            if cls._use_singleton:
                cls._instances['evolucional'] = instance
            return instance
        
        else:
            raise ValueError(f"Tipo de sistema desconhecido: {tipo}. Use 'continuo' ou 'evolucional'")
    
    @classmethod
    def criar_sistema_hibrido(cls,
                              config_continuo: Optional[Dict] = None,
                              config_evolucional: Optional[Dict] = None) -> 'SistemaAprendizadoHibrido':
        """
        Cria um sistema híbrido que combina aprendizado contínuo e evolucional.
        
        Args:
            config_continuo: Configuração para aprendizado contínuo
            config_evolucional: Configuração para aprendizado evolucional
            
        Returns:
            Sistema híbrido de aprendizado
        """
        return SistemaAprendizadoHibrido(
            config_continuo=config_continuo,
            config_evolucional=config_evolucional
        )


class SistemaAprendizadoHibrido:
    """
    Sistema híbrido que combina aprendizado contínuo e evolucional.
    Gerencia a interação entre os dois paradigmas.
    """
    
    def __init__(self,
                 config_continuo: Optional[Dict] = None,
                 config_evolucional: Optional[Dict] = None):
        """
        Inicializa o sistema híbrido.
        
        Args:
            config_continuo: Configuração para aprendizado contínuo
            config_evolucional: Configuração para aprendizado evolucional
        """
        self.continuo = SistemaAprendizadoFactory.criar_sistema('continuo', config_continuo)
        self.evolucional = SistemaAprendizadoFactory.criar_sistema('evolucional', config_evolucional)
        self._logger = logging.getLogger(f"{__name__}.Hibrido")
        self._logger.info("Sistema híbrido inicializado com sucesso.")
    
    def processar(self, dados: Any, modo: str = 'ambos') -> Dict[str, Any]:
        """
        Processa dados usando os sistemas de aprendizado.
        
        Args:
            dados: Dados a serem processados (formato depende dos subsistemas)
            modo: 'continuo', 'evolucional' ou 'ambos'
            
        Returns:
            Dicionário com resultados do processamento.
            Exemplo: {'continuo': {...}, 'evolucional': {...}}
        """
        resultados = {}
        
        if modo in ('continuo', 'ambos'):
            try:
                resultados['continuo'] = self.continuo.aprender(dados)
            except Exception as e:
                self._logger.error(f"Erro no aprendizado contínuo: {e}")
                resultados['continuo'] = {'erro': str(e)}
        
        if modo in ('evolucional', 'ambos'):
            try:
                resultados['evolucional'] = self.evolucional.evoluir(dados)
            except Exception as e:
                self._logger.error(f"Erro no aprendizado evolucional: {e}")
                resultados['evolucional'] = {'erro': str(e)}
        
        return resultados
    
    def get_estatisticas(self) -> Dict[str, Any]:
        """Retorna estatísticas consolidadas dos subsistemas."""
        stats = {}
        if hasattr(self.continuo, 'get_estatisticas'):
            stats['continuo'] = self.continuo.get_estatisticas()
        if hasattr(self.evolucional, 'get_estatisticas'):
            stats['evolucional'] = self.evolucional.get_estatisticas()
        return stats


# Utilitários do módulo
def verificar_configuracao() -> Dict[str, Any]:
    """
    Verifica a configuração completa do módulo de aprendizado.
    
    Returns:
        Dicionário com status detalhado do módulo
    """
    status = {
        'versao': __version__,
        'dependencias': _dependencies_status,
        'modulos_disponiveis': {
            'AprendizadoContinuo': _APRENDIZADO_CONTINUO_AVAILABLE,
            'AprendizadoEvolucional': _APRENDIZADO_EVOLUCIONAL_AVAILABLE,
        },
        'caminho_modulo': str(Path(__file__).parent.absolute()),
        'factory_singleton': SistemaAprendizadoFactory._use_singleton,
    }
    
    if _APRENDIZADO_CONTINUO_AVAILABLE and AprendizadoContinuo is not None:
        status['AprendizadoContinuo_versao'] = getattr(AprendizadoContinuo, '__version__', 'N/A')
    
    if _APRENDIZADO_EVOLUCIONAL_AVAILABLE and AprendizadoEvolucional is not None:
        status['AprendizadoEvolucional_versao'] = getattr(AprendizadoEvolucional, '__version__', 'N/A')
    
    return status


def inicializar_sistema_aprendizado(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Inicializa todos os sistemas de aprendizado disponíveis.
    
    Args:
        config: Dicionário de configuração com chaves 'continuo', 'evolucional', etc.
        
    Returns:
        Dicionário com os sistemas inicializados.
    """
    config = config or {}
    
    sistemas = {}
    
    if _APRENDIZADO_CONTINUO_AVAILABLE:
        sistemas['continuo'] = SistemaAprendizadoFactory.criar_sistema('continuo', config.get('continuo'))
        _logger.info("Sistema de Aprendizado Contínuo inicializado")
    
    if _APRENDIZADO_EVOLUCIONAL_AVAILABLE:
        sistemas['evolucional'] = SistemaAprendizadoFactory.criar_sistema('evolucional', config.get('evolucional'))
        _logger.info("Sistema de Aprendizado Evolucional inicializado")
    
    if len(sistemas) == 2:
        sistemas['hibrido'] = SistemaAprendizadoFactory.criar_sistema_hibrido(
            config_continuo=config.get('continuo'),
            config_evolucional=config.get('evolucional')
        )
        _logger.info("Sistema de Aprendizado Híbrido inicializado")
    
    return sistemas


# Decoradores utilitários
F = TypeVar('F', bound=Callable[..., Any])

def monitorar_desempenho(func: F) -> F:
    """
    Decorador para monitorar tempo de execução de funções de aprendizado.
    Adiciona a chave '_tempo_execucao' ao dicionário de retorno.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        inicio = time.perf_counter()
        resultado = func(*args, **kwargs)
        duracao = time.perf_counter() - inicio
        
        _logger.debug(f"Função {func.__name__} executada em {duracao:.4f} segundos")
        
        if isinstance(resultado, dict):
            resultado['_tempo_execucao'] = duracao
        return resultado
    return cast(F, wrapper)


def validar_dados_aprendizado(func: F) -> F:
    """
    Decorador para validar dados de entrada (primeiro argumento posicional)
    para funções de aprendizado.
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not args:
            raise ValueError("Nenhum argumento fornecido para validação.")
        
        dados = args[0]
        if dados is None:
            raise ValueError("Dados não podem ser None")
        
        if isinstance(dados, (list, tuple)) and len(dados) == 0:
            raise ValueError("Lista/tupla de dados não pode estar vazia")
        
        if hasattr(dados, '__len__') and len(dados) == 0 and not isinstance(dados, (str, bytes)):
            raise ValueError("Container de dados não pode estar vazio")
        
        return func(*args, **kwargs)
    return cast(F, wrapper)


# Constantes do módulo
class ModosAprendizado:
    """Constantes para modos de aprendizado."""
    CONTÍNUO = 'continuo'
    EVOLUCIONAL = 'evolucional'
    HÍBRIDO = 'hibrido'
    BATCH = 'batch'
    ONLINE = 'online'
    REFORÇO = 'reforco'


class MetricasAvaliacao:
    """Constantes para métricas de avaliação."""
    ACURACIA = 'acuracia'
    PRECISAO = 'precisao'
    RECALL = 'recall'
    F1_SCORE = 'f1_score'
    LOSS = 'loss'
    ENTROPIA = 'entropia'
    DIVERSIDADE = 'diversidade'
    ADAPTABILIDADE = 'adaptabilidade'


# Exportações públicas
__all__ = [
    # Classes principais
    'AprendizadoContinuo',
    'AprendizadoEvolucional',
    
    # Fábricas e utilitários
    'SistemaAprendizadoFactory',
    'SistemaAprendizadoHibrido',
    
    # Funções utilitárias
    'verificar_configuracao',
    'inicializar_sistema_aprendizado',
    
    # Decoradores
    'monitorar_desempenho',
    'validar_dados_aprendizado',
    
    # Constantes
    'ModosAprendizado',
    'MetricasAvaliacao',
    
    # Metadados
    '__version__',
    '__author__',
    '__license__',
]

# Mensagem de inicialização (apenas se não for execução direta)
if __name__ != "__main__":
    disponiveis = []
    if _APRENDIZADO_CONTINUO_AVAILABLE:
        disponiveis.append("Contínuo")
    if _APRENDIZADO_EVOLUCIONAL_AVAILABLE:
        disponiveis.append("Evolucional")
    
    if disponiveis:
        _logger.info(f"Módulo de Aprendizado Avançado v{__version__} carregado. "
                     f"Subsistemas ativos: {', '.join(disponiveis)}")
    else:
        _logger.warning(f"Módulo de Aprendizado v{__version__} carregado sem subsistemas ativos. "
                        "Verifique dependências e submódulos.")


# Ponto de entrada para testes
if __name__ == "__main__":
    print(f"Módulo de Aprendizado Avançado - Sylpf v{__version__}")
    print("=" * 50)
    
    config_status = verificar_configuracao()
    
    print("\nStatus da Configuração:")
    for chave, valor in config_status.items():
        if isinstance(valor, dict):
            print(f"  {chave}:")
            for subchave, subvalor in valor.items():
                print(f"    {subchave}: {subvalor}")
        else:
            print(f"  {chave}: {valor}")
    
    print("\nSistemas disponíveis para importação:")
    for item in __all__:
        print(f"  • {item}")
    
    print("\nExemplo de uso:")
    print("""
  # Verificar configuração
  from rede_neural.aprendizado_avancado import verificar_configuracao
  status = verificar_configuracao()
  
  # Inicializar sistemas
  from rede_neural.aprendizado_avancado import inicializar_sistema_aprendizado
  sistemas = inicializar_sistema_aprendizado()
  
  # Usar fábrica
  from rede_neural.aprendizado_avancado import SistemaAprendizadoFactory
  sistema = SistemaAprendizadoFactory.criar_sistema('continuo')
    """)