"""Registro e validação dos modelos visuais e de áudio da pasta model."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class RegistroModelo:
    id: str
    categoria: str
    arquivo: str
    tamanho_bytes: int
    sha256: str
    formato: str
    executavel_nativamente: bool
    descricao: str


class IntegracaoModelosSylpf:
    """Inventaria modelos sem inventar compatibilidade de runtime."""

    CATEGORIAS = {
        "bach": "Reconhecimento de cena",
        "ttfacemodel": "Detecção e atributos faciais",
        "skin_seg": "Segmentação de pele",
        "mattingmodel": "Matting e recorte",
        "SAMI": "Modelo SAMI de áudio/conversação",
    }

    ARQUIVOS_CONHECIDOS = {
        "tt_c1_small_v8.0_size0.model": "Modelo pequeno de reconhecimento de cena",
        "tt_face_v11.0.model": "Modelo principal de detecção facial",
        "tt_face_extra_v14.0.model": "Modelo adicional de atributos faciais",
        "tt_skin_seg_v5.0.model": "Modelo de segmentação de pele",
        "tt_matting_v15.0.model": "Modelo de recorte por matting",
        "aec44k_v1.2.model": "Modelo binário SAMI; formato precisa ser confirmado",
    }

    @classmethod
    def resolver_diretorio(cls, diretorio_recursos: str | Path) -> Path:
        """Escolhe a pasta de modelos, ignorando a pasta `model` de dados legados."""
        recursos = Path(diretorio_recursos).expanduser().resolve()
        candidatos = (recursos / "model", recursos / "SYLPF_LINUX" / "model")
        for candidato in candidatos:
            if candidato.is_dir() and any(candidato.rglob("*.model")):
                return candidato
        # Mantém o caminho esperado para que get_status reporte a ausência.
        return candidatos[0]

    def __init__(self, diretorio_modelos: Optional[str] = None) -> None:
        base = Path(diretorio_modelos) if diretorio_modelos else Path("model")
        self.diretorio = base if base.is_absolute() else Path(__file__).resolve().parent / base
        self.registros: Dict[str, RegistroModelo] = {}
        self.erros: List[str] = []
        self._carregar()

    def _hash_arquivo(self, caminho: Path) -> str:
        digest = hashlib.sha256()
        with caminho.open("rb") as arquivo:
            for bloco in iter(lambda: arquivo.read(1024 * 1024), b""):
                digest.update(bloco)
        return digest.hexdigest()

    def _carregar(self) -> None:
        self.registros.clear()
        self.erros.clear()
        if not self.diretorio.exists():
            self.erros.append(f"Pasta de modelos ausente: {self.diretorio}")
            return

        for caminho in sorted(self.diretorio.rglob("*")):
            if not caminho.is_file():
                continue
            if caminho.suffix not in {".model", ".json"}:
                continue
            # A pasta `model` também pode conter dados pessoais legados na raiz.
            # JSONs de memória e manifestos não são configurações de inferência.
            if caminho.suffix == ".json" and caminho.parent == self.diretorio:
                continue

            categoria_dir = caminho.parent.name
            categoria = self.CATEGORIAS.get(categoria_dir, "Outros")
            if caminho.suffix == ".json":
                try:
                    json.loads(caminho.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as erro:
                    self.erros.append(
                        f"Configuração inválida: {caminho.relative_to(self.diretorio)} ({erro})"
                    )
                descricao = "Configuração de pipeline do modelo"
                executavel = False
                formato = "json"
            else:
                descricao = self.ARQUIVOS_CONHECIDOS.get(
                    caminho.name,
                    "Modelo binário proprietário ou especializado",
                )
                executavel = False
                formato = "byte/tensor proprietary .model"

            registro = RegistroModelo(
                id=caminho.stem,
                categoria=categoria,
                arquivo=str(caminho.relative_to(self.diretorio).as_posix()),
                tamanho_bytes=caminho.stat().st_size,
                sha256=self._hash_arquivo(caminho),
                formato=formato,
                executavel_nativamente=executavel,
                descricao=descricao,
            )
            self.registros[registro.id] = registro

        config_cena = self.diretorio / "bach" / "algorithmConfig.json"
        if config_cena.exists():
            try:
                config = json.loads(config_cena.read_text(encoding="utf-8"))
                if not isinstance(config, dict):
                    raise ValueError("Configuração deve ser um objeto JSON.")
                if config.get("mode") is None:
                    self.erros.append("algorithmConfig.json não possui campo 'mode'.")
                if not isinstance(config.get("nodes"), list):
                    self.erros.append("algorithmConfig.json não possui lista 'nodes'.")
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as erro:
                self.erros.append(f"Configuração de cena inválida: {erro}")

    def obter_manifesto(self) -> Dict[str, Any]:
        return {
            "diretorio": str(self.diretorio),
            "quantidade": len(self.registros),
            "modelos": [asdict(registro) for registro in self.registros.values()],
            "erros": list(self.erros),
        }

    def salvar_manifesto(self, destino: Optional[str] = None) -> Path:
        caminho = (
            Path(destino)
            if destino
            else self.diretorio.parent / "dados" / "sylpf_model_manifest.json"
        )
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(
            json.dumps(self.obter_manifesto(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return caminho

    def get_status(self) -> Dict[str, Any]:
        por_categoria: Dict[str, int] = {}
        for registro in self.registros.values():
            por_categoria[registro.categoria] = (
                por_categoria.get(registro.categoria, 0) + 1
            )
        return {
            "diretorio": str(self.diretorio),
            "modelos_encontrados": len(self.registros),
            "por_categoria": por_categoria,
            "prontos_para_inferencia": sum(
                1 for registro in self.registros.values()
                if registro.executavel_nativamente
            ),
            "erros": len(self.erros),
        }
