from app import app

def test_widget_transparente_presente_no_dashboard():
    client = app.test_client()
    with client.session_transaction() as sess:
        sess['cpf'] = '70995130442'
        sess['csrf_token'] = 'tok'
    r = client.get('/dashboard')
    html = r.get_data(as_text=True)
    assert 'class="widget-transparent"' in html