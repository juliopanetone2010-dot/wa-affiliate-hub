#!/root/painel-dash/.venv/bin/python
"""Notificações no celular (Web Push) da dash.

30/11 Julio: "cria uma aba de notificação pra eu ativar no meu celular pra quando atualizar as vendas chegar no meu celular".
Roda no venv /root/painel-dash/.venv (pywebpush), separado do Python dos robôs.

    push.py chave                       -> imprime a chave pública VAPID (cria o par na 1ª vez)
    push.py enviar TIPO "título" "texto" [url]   -> manda para quem assinou esse tipo
    push.py vendas                      -> confere vendas novas do ML (comissoes.json) e avisa
    push.py numeros                     -> avisa se um número do WhatsApp saiu do ar
    push.py conexoes                    -> avisa se a sessão do ML/Amazon caiu, voltou ou vai vencer
Assinaturas em /root/painel-dash/push-assinaturas.json (gravadas pela API).
"""
import base64
import json
import os
import sys
import time
import urllib.request

MEU = '/root/painel-dash'
VAPID = f'{MEU}/vapid.json'
SUBS = f'{MEU}/push-assinaturas.json'
CONTATO = 'mailto:painel@conferidos.com'


def ler(c, p):
    try:
        with open(c, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return p


def gravar(c, d, modo=0o600):
    tmp = c + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, modo)
    os.replace(tmp, c)


def chaves():
    v = ler(VAPID, None)
    if v:
        return v
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    priv = ec.generate_private_key(ec.SECP256R1())
    pem = priv.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption()).decode()
    pub = priv.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    v = {'privada_pem': pem, 'publica': base64.urlsafe_b64encode(pub).decode().rstrip('=')}
    gravar(VAPID, v)
    return v


def enviar(tipo, titulo, texto, url='/', tag=None):
    # 01/12 Julio: venda de ar e de cueca chegaram juntas e o celular só mostrou a cueca: com a mesma tag uma
    # notificação substitui a outra. Cada venda agora leva tag própria.
    tag = tag or f"{tipo}-{time.time_ns()}"
    from py_vapid import Vapid
    from pywebpush import WebPushException, webpush
    v = chaves()
    chave_vapid = Vapid.from_pem(v['privada_pem'].encode())  # 30/11: a lib não lê o PEM como texto; passa o objeto
    subs = ler(SUBS, {'itens': []})
    vivos, enviados = [], 0
    for s in subs.get('itens', []):
        if tipo not in (s.get('tipos') or []) and tipo != 'teste':
            vivos.append(s)
            continue
        try:
            webpush(subscription_info=s['assinatura'],
                    data=json.dumps({'title': titulo, 'body': texto, 'url': url, 'tag': tag}, ensure_ascii=False),
                    vapid_private_key=chave_vapid, vapid_claims={'sub': CONTATO}, ttl=3600,
                    headers={'Urgency': 'high'})  # entrega na hora (não espera o celular acordar)
            s['ultimo_envio'] = time.strftime('%Y-%m-%d %H:%M')
            enviados += 1
            vivos.append(s)
            _registrar(tipo, titulo, s.get('nome'), 'ok')
        except WebPushException as e:
            cod = getattr(getattr(e, 'response', None), 'status_code', 0)
            _registrar(tipo, titulo, s.get('nome'), f'erro {cod}: {str(e)[:120]}')
            if cod not in (404, 410):  # 404/410 = o celular cancelou: tira da lista
                vivos.append(s)
    subs['itens'] = vivos
    gravar(SUBS, subs)
    # 02/12 Julio: "caíram duas vendas e notificou só uma". As duas saíram no mesmo segundo e o iPhone (Apple Push)
    # mostrou uma só. Agora cada aviso espera 4 s antes do próximo e fica registrado em push-envios.jsonl.
    time.sleep(4)
    return enviados


def _registrar(tipo, titulo, aparelho, res):
    try:
        with open(f'{MEU}/push-envios.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps({'quando': time.strftime('%Y-%m-%d %H:%M:%S'), 'tipo': tipo, 'titulo': titulo,
                                'aparelho': aparelho, 'resultado': res}, ensure_ascii=False) + '\n')
    except OSError:
        pass


def brl(v):
    return f'R$ {v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def vendas():
    """Avisa cada venda nova do ML (comparando com as já vistas). Na 1ª vez só marca, sem avisar o histórico."""
    c = ler(f'{MEU}/comissoes.json', {'linhas': []})
    vistas_arq = f'{MEU}/push-vendas-vistas.json'
    vistas = ler(vistas_arq, None)
    chave = lambda l: f"{l.get('data')}|{l.get('produto')}|{l.get('comissao')}|{l.get('tipo')}"  # noqa: E731
    atuais = [l for l in c.get('linhas', []) if l.get('fonte') == 'ml']
    if vistas is None:
        gravar(vistas_arq, {'itens': [chave(l) for l in atuais]})
        return 0
    ja = set(vistas.get('itens', []))
    novas = [l for l in atuais if chave(l) not in ja]
    # 01/12 Julio: venda com mais de uma unidade (ar Vix 9000, vendas=2) vira um aviso por unidade, com a comissão
    # dividida ("1 de 2 · Ar Condicionado..."). Limite e resumo contam unidades.
    avisos = []
    for l in novas:
        un = max(1, int(float(l.get('vendas') or 1)))
        tipo = 'direta' if l.get('tipo') == 'DIRECT' else 'indireta'
        cada = float(l.get('comissao') or 0) / un
        for k in range(un):
            avisos.append((f"Nova venda {tipo}: {brl(cada)} de comissão",
                           (f'{k + 1} de {un} · ' if un > 1 else '') + f"{(l.get('produto') or '')[:90]}", f"/roi?dia={l.get('data')}"))
    for titulo, texto, url in avisos[:5]:
        enviar('vendas', titulo, texto, url)
    if len(avisos) > 5:
        total = sum(float(l.get('comissao') or 0) for l in novas)
        enviar('vendas', f'{len(avisos)} vendas novas no ML', f'{brl(total)} de comissão no total', '/roi')
    gravar(vistas_arq, {'itens': list(ja | {chave(l) for l in atuais})[-5000:]})
    return len(novas)


def canceladas_ml():
    """02/12 Julio: avisa quando uma venda do ML é cancelada ou devolvida (a comissão dela some do total)."""
    c = ler(f'{MEU}/comissoes.json', {})
    atuais = c.get('canceladas_ml') or []
    arq = f'{MEU}/push-canceladas-vistas.json'
    vistas = ler(arq, None)
    ids = [str(x.get('id')) for x in atuais]
    if vistas is None:
        gravar(arq, {'itens': ids})
        return 0
    ja = set(vistas.get('itens', []))
    novas = [x for x in atuais if str(x.get('id')) not in ja]
    for x in novas[:5]:
        enviar('vendas', f"Venda {'devolvida' if x.get('motivo') == 'devolução' else 'cancelada'}: -{brl(float(x.get('comissao_perdida') or 0))} de comissão",
               f"{(x.get('produto') or '')[:90]}", f"/roi?dia={x.get('data')}")
    if len(novas) > 5:
        enviar('vendas', f'{len(novas)} vendas canceladas no ML',
               f"-{brl(sum(float(x.get('comissao_perdida') or 0) for x in novas))} de comissão no total", '/roi')
    gravar(arq, {'itens': list(ja | set(ids))[-5000:]})
    return len(novas)


def vendas_amazon():
    """01/12 Julio: "teve venda na Amazon e a dash não notificou". O relatório Tracking-Id é o ACUMULADO de 31/10 até
    o dia mais recente lido (tag dos grupos + Other). Se o total de pedidos ou de ganhos subiu desde a última leitura,
    avisa a diferença. Na 1ª vez só marca."""
    dias = ler(f'{MEU}/amazon-relatorios.json', {}).get('dias', {})
    if not dias:
        return 0
    ult = max(dias)
    x = dias[ult]
    t = x.get('total')  # 01/12: total de todas as tags (site, grupos, Other); sem ele (leitura antiga), não compara
    if not t:
        return 0
    atual = {'dia': ult, 'pedidos': float(t.get('pedidos') or 0), 'ganhos': float(t.get('ganhos') or 0),
             'receita': float(t.get('receita_pedida') or 0)}
    arq = f'{MEU}/push-amazon-visto.json'
    visto = ler(arq, None)
    gravar(arq, {**atual, 'total': True})
    if visto is None or 'total' not in visto or visto.get('dia', '') > ult:
        return 0
    novos = int(round(atual['pedidos'] - float(visto.get('pedidos') or 0)))
    ganho = atual['ganhos'] - float(visto.get('ganhos') or 0)
    if novos > 0:
        rec = atual['receita'] - float(visto.get('receita') or 0)
        enviar('vendas', f"{novos} pedido{'s' if novos > 1 else ''} novo{'s' if novos > 1 else ''} na Amazon",
               f"{brl(rec)} em produtos pedidos" + (f" · comissão subiu {brl(ganho)}" if ganho >= 0.01 else ' · a comissão entra quando a Amazon enviar'), '/roi')
    elif ganho >= 0.01:
        enviar('vendas', f'Comissão da Amazon subiu {brl(ganho)}', f"Pedido enviado virou ganho · {brl(atual['ganhos'])} no mês", '/roi')
    return max(novos, 0)


def numeros():
    """Avisa quando uma sessão do WhatsApp sai do ar (e quando volta)."""
    env = {}
    for linha in open('/root/waha/.env', encoding='utf-8'):
        if '=' in linha:
            k, v = linha.strip().split('=', 1)
            env[k] = v
    req = urllib.request.Request('http://127.0.0.1:3010/api/sessions?all=true', headers={'X-Api-Key': env.get('WAHA_API_KEY', '')})
    sess = json.load(urllib.request.urlopen(req, timeout=15))
    estado_arq = f'{MEU}/push-numeros.json'
    antes = ler(estado_arq, {})
    agora = {s['name']: s.get('status') for s in sess}
    for nome, st in agora.items():
        if antes.get(nome) and antes[nome] != st:
            if st != 'WORKING':
                enviar('numeros', f'Número {nome} fora do ar ({st})', 'Reconecte pelo QR na dash: Números WhatsApp.', '/numeros')
            elif antes[nome] != 'WORKING':
                enviar('numeros', f'Número {nome} voltou', 'Conectado de novo.', '/numeros')
    gravar(estado_arq, agora, 0o644)


def conexoes():
    """30/11 Julio: avisa no celular quando a sessão do ML ou da Amazon cai, volta, ou vai vencer (3 dias antes)."""
    subs = ler(SUBS, {'itens': []})
    if not subs.get('migr_conexoes'):  # quem já tinha o celular cadastrado passa a receber este tipo
        for x in subs.get('itens', []):
            if 'conexoes' not in (x.get('tipos') or []):
                x['tipos'] = (x.get('tipos') or []) + ['conexoes']
        subs['migr_conexoes'] = True
        gravar(SUBS, subs)
    est_arq = f'{MEU}/push-conexoes.json'
    est = ler(est_arq, {})
    nomes = {'ml': 'Mercado Livre (meli.la)', 'ml_ganhos': 'Mercado Livre (comissão)', 'amazon': 'Amazon (amzn.to)',
             'amazon_ganhos': 'Amazon (comissão)'}
    st = ler(f'{MEU}/sessoes-status.json', {})
    for k, nome in nomes.items():
        ok = (st.get(k) or {}).get('ok')
        if ok is None:
            continue
        antes = est.get(k)
        if antes is not None and antes != ok:
            if not ok:
                enviar('conexoes', f'Conexão caiu: {nome}', ((st.get(k) or {}).get('detalhe') or 'reconecte em Conexões')[:120], '/conexoes')
            else:
                enviar('conexoes', f'Conexão voltou: {nome}', 'Funcionando de novo.', '/conexoes')
        est[k] = ok
    try:
        sys.path.insert(0, MEU)
        import sessao_cookies
        vence = sessao_cookies.vence_ml()
    except Exception:  # noqa: BLE001
        vence = None
    if vence:
        from datetime import datetime
        dias = (vence - datetime.now(vence.tzinfo)).total_seconds() / 86400
        marca = vence.strftime('%Y-%m-%d')
        if dias <= 3 and est.get('avisou_vence_ml') != marca:
            enviar('conexoes', f'Sessão do Mercado Livre vence {"hoje" if dias < 1 else f"em {int(dias)} dia(s)"}',
                   'Cole o cURL do Gerador de links de novo em Conexões para não parar.', '/conexoes')
            est['avisou_vence_ml'] = marca
        est['vence_ml'] = vence.strftime('%d/%m/%Y %H:%M')
    gravar(est_arq, est, 0o644)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'chave':
        print(chaves()['publica'])
    elif cmd == 'enviar':
        print(enviar(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else '/'))
    elif cmd == 'vendas':
        print(vendas(), vendas_amazon(), canceladas_ml())
    elif cmd == 'numeros':
        numeros()
    elif cmd == 'conexoes':
        conexoes()
