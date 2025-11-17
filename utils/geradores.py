
# Geradores para extrato (permitem filtro por tipo)
from modelos.transacao import Transacao
from typing import Generator, Optional

def gerador_transacoes(extrato, tipo: Optional[str]=None) -> Generator[Transacao, None, None]:
    """Itera sobre uma lista de transacoes; se tipo for informado, filtra por 'saque' ou 'deposito'"""
    for t in extrato:
        if isinstance(t, dict):
            tipo_t = t.get('tipo','')
        else:
            tipo_t = t.tipo
        if tipo is None or tipo_t.lower().startswith(tipo.lower()):
            yield t
