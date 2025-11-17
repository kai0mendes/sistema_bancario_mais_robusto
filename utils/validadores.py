
# Validadores: CPF, data no formato BR, parse de valores
import re
from datetime import datetime
import re as _re

def validar_cpf(cpf: str) -> bool:
    # valida formato básico e tamanho, não faz validação de dígitos
    cpf = re.sub(r'[^0-9]', '', cpf or '')
    return len(cpf) == 11

def validar_data_br(data_str: str) -> bool:
    # espera DD/MM/AAAA
    try:
        datetime.strptime(data_str, '%d/%m/%Y')
        return True
    except Exception:
        return False

def parse_valor(valor_raw):
    if isinstance(valor_raw, (int, float)):
        return float(valor_raw)
    valor = str(valor_raw).replace(',', '.').strip()
    return float(valor)

def normalizar_cpf(cpf: str) -> str:
    return re.sub(r'[^0-9]', '', cpf or '')

def validar_email(email: str) -> bool:
    if not email:
        return False
    return bool(_re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email))

def validar_telefone(telefone: str) -> bool:
    telefone = re.sub(r'[^0-9]', '', telefone or '')
    return len(telefone) >= 10 and len(telefone) <= 13
