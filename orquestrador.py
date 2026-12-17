"""Integra o chat local Sylpf com módulos opcionais."""

from typing import Any, Dict, Optional, TYPE_CHECKING

from assistente.automacao import AutomacaoInteligente
from assistente.personagem import PersonagemVirtual

if TYPE_CHECKING:
    from assistente.ia_sylpf import InteligenciaSylpf as MotorLocalSylpf
    from assistente.Sistema_Sensorial import SistemaSensorial


class InteligenciaSylpf(PersonagemVirtual):
    """Expõe o motor neural local e os subsistemas sensoriais sob demanda."""

    def __init__(
        self,
        avatar_config: Dict[str, Any],
        persona_prompt: Optional[str] = None,
    ) -> None:
        super().__init__(avatar_config, persona_prompt)
        self.automacao = AutomacaoInteligente()
        self._motor_local: Optional["MotorLocalSylpf"] = None
        self._sistema_sensorial: Optional["SistemaSensorial"] = None

    def obter_motor_local(self) -> "MotorLocalSylpf":
        """Retorna o motor local compartilhado com o fluxo principal do chat."""
        if self._motor_local is None:
            self._motor_local = self.obter_motor_sylpf()
        return self._motor_local

    def ensinar_local(self, pergunta: str, resposta: str) -> None:
        self.obter_motor_local().ensinar(pergunta, resposta)

    def responder_local(self, pergunta: str) -> str:
        return self.obter_motor_local().interagir(pergunta)

    def verificar_aprendizado_avancado(self) -> Dict[str, Any]:
        """Retorna o estado das dependências e subsistemas opcionais."""
        from assistente.aprendizado_avancado import verificar_configuracao

        return verificar_configuracao()

    def sentir(self) -> Dict[str, float]:
        """Expõe o estado local no formato afetivo consumido pelo avatar."""
        motor = self._motor_local or getattr(self, "_motor_sylpf", None)
        if motor is None:
            return {"valencia": 0.0, "excitacao": 0.3, "afeicao": 0.5}

        estado = motor.estado
        if hasattr(estado, "valencia"):
            return {
                "valencia": max(-1.0, min(1.0, estado.valencia)),
                "excitacao": max(0.0, min(1.0, estado.excitacao)),
                "afeicao": max(0.0, min(1.0, estado.afeicao)),
            }
        return {
            "valencia": max(-1.0, min(1.0, estado.humor * 2 - 1)),
            "excitacao": max(0.0, min(1.0, estado.energia)),
            "afeicao": max(0.0, min(1.0, estado.vinculo)),
        }

    def obter_sistema_sensorial(self) -> "SistemaSensorial":
        """Inicializa o módulo sem procurar dispositivos automaticamente."""
        if self._sistema_sensorial is None:
            from assistente.Sistema_Sensorial import SistemaSensorial

            self._sistema_sensorial = SistemaSensorial(
                detectar_automaticamente=False
            )
        return self._sistema_sensorial

    def fechar(self) -> None:
        if self._sistema_sensorial is not None:
            self._sistema_sensorial.liberar_camera()
            self._sistema_sensorial.liberar_microfone()
            self._sistema_sensorial.parar_fala()


__all__ = ["InteligenciaSylpf"]
