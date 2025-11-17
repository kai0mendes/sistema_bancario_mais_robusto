
# Classe Transacao: registra cada movimento financeiro
from dataclasses import dataclass
from typing import Optional

@dataclass
class Transacao:
    tipo: str       # 'deposito' ou 'saque'
    valor: float
    data: str       # ISO string
    descricao: Optional[str] = None
    id: Optional[str] = None
