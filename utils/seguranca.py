import binascii
import logging
from typing import Optional
from werkzeug.security import check_password_hash

try:
    import pyscrypt
except Exception:
    pyscrypt = None

def _check_scrypt(hash_str: str, senha: str) -> bool:
    try:
        # formato: scrypt:N:r:p$salt_hex$hash_hex
        prefix, salt_hex, hash_hex = hash_str.split('$')
        _, N_str, r_str, p_str = prefix.split(':')
        N = int(N_str); r = int(r_str); p = int(p_str)
        salt = binascii.unhexlify(salt_hex)
        alvo = binascii.unhexlify(hash_hex)
        dk_len = len(alvo)
        if hasattr(__import__('hashlib'), 'scrypt'):
            import hashlib
            derived = hashlib.scrypt(senha.encode('utf-8'), salt=salt, n=N, r=r, p=p, dklen=dk_len)
        else:
            if pyscrypt is None:
                logging.getLogger('auth').warning('Scrypt indisponível e pyscrypt não instalado')
                return False
            derived = pyscrypt.hash(password=senha.encode('utf-8'), salt=salt, N=N, r=r, p=p, dkLen=dk_len)
        return derived == alvo
    except Exception as e:
        logging.getLogger('auth').error(f'Falha verificando scrypt: {e}')
        return False

def verificar_senha(hash_str: Optional[str], senha: str) -> bool:
    if not hash_str:
        return False
    try:
        if hash_str.startswith('scrypt:'):
            return _check_scrypt(hash_str, senha)
        return check_password_hash(hash_str, senha)
    except Exception as e:
        logging.getLogger('auth').error(f'Erro ao verificar senha: {e}')
        return False