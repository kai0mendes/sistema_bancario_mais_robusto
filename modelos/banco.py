# Banco: lógica central do sistema. Garante persistência e regras de negócio.
import os, json
import logging, os
from typing import List, Optional, Tuple
from modelos.usuario import Usuario
from modelos.conta import Conta
from modelos.transacao import Transacao
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from uuid import uuid4
from utils.seguranca import verificar_senha
import secrets

ARQUIVO_BD = 'banco_dados.json'

def _salvar_bd(dados):
    with open(ARQUIVO_BD, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

def _carregar_bd():
    if not os.path.exists(ARQUIVO_BD):
        return {'usuarios': [], 'contas': [], 'proximo_numero_conta': 1}
    with open(ARQUIVO_BD, 'r', encoding='utf-8') as f:
        return json.load(f)

class Banco:
    def __init__(self):
        try:
            os.makedirs('logs', exist_ok=True)
            logging.basicConfig(filename='logs/cadastro.log', level=logging.INFO, format='%(asctime)s %(message)s')
        except Exception:
            pass
        self._raw = _carregar_bd()
        # Convert raw usuarios dicts to Usuario objects
        self.usuarios: List[Usuario] = []
        self._usuarios_por_cpf = {}
        for u in self._raw.get('usuarios', []):
            # Expecting senha_hash key possibly present
            self.usuarios.append(Usuario(
                nome=u.get('nome'),
                data_nascimento=u.get('data_nascimento'),
                cpf=u.get('cpf'),
                endereco=u.get('endereco'),
                senha_hash=u.get('senha_hash'),
                notificacoes=u.get('notificacoes', [])
            ))
            self._usuarios_por_cpf[u.get('cpf')] = self.usuarios[-1]
        self.contas: List[Conta] = []
        self._contas_por_cpf = {}
        for c in self._raw.get('contas', []):
            extrato_raw = c.get('extrato', [])
            extrato_conv = []
            for t in extrato_raw:
                if isinstance(t, dict):
                    extrato_conv.append(Transacao(**t))
                else:
                    extrato_conv.append(t)
            c_copy = dict(c)
            c_copy['extrato'] = extrato_conv
            if 'numero_conta' in c_copy:
                try:
                    c_copy['numero_conta'] = int(c_copy['numero_conta'])
                except:
                    pass
            self.contas.append(Conta(**c_copy))
            self._contas_por_cpf[c_copy.get('cpf_titular')] = self.contas[-1]
        self.proximo_numero_conta = int(self._raw.get('proximo_numero_conta',1))
        self.agencia = '0001'
        self._enforce_unique_contas()
        self._reset_codes = {}
        self._reset_tokens = {}

    def _persistir(self):
        datos = {
            'usuarios': [u.to_dict() for u in self.usuarios],
            'contas': [self._conta_para_dict(c) for c in self.contas],
            'proximo_numero_conta': self.proximo_numero_conta
        }
        _salvar_bd(datos)

    def _conta_para_dict(self, conta: Conta):
        return {
            'agencia': conta.agencia,
            'numero_conta': conta.numero_conta,
            'cpf_titular': conta.cpf_titular,
            'saldo': conta.saldo,
            'limite_saque': conta.limite_saque,
            'limite_saques_diarios': conta.limite_saques_diarios,
            'saques_hoje': conta.saques_hoje,
            'ultima_operacao_data': conta.ultima_operacao_data,
            'extrato': [t.__dict__ if hasattr(t, '__dict__') else t for t in conta.extrato]
        }

    def _enforce_unique_contas(self):
        mapa = {}
        duplicados = False
        for c in self.contas:
            if c.cpf_titular not in mapa:
                mapa[c.cpf_titular] = c
            else:
                duplicados = True
        if duplicados:
            self.contas = list(mapa.values())
            self._persistir()
        self._contas_por_cpf = {c.cpf_titular: c for c in self.contas}

    # Usuarios
    def buscar_usuario_por_cpf(self, cpf: str) -> Optional[Usuario]:
        return self._usuarios_por_cpf.get(cpf)

    def criar_usuario(self, nome: str, data_nascimento: str, cpf: str, endereco: str, senha: str) -> bool:
        if self.buscar_usuario_por_cpf(cpf):
            try:
                logging.info(f'Tentativa de cadastro com CPF duplicado: {cpf}')
            except Exception:
                pass
            return False
        senha_hash = generate_password_hash(senha, method='pbkdf2:sha256')
        usuario = Usuario(nome, data_nascimento, cpf, endereco, senha_hash=senha_hash)
        self.usuarios.append(usuario)
        self._usuarios_por_cpf[cpf] = usuario
        # criar conta automaticamente ao registrar usuario
        numero = self.proximo_numero_conta
        conta = Conta(agencia=self.agencia, numero_conta=numero, cpf_titular=cpf)
        self.contas.append(conta)
        self._contas_por_cpf[cpf] = conta
        self.proximo_numero_conta += 1
        self._persistir()
        return True

    def autenticar(self, cpf: str, senha: str) -> bool:
        u = self.buscar_usuario_por_cpf(cpf)
        if not u or not u.senha_hash:
            return False
        ok = verificar_senha(u.senha_hash, senha)
        try:
            lg = logging.getLogger('auth')
            lg.handlers = lg.handlers or []
            if not lg.handlers:
                fh = logging.FileHandler('logs/auth.log')
                fh.setLevel(logging.INFO)
                lg.addHandler(fh)
            lg.info(f'Login CPF={cpf} sucesso={ok}')
        except Exception:
            pass
        if ok and u.senha_hash.startswith('scrypt:'):
            try:
                u.senha_hash = generate_password_hash(senha, method='pbkdf2:sha256')
                self._persistir()
                logging.getLogger('auth').info(f'Migração de hash scrypt->pbkdf2 concluída para CPF={cpf}')
            except Exception:
                pass
        return ok

    def iniciar_reset(self, cpf: str) -> bool:
        u = self.buscar_usuario_por_cpf(cpf)
        if not u:
            return False
        code = str(secrets.randbelow(1000000)).zfill(6)
        exp = datetime.now().timestamp() + 600
        self._reset_codes[cpf] = {'code': code, 'exp': exp}
        try:
            logging.getLogger('auth').info(f'Reset code emitido para CPF={cpf}')
            u.notificacoes.append({'mensagem': f'Código de verificação: {code}', 'data': datetime.now().isoformat()})
        except Exception:
            pass
        return True

    def verificar_codigo(self, cpf: str, code: str) -> Optional[str]:
        rec = self._reset_codes.get(cpf)
        if not rec:
            return None
        if rec['code'] != str(code).strip():
            return None
        if datetime.now().timestamp() > rec['exp']:
            return None
        token = secrets.token_urlsafe(32)
        self._reset_tokens[token] = {'cpf': cpf, 'exp': datetime.now().timestamp() + 900}
        return token

    def redefinir_senha(self, token: str, nova: str) -> bool:
        rec = self._reset_tokens.get(token)
        if not rec:
            return False
        if datetime.now().timestamp() > rec['exp']:
            return False
        cpf = rec['cpf']
        u = self.buscar_usuario_por_cpf(cpf)
        if not u:
            return False
        u.senha_hash = generate_password_hash(nova, method='pbkdf2:sha256')
        try:
            del self._reset_tokens[token]
            del self._reset_codes[cpf]
        except Exception:
            pass
        self._persistir()
        return True

    # Contas
    def criar_conta(self, cpf_titular: str) -> Optional[Conta]:
        usuario = self.buscar_usuario_por_cpf(cpf_titular)
        if not usuario:
            return None
        # check if user already has account
        for c in self.contas:
            if c.cpf_titular == cpf_titular:
                return None
        numero = self.proximo_numero_conta
        conta = Conta(agencia=self.agencia, numero_conta=numero, cpf_titular=cpf_titular)
        self.contas.append(conta)
        self._contas_por_cpf[cpf_titular] = conta
        self.proximo_numero_conta += 1
        self._persistir()
        return conta

    def buscar_conta(self, numero_conta: int) -> Optional[Conta]:
        for c in self.contas:
            if c.numero_conta == numero_conta:
                return c
        return None

    def buscar_conta_por_cpf(self, cpf: str) -> Optional[Conta]:
        return self._contas_por_cpf.get(cpf)

    # Transacoes
    def depositar(self, numero_conta: int, valor: float) -> Tuple[bool, str]:
        if valor <= 0:
            return False, 'Valor do depósito deve ser maior que zero.'
        conta = self.buscar_conta(numero_conta)
        if not conta:
            return False, 'Conta não encontrada.'
        conta.saldo += float(valor)
        t = Transacao(tipo='deposito', valor=float(valor), data=datetime.now().isoformat(), descricao=None, id=str(uuid4()))
        conta.extrato.append(t)
        conta.ultima_operacao_data = datetime.now().date().isoformat()
        self._persistir()
        return True, 'Depósito realizado com sucesso.'

    def _resetar_saques_se_novo_dia(self, conta: Conta):
        hoje = datetime.now().date().isoformat()
        if conta.ultima_operacao_data != hoje:
            conta.saques_hoje = 0
            conta.ultima_operacao_data = hoje

    def sacar(self, numero_conta: int, valor: float) -> Tuple[bool, str]:
        conta = self.buscar_conta(numero_conta)
        if not conta:
            return False, 'Conta não encontrada.'
        if valor <= 0:
            return False, 'Valor do saque deve ser maior que zero.'
        if valor > conta.limite_saque:
            return False, f'Valor máximo por saque é R$ {conta.limite_saque:.2f}.'
        self._resetar_saques_se_novo_dia(conta)
        if conta.saques_hoje >= conta.limite_saques_diarios:
            return False, f'Limite diário de saques ({conta.limite_saques_diarios}) atingido.'
        if valor > conta.saldo:
            return False, 'Saldo insuficiente.'
        conta.saldo -= float(valor)
        conta.saques_hoje += 1
        t = Transacao(tipo='saque', valor=float(valor), data=datetime.now().isoformat(), descricao=None, id=str(uuid4()))
        conta.extrato.append(t)
        conta.ultima_operacao_data = datetime.now().date().isoformat()
        self._persistir()
        return True, 'Saque realizado com sucesso.'

    def transferir(self, origem_numero: int, destino_numero: int, valor: float) -> Tuple[bool, str, Optional[Transacao], Optional[Transacao]]:
        if origem_numero == destino_numero:
            return False, 'Contas de origem e destino devem ser diferentes.', None, None
        if valor <= 0:
            return False, 'Valor da transferência deve ser maior que zero.', None, None
        origem = self.buscar_conta(origem_numero)
        destino = self.buscar_conta(destino_numero)
        if not origem or not destino:
            return False, 'Conta de origem ou destino não encontrada.', None, None
        if valor > origem.saldo:
            return False, 'Saldo insuficiente na conta de origem.', None, None
        origem.saldo -= float(valor)
        destino.saldo += float(valor)
        t_out = Transacao(tipo='saque', valor=float(valor), data=datetime.now().isoformat(), descricao=f'Transferência para {destino.numero_conta}', id=str(uuid4()))
        t_in = Transacao(tipo='deposito', valor=float(valor), data=datetime.now().isoformat(), descricao=f'Transferência de {origem.numero_conta}', id=str(uuid4()))
        origem.extrato.append(t_out)
        destino.extrato.append(t_in)
        origem.ultima_operacao_data = datetime.now().date().isoformat()
        destino.ultima_operacao_data = datetime.now().date().isoformat()
        dest_user = self.buscar_usuario_por_cpf(destino.cpf_titular)
        if dest_user is not None:
            dest_user.notificacoes.append({
                'mensagem': f'Recebida transferência de R$ {float(valor):.2f} da conta {origem.numero_conta}',
                'data': datetime.now().isoformat()
            })
        self._persistir()
        return True, 'Transferência realizada com sucesso.', t_out, t_in

    def emitir_extrato(self, numero_conta: int):
        conta = self.buscar_conta(numero_conta)
        if not conta:
            return None
        linhas = []
        for t in conta.extrato:
            if isinstance(t, dict):
                data_iso = t.get('data')
                tipo_raw = t.get('tipo','')
                valor_raw = t.get('valor',0.0)
                desc = t.get('descricao')
            else:
                data_iso = t.data
                tipo_raw = t.tipo
                valor_raw = t.valor
                desc = getattr(t, 'descricao', None)
            try:
                ts = datetime.fromisoformat(data_iso).strftime('%d/%m/%Y %H:%M:%S')
            except:
                ts = str(data_iso)
            descricao = 'Depósito' if tipo_raw.lower().startswith('dep') else 'Saque'
            if desc:
                linhas.append(f"{ts} - {descricao}: R$ {float(valor_raw):.2f} ({desc})")
            else:
                linhas.append(f"{ts} - {descricao}: R$ {float(valor_raw):.2f}")
        linhas.append(f"\nSaldo atual: R$ {conta.saldo:.2f}")
        return linhas
