from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from modelos.banco import Banco
from werkzeug.security import check_password_hash
import os, secrets
from utils.validadores import validar_cpf, validar_data_br, parse_valor, normalizar_cpf
from utils.validadores import validar_email, validar_telefone
import re

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = os.environ.get("SECRET_KEY","dev_secret_key")

banco = Banco()

# Simple CSRF: token in session and hidden form field
def generate_csrf():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]

def validate_csrf(token):
    return token and session.get("csrf_token") == token

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/cadastro', methods=['GET','POST'])
def cadastro():
    if request.method == 'POST':
        nome = request.form.get('nome','').strip()
        data_nasc = request.form.get('data_nascimento','').strip()
        cpf = normalizar_cpf(request.form.get('cpf','').strip())
        endereco = request.form.get('endereco','').strip()
        senha = request.form.get('senha','').strip()
        csrf = request.form.get('csrf_token')
        if not validate_csrf(csrf):
            flash("CSRF token inválido.")
            return redirect(url_for('cadastro'))
        if not all([nome,data_nasc,cpf,senha,endereco]):
            flash("Preencha todos os campos obrigatórios.")
            return render_template('cadastro.html', csrf_token=generate_csrf(),
                                   cpf_value=cpf, cpf_error=True,
                                   error_message="Preencha todos os campos obrigatórios.")
        if not validar_cpf(cpf):
            flash("CPF inválido. Informe 11 dígitos.")
            return render_template('cadastro.html', csrf_token=generate_csrf(),
                                   cpf_value=cpf, cpf_error=True,
                                   error_message="CPF inválido. Informe 11 dígitos.")
        if not validar_data_br(data_nasc):
            flash("Data de nascimento inválida. Use DD/MM/AAAA.")
            return render_template('cadastro.html', csrf_token=generate_csrf(),
                                   cpf_value=cpf, cpf_error=False,
                                   error_message="Data de nascimento inválida. Use DD/MM/AAAA.")
        if len(senha) < 6:
            flash("A senha deve ter pelo menos 6 caracteres.")
            return render_template('cadastro.html', csrf_token=generate_csrf(),
                                   cpf_value=cpf, cpf_error=False,
                                   error_message="A senha deve ter pelo menos 6 caracteres.")
        ok = banco.criar_usuario(nome, data_nasc, cpf, endereco, senha)
        if not ok:
            return render_template('cadastro.html', csrf_token=generate_csrf(),
                                   cpf_value=cpf, cpf_error=True,
                                   error_message="Este CPF já possui uma conta vinculada em nosso sistema")
        session['cpf'] = cpf
        session['csrf_token'] = secrets.token_hex(16)
        return redirect(url_for('dashboard'))
    token = generate_csrf()
    return render_template('cadastro.html', csrf_token=token)

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        cpf = request.form.get('cpf','').strip()
        senha = request.form.get('senha','').strip()
        csrf = request.form.get('csrf_token')
        if not validate_csrf(csrf):
            flash("CSRF inválido.")
            return redirect(url_for('login'))
        if not cpf or not senha:
            flash("Informe CPF e senha.")
            token = generate_csrf()
            return render_template('login.html', csrf_token=token, hint_cadastro=True)
        cpf_norm = normalizar_cpf(cpf)
        if not validar_cpf(cpf_norm):
            flash("CPF inválido.")
            token = generate_csrf()
            return render_template('login.html', csrf_token=token, hint_cadastro=True)
        if not banco.buscar_usuario_por_cpf(cpf_norm):
            flash("Usuário não cadastrado")
            token = generate_csrf()
            return render_template('login.html', csrf_token=token, hint_cadastro=True)
        if banco.autenticar(cpf_norm, senha):
            session['cpf'] = cpf_norm
            # regenerate csrf
            session['csrf_token'] = secrets.token_hex(16)
            return redirect(url_for('dashboard'))
        flash("Credenciais inválidas.")
        token = generate_csrf()
        return render_template('login.html', csrf_token=token)
    token = generate_csrf()
    return render_template('login.html', csrf_token=token)

@app.route('/esqueci-senha', methods=['GET','POST'])
def esqueci_senha():
    if request.method == 'POST':
        cpf = normalizar_cpf(request.form.get('cpf',''))
        csrf = request.form.get('csrf_token')
        if not validate_csrf(csrf):
            flash('CSRF inválido.')
            return redirect(url_for('esqueci_senha'))
        if not validar_cpf(cpf):
            flash('CPF inválido.')
            return redirect(url_for('esqueci_senha'))
        if not banco.iniciar_reset(cpf):
            flash('Usuário não cadastrado')
            return redirect(url_for('esqueci_senha'))
        flash('Enviamos um código de verificação para seus contatos cadastrados.')
        session['pending_reset_cpf'] = cpf
        return redirect(url_for('verificar_codigo'))
    return render_template('esqueci_senha.html', csrf_token=generate_csrf())

@app.route('/verificar-codigo', methods=['GET','POST'])
def verificar_codigo():
    if request.method == 'POST':
        cpf = normalizar_cpf(request.form.get('cpf','') or session.get('pending_reset_cpf',''))
        codigo = request.form.get('codigo','').strip()
        csrf = request.form.get('csrf_token')
        if not validate_csrf(csrf):
            flash('CSRF inválido.')
            return redirect(url_for('verificar_codigo'))
        token = banco.verificar_codigo(cpf, codigo)
        if not token:
            flash('Código inválido ou expirado.')
            return redirect(url_for('verificar_codigo'))
        session['reset_token'] = token
        return redirect(url_for('nova_senha'))
    return render_template('verificar_codigo.html', csrf_token=generate_csrf(), cpf=session.get('pending_reset_cpf'))

def _senha_forte(s: str) -> bool:
    return len(s) >= 8 and any(c.isalpha() for c in s) and any(c.isdigit() for c in s)

@app.route('/nova-senha', methods=['GET','POST'])
def nova_senha():
    if request.method == 'POST':
        senha = request.form.get('senha','').strip()
        csrf = request.form.get('csrf_token')
        if not validate_csrf(csrf):
            flash('CSRF inválido.')
            return redirect(url_for('nova_senha'))
        if not _senha_forte(senha):
            flash('A senha deve ter pelo menos 8 caracteres com letras e números.')
            return redirect(url_for('nova_senha'))
        token = session.get('reset_token')
        if not token:
            flash('Fluxo de redefinição não iniciado.')
            return redirect(url_for('esqueci_senha'))
        ok = banco.redefinir_senha(token, senha)
        if not ok:
            flash('Token inválido ou expirado.')
            return redirect(url_for('esqueci_senha'))
        flash('Senha alterada com sucesso. Faça login.')
        return redirect(url_for('login'))
    return render_template('nova_senha.html', csrf_token=generate_csrf())

@app.route('/logout', methods=['POST'])
def logout():
    csrf = request.form.get('csrf_token')
    if not validate_csrf(csrf):
        flash("CSRF inválido.")
        return redirect(url_for('dashboard'))
    session.clear()
    flash("Desconectado com sucesso.")
    return redirect(url_for('index'))

def login_required(func):
    from functools import wraps
    @wraps(func)
    def wrapper(*args, **kwargs):
        if 'cpf' not in session:
            return redirect(url_for('login'))
        return func(*args, **kwargs)
    return wrapper

@app.route('/dashboard')
@login_required
def dashboard():
    cpf = session['cpf']
    usuario = banco.buscar_usuario_por_cpf(cpf)
    conta = banco.buscar_conta_por_cpf(cpf)
    if not conta:
        flash("Conta não encontrada.")
        return redirect(url_for('index'))
    return render_template('dashboard.html', usuario=usuario, conta=conta)

@app.route('/depositar', methods=['POST'])
@login_required
def depositar():
    valor = request.form.get('valor')
    csrf = request.form.get('csrf_token')
    if not validate_csrf(csrf):
        flash("CSRF inválido.")
        return redirect(url_for('dashboard'))
    try:
        valorf = parse_valor(valor)
    except:
        flash("Valor inválido.")
        return redirect(url_for('dashboard'))
    cpf = session['cpf']
    # get conta numero
    conta_num = None
    for c in banco.contas:
        if c.cpf_titular == cpf:
            conta_num = c.numero_conta
            break
    ok,msg = banco.depositar(conta_num, valorf)
    flash(msg)
    return redirect(url_for('dashboard'))

@app.route('/sacar', methods=['POST'])
@login_required
def sacar():
    valor = request.form.get('valor')
    csrf = request.form.get('csrf_token')
    if not validate_csrf(csrf):
        flash("CSRF inválido.")
        return redirect(url_for('dashboard'))
    try:
        valorf = parse_valor(valor)
    except:
        flash("Valor inválido.")
        return redirect(url_for('dashboard'))
    cpf = session['cpf']
    conta_num = None
    for c in banco.contas:
        if c.cpf_titular == cpf:
            conta_num = c.numero_conta
            break
    ok,msg = banco.sacar(conta_num, valorf)
    flash(msg)
    return redirect(url_for('dashboard'))

@app.route('/extrato')
@login_required
def extrato():
    cpf = session['cpf']
    conta_num = None
    for c in banco.contas:
        if c.cpf_titular == cpf:
            conta_num = c.numero_conta
            break
    linhas = banco.emitir_extrato(conta_num)
    return render_template('extrato.html', linhas=linhas)

@app.route('/transferir', methods=['POST'])
@login_required
def transferir():
    destino = request.form.get('destino')
    valor = request.form.get('valor')
    csrf = request.form.get('csrf_token')
    if not validate_csrf(csrf):
        flash("CSRF inválido.")
        return redirect(url_for('dashboard'))
    try:
        destino_num = int(str(destino).strip())
        valorf = parse_valor(valor)
    except:
        flash("Dados inválidos.")
        return redirect(url_for('dashboard'))
    cpf = session['cpf']
    conta_origem = banco.buscar_conta_por_cpf(cpf)
    if not conta_origem:
        flash("Conta não encontrada.")
        return redirect(url_for('dashboard'))
    ok,msg,t_out,t_in = banco.transferir(conta_origem.numero_conta, destino_num, valorf)
    if not ok:
        flash(msg)
        return redirect(url_for('dashboard'))
    return render_template('comprovante.html',
                           mensagem=msg,
                           tx_out=t_out,
                           tx_in=t_in,
                           conta_origem=conta_origem,
                           conta_destino=banco.buscar_conta(destino_num))

# Simple REST endpoints (JSON)
@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.get_json() or {}
    cpf = normalizar_cpf(data.get('cpf')) ; senha = data.get('senha')
    if not banco.buscar_usuario_por_cpf(cpf):
        return jsonify({'erro':'Usuario não cadastrado'}), 404
    if banco.autenticar(cpf, senha):
        session['cpf'] = cpf
        session['csrf_token'] = secrets.token_hex(16)
        return jsonify({'sucesso':True, 'csrf_token':session['csrf_token']})
    return jsonify({'erro':'Credenciais inválidas'}), 401

@app.route('/api/logout', methods=['POST'])
def api_logout():
    token = request.headers.get('X-CSRF-Token') or request.json.get('csrf_token')
    if not validate_csrf(token):
        return jsonify({'erro':'CSRF inválido'}), 403
    session.clear()
    return jsonify({'sucesso':True})

@app.route('/api/depositar', methods=['POST'])
def api_depositar():
    if 'cpf' not in session:
        return jsonify({'erro':'Não autenticado'}), 401
    token = request.headers.get('X-CSRF-Token') or request.json.get('csrf_token')
    if not validate_csrf(token):
        return jsonify({'erro':'CSRF inválido'}), 403
    data = request.get_json() or {}
    valor = data.get('valor')
    try:
        valorf = parse_valor(valor)
    except:
        return jsonify({'erro':'Valor inválido'}), 400
    cpf = session['cpf']
    conta_num = next((c.numero_conta for c in banco.contas if c.cpf_titular==cpf), None)
    ok,msg = banco.depositar(conta_num, valorf)
    if not ok:
        return jsonify({'erro':msg}), 400
    return jsonify({'sucesso':True, 'saldo': banco.buscar_conta(conta_num).saldo})

@app.route('/api/sacar', methods=['POST'])
def api_sacar():
    if 'cpf' not in session:
        return jsonify({'erro':'Não autenticado'}), 401
    token = request.headers.get('X-CSRF-Token') or request.json.get('csrf_token')
    if not validate_csrf(token):
        return jsonify({'erro':'CSRF inválido'}), 403
    data = request.get_json() or {}
    valor = data.get('valor')
    try:
        valorf = parse_valor(valor)
    except:
        return jsonify({'erro':'Valor inválido'}), 400
    cpf = session['cpf']
    conta_num = next((c.numero_conta for c in banco.contas if c.cpf_titular==cpf), None)
    ok,msg = banco.sacar(conta_num, valorf)
    if not ok:
        return jsonify({'erro':msg}), 400
    return jsonify({'sucesso':True, 'saldo': banco.buscar_conta(conta_num).saldo})

@app.route('/api/transferir', methods=['POST'])
def api_transferir():
    if 'cpf' not in session:
        return jsonify({'erro':'Não autenticado'}), 401
    token = request.headers.get('X-CSRF-Token') or request.json.get('csrf_token')
    if not validate_csrf(token):
        return jsonify({'erro':'CSRF inválido'}), 403
    data = request.get_json() or {}
    destino = data.get('destino')
    valor = data.get('valor')
    try:
        destino_num = int(str(destino).strip())
        valorf = parse_valor(valor)
    except:
        return jsonify({'erro':'Dados inválidos'}), 400
    cpf = session['cpf']
    origem = banco.buscar_conta_por_cpf(cpf)
    if not origem:
        return jsonify({'erro':'Conta não encontrada'}), 404
    ok,msg = banco.transferir(origem.numero_conta, destino_num, valorf)
    if not ok:
        return jsonify({'erro':msg}), 400
    return jsonify({'sucesso':True, 'saldo': banco.buscar_conta(origem.numero_conta).saldo})

if __name__ == '__main__':
    port = int(os.environ.get('PORT',5000))
    app.run(host='0.0.0.0', port=port, debug=True)
@app.route('/api/check_cpf')
def api_check_cpf():
    cpf = normalizar_cpf(request.args.get('cpf',''))
    existe = banco.buscar_usuario_por_cpf(cpf) is not None
    return jsonify({'existe': existe})
