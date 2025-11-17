# Classe Conta: maior unidade de contas correntes
from dataclasses import dataclass, field
from typing import List, Optional
from modelos.transacao import Transacao

@dataclass
class Conta:
    agencia: str
    numero_conta: int
    cpf_titular: str
    saldo: float = 0.0
    limite_saque: float = 500.0
    limite_saques_diarios: int = 10
    saques_hoje: int = 0
    ultima_operacao_data: Optional[str] = None  # yyyy-mm-dd
    extrato: List[Transacao] = field(default_factory=list)
