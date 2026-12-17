"""Inventário e validação dos efeitos gráficos da pasta effects."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class RegistroEfeito:
    id: str
    pacote: str
    arquivo_config: str
    nome: str
    versao: str
    model_names: List[str]
    feature_paths: List[str]
    zorders: List[int]
    quantidade_shaders: int
    quantidade_materiais: int
    quantidade_texturas: int
    tamanho_bytes: int
    sha256: str
    executavel_nativamente: bool


class IntegracaoEffectsSylpf:
    """Cataloga efeitos AmazingFeature sem fingir que os shaders já executam."""

    EXTENSOES_BINARIAS = {
        ".scene",
        ".material",
        ".mesh",
        ".rt",
        ".texture",
        ".xshader",
        ".lua",
    }

    def __init__(self, diretorio_effects: Optional[str] = None) -> None:
        base = (
            Path(diretorio_effects)
            if diretorio_effects
            else Path(__file__).resolve().parent / "effects"
        )
        self.diretorio = base
        self.registros: Dict[str, RegistroEfeito] = {}
        self.erros: List[str] = []
        self._carregar()

    def _validar_json(self, caminho: Path) -> Optional[Dict[str, Any]]:
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as erro:
            self.erros.append(
                f"{caminho.relative_to(self.diretorio)}: JSON inválido ({erro})"
            )
            return None
        if not isinstance(dados, dict):
            self.erros.append(
                f"{caminho.relative_to(self.diretorio)}: JSON deve ser um objeto."
            )
            return None
        return dados

    def _hash_diretorio(self, diretorio: Path) -> str:
        digest = hashlib.sha256()
        for caminho in sorted(diretorio.rglob("*")):
            if not caminho.is_file():
                continue
            digest.update(caminho.relative_to(diretorio).as_posix().encode("utf-8"))
            with caminho.open("rb") as arquivo:
                for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
                    digest.update(bloco)
        return digest.hexdigest()

    def _tamanho_diretorio(self, diretorio: Path) -> int:
        return sum(
            caminho.stat().st_size
            for caminho in diretorio.rglob("*")
            if caminho.is_file()
        )

    def _carregar(self) -> None:
        self.registros.clear()
        self.erros.clear()
        if not self.diretorio.exists():
            self.erros.append(f"Pasta de efeitos ausente: {self.diretorio}")
            return

        config_principais = sorted(self.diretorio.rglob("config.json"))
        for config_caminho in config_principais:
            relative_config = config_caminho.relative_to(self.diretorio)
            if len(relative_config.parts) > 3:
                continue
            pacote = config_caminho.parent
            dados = self._validar_json(config_caminho)
            if dados is None:
                continue

            if not isinstance(dados.get("effect"), dict):
                self.erros.append(
                    f"{config_caminho.relative_to(self.diretorio)}: campo 'effect' ausente."
                )

            efeito = dados.get("effect", {})
            links = efeito.get("Link", []) if isinstance(efeito, dict) else []
            feature_paths: List[str] = []
            zorders: List[int] = []
            for link in links if isinstance(links, list) else []:
                if not isinstance(link, dict):
                    continue
                caminho_link = link.get("path")
                if isinstance(caminho_link, str):
                    feature_paths.append(caminho_link)
                    caminho_feature = pacote / caminho_link
                    if not caminho_feature.exists():
                        self.erros.append(
                            f"{pacote.relative_to(self.diretorio)}: "
                            f"Feature ausente: {caminho_link}"
                        )
                zorder = link.get("zorder")
                if isinstance(zorder, int):
                    zorders.append(zorder)

            model_names: List[str] = []
            models = efeito.get("model_names", {}) if isinstance(efeito, dict) else {}
            if isinstance(models, dict):
                for nomes in models.values():
                    if isinstance(nomes, list):
                        model_names.extend(
                            nome for nome in nomes if isinstance(nome, str)
                        )

            for feature_path in feature_paths:
                feature = pacote / feature_path
                if not feature.exists():
                    continue
                if not (feature / "main.scene").exists():
                    self.erros.append(
                        f"{feature.relative_to(self.diretorio)}: main.scene ausente."
                    )
                if not (feature / "sticker.config").exists():
                    self.erros.append(
                        f"{feature.relative_to(self.diretorio)}: sticker.config ausente."
                    )

                for config_filho in sorted(feature.glob("algorithmConfig.json")):
                    config_filho_dados = self._validar_json(config_filho)
                    if config_filho_dados is not None:
                        if not isinstance(config_filho_dados.get("nodes"), list):
                            self.erros.append(
                                f"{config_filho.relative_to(self.diretorio)}: "
                                "lista 'nodes' ausente."
                            )

            nome = dados.get("name")
            versao = dados.get("version")
            if len(relative_config.parts) == 3:
                efeito_id = "_".join(relative_config.parts[:2])
                pacote_nome = "_".join(relative_config.parts[:2])
            else:
                efeito_id = pacote.name
                pacote_nome = pacote.name

            registro = RegistroEfeito(
                id=efeito_id,
                pacote=pacote_nome,
                arquivo_config=config_caminho.relative_to(self.diretorio).as_posix(),
                nome=nome if isinstance(nome, str) else pacote.name,
                versao=str(versao) if versao is not None else "desconhecida",
                model_names=sorted(set(model_names)),
                feature_paths=sorted(feature_paths),
                zorders=sorted(set(zorders)),
                quantidade_shaders=len(list(pacote.rglob("*.frag")))
                + len(list(pacote.rglob("*.vert")))
                + len(list(pacote.rglob("*.xshader"))),
                quantidade_materiais=len(list(pacote.rglob("*.material"))),
                quantidade_texturas=len(list(pacote.rglob("*.png")))
                + len(list(pacote.rglob("*.texture"))),
                tamanho_bytes=self._tamanho_diretorio(pacote),
                sha256=self._hash_diretorio(pacote),
                executavel_nativamente=False,
            )
            self.registros[registro.id] = registro

        if not self.registros:
            for caminho in sorted(self.diretorio.glob("*/algorithmConfig.json")):
                dados = self._validar_json(caminho)
                if dados is not None:
                    self.erros.append(
                        f"{caminho.relative_to(self.diretorio)}: "
                        "config.json principal não encontrado."
                    )

    def obter_manifesto(self) -> Dict[str, Any]:
        return {
            "diretorio": str(self.diretorio),
            "quantidade": len(self.registros),
            "efeitos": [asdict(registro) for registro in self.registros.values()],
            "erros": list(self.erros),
        }

    def salvar_manifesto(self, destino: Optional[str] = None) -> Path:
        caminho = (
            Path(destino)
            if destino
            else self.diretorio.parent / "dados" / "sylpf_effects_manifest.json"
        )
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(
            json.dumps(self.obter_manifesto(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return caminho

    def get_status(self) -> Dict[str, Any]:
        return {
            "diretorio": str(self.diretorio),
            "efeitos_encontrados": len(self.registros),
            "shaders_encontrados": sum(
                registro.quantidade_shaders
                for registro in self.registros.values()
            ),
            "materiais_encontrados": sum(
                registro.quantidade_materiais
                for registro in self.registros.values()
            ),
            "prontos_para_inferencia": sum(
                1
                for registro in self.registros.values()
                if registro.executavel_nativamente
            ),
            "erros": len(self.erros),
        }
