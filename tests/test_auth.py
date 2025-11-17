import re
from app import app, banco

def _extract_csrf(html: str):
    m = re.search(r'name="csrf_token" value="([a-f0-9]+)"', html)
    assert m, 'CSRF token não encontrado'
    return m.group(1)

def test_login_usuario_nao_cadastrado():
    client = app.test_client()
    r = client.get('/login')
    token = _extract_csrf(r.get_data(as_text=True))
    r = client.post('/login', data={'cpf':'00000000000','senha':'qualquer','csrf_token':token}, follow_redirects=True)
    assert 'Usuário não cadastrado' in r.get_data(as_text=True)

def test_login_credenciais_invalidas():
    client = app.test_client()
    r = client.get('/login')
    token = _extract_csrf(r.get_data(as_text=True))
    r = client.post('/login', data={'cpf':'70995130442','senha':'senha_errada','csrf_token':token}, follow_redirects=True)
    assert 'Credenciais inválidas' in r.get_data(as_text=True)

def test_fluxo_cadastro_e_login():
    client = app.test_client()
    # cadastro
    r = client.get('/cadastro')
    token = _extract_csrf(r.get_data(as_text=True))
    dados = {
        'nome':'Teste Usuario',
        'data_nascimento':'01/01/1990',
        'cpf':'55544433322',
        'endereco':'Rua A, 123',
        'senha':'segura123',
        'csrf_token':token
    }
    r = client.post('/cadastro', data=dados, follow_redirects=False)
    assert r.status_code == 302 and '/dashboard' in r.headers.get('Location','')
    # após cadastro, acessar dashboard
    r2 = client.get('/dashboard')
    assert r2.status_code == 200

def test_reset_senha_fluxo():
    client = app.test_client()
    r = client.get('/esqueci-senha')
    token = _extract_csrf(r.get_data(as_text=True))
    r = client.post('/esqueci-senha', data={'cpf':'70995130442','csrf_token':token}, follow_redirects=True)
    assert 'Enviamos um código de verificação' in r.get_data(as_text=True)
    code = banco._reset_codes['70995130442']['code']
    r = client.get('/verificar-codigo')
    token2 = _extract_csrf(r.get_data(as_text=True))
    r = client.post('/verificar-codigo', data={'cpf':'70995130442','codigo':code,'csrf_token':token2}, follow_redirects=False)
    assert r.status_code == 302 and '/nova-senha' in r.headers.get('Location','')
    r = client.get('/nova-senha')
    token3 = _extract_csrf(r.get_data(as_text=True))
    r = client.post('/nova-senha', data={'senha':'NovaSenha123','csrf_token':token3}, follow_redirects=True)
    assert 'Senha alterada com sucesso' in r.get_data(as_text=True)