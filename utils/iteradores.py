
# Iterador personalizado sobre contas
from typing import Iterator
from modelos.conta import Conta

class ContaIterador:
    def __init__(self, contas):
        self._contas = contas
        self._idx = 0

    def __iter__(self) -> Iterator:
        return self

    def __next__(self):
        if self._idx >= len(self._contas):
            raise StopIteration
        c = self._contas[self._idx]
        self._idx += 1
        # retorna informação básica
        return {'numero_conta': c.numero_conta, 'saldo': c.saldo, 'agencia': c.agencia}
