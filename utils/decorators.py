
# Decoradores úteis do sistema (ex.: log de transacoes)
from functools import wraps
from datetime import datetime
import json

def log_transacao(nome_transacao):
    """Decorador que imprime/registrar data e tipo da transação."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            agora = datetime.now().strftime('%d/%m/%Y %H:%M:%S')
            print(f'[LOG] {agora} - Iniciando transação: {nome_transacao}')
            resultado = func(*args, **kwargs)
            print(f'[LOG] {agora} - Finalizada transação: {nome_transacao} - Resultado: {resultado}')
            return resultado
        return wrapper
    return decorator
