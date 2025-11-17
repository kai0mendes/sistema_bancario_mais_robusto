# Classe Usuario: representa um correntista do banco
from dataclasses import dataclass, asdict, field
from typing import Optional

@dataclass
class Usuario:
    nome: str
    data_nascimento: str  # formato BR: DD/MM/AAAA
    cpf: str
    endereco: str
    senha_hash: Optional[str] = None
    email: Optional[str] = None
    telefone: Optional[str] = None
    notificacoes: list = field(default_factory=list)

    def to_dict(self):
        return asdict(self)
