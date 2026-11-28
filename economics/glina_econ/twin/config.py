"""Configuração e validação do experimento com dados 100% sintéticos."""

from dataclasses import dataclass, field
from math import isfinite


PARAMETROS_SENSIBILIDADE = (
    "tarifa_fixa", "volatilidade", "elasticidade", "penalidade", "taxa_chegada",
)
PARAMETROS_ESTRESSE = {"volatilidade", "chegada_compra", "chegada_venda"}


def _numero(nome, valor, minimo=0, maximo=None):
    if (type(valor) not in (float, int) or not isfinite(valor) or valor < minimo
            or (maximo is not None and valor >= maximo)):
        intervalo = f"[{minimo}, {maximo})" if maximo is not None else f">= {minimo}"
        raise ValueError(f"{nome} deve ser um número finito {intervalo}")


def _inteiro(nome, valor, minimo):
    if type(valor) is not int or valor < minimo:
        raise ValueError(f"{nome} deve ser um inteiro >= {minimo}")


@dataclass(frozen=True)
class Config:
    periodos: int = 32
    cambio_inicial: float = 6.0
    volatilidade: float = 0.012
    chegada_compra: float = 5.0
    chegada_venda: float = 5.0
    chegada_potencial: float = 4.0
    taxa_chegada: float = 1.0  # multiplicador comum das intensidades
    lotes_eur: tuple[int, ...] = (10, 30, 100)
    horizonte_max: int = 6
    paciencia_max: int = 3
    spread_compra: float = 0.03333333333333333
    spread_venda: float = 0.03333333333333333
    penalidade: float = 0.05
    preferencia_max: float = 0.008
    custo_espera_max: float = 0.002
    elasticidade: float = 24.0
    tarifa_fixa: float = 0.01
    peso_vendedor: float = 0.5
    custo_primario_brl: float = 1.5
    custo_p2p_brl: float = 0.75
    grade_tarifas: tuple[float, ...] = (0, 0.01, 0.03, 0.05, 0.07, 0.09, 0.12)
    sementes_calibracao: tuple[int, ...] = (1001, 1002, 1003, 1004)
    sementes_avaliacao: tuple[int, ...] = (2001, 2002, 2003, 2004)
    sensibilidade: dict[str, tuple[float, ...]] = field(default_factory=dict)
    estresse: dict[str, dict[str, float]] = field(default_factory=dict)

    def __post_init__(self):
        for nome, minimo in (("periodos", 1), ("horizonte_max", 1), ("paciencia_max", 0)):
            _inteiro(nome, getattr(self, nome), minimo)
        for nome in ("volatilidade", "chegada_compra", "chegada_venda", "chegada_potencial",
                     "taxa_chegada", "spread_compra", "elasticidade", "tarifa_fixa",
                     "custo_primario_brl", "custo_p2p_brl", "cambio_inicial", "custo_espera_max"):
            _numero(nome, getattr(self, nome))
        for nome in ("spread_venda", "penalidade", "preferencia_max", "peso_vendedor"):
            _numero(nome, getattr(self, nome), maximo=1)
        if not self.cambio_inicial or not self.peso_vendedor:
            raise ValueError("cambio_inicial e peso_vendedor devem ser positivos")
        for nome in ("lotes_eur", "grade_tarifas", "sementes_calibracao", "sementes_avaliacao"):
            valores = tuple(getattr(self, nome))
            if not valores:
                raise ValueError(f"{nome} deve conter ao menos um valor")
            for valor in valores:
                if nome == "grade_tarifas":
                    _numero(nome, valor)
                else:
                    _inteiro(nome, valor, int(nome == "lotes_eur"))
            if len(set(valores)) != len(valores):
                raise ValueError(f"{nome} não pode conter repetição")
            object.__setattr__(self, nome, valores)
        if set(self.sementes_calibracao) & set(self.sementes_avaliacao):
            raise ValueError("sementes de calibração e avaliação devem ser disjuntas")

        variacoes = {}
        for nome, valores in self.sensibilidade.items():
            if nome not in PARAMETROS_SENSIBILIDADE:
                raise ValueError(f"parâmetro de sensibilidade desconhecido: {nome}")
            variacoes[nome] = tuple(valores)
            for valor in variacoes[nome]:
                _numero(nome, valor, maximo=1 if nome == "penalidade" else None)
        object.__setattr__(self, "sensibilidade", variacoes)
        for mudancas in self.estresse.values():
            if not mudancas or mudancas.keys() - PARAMETROS_ESTRESSE:
                raise ValueError("estresse deve variar volatilidade e/ou chegadas por lado")
            for nome, valor in mudancas.items():
                _numero(nome, valor)
