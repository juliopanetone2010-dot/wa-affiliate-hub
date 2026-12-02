#!/usr/bin/env python3
"""Comissões do Mercado Livre Afiliados puxadas pelo servidor (painel de Métricas), para o ROI e o ranking da dash.

30/11 Julio ("a comissão tem que vim VIA api"): o ML não tem API pública de ganhos; o painel de Métricas
(mercadolivre.com.br/afiliados/dashboard) usa /affiliate-program/api/dashboard/*. Usamos a MESMA sessão que o
Julio conectou em Conexões (sessoes/ml.json, a do Gerador de links), só leitura.

Grava em /root/painel-dash/comissoes.json (linhas fonte=ml, uma por venda) e ml-diario.json (cliques e ganhos por dia).
Cron a cada 30 min (/etc/cron.d/painel-dash).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

MEU = '/root/painel-dash'
BRT = timezone(timedelta(hours=-3))
BASE = 'https://www.mercadolivre.com.br/affiliate-program/api/dashboard/'
DIAS = int(os.environ.get('ML_GANHOS_DIAS', '30'))


def ler(c, p):
    try:
        with open(c, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return p


def gravar(c, d):
    tmp = c + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, c)


def cabecalhos():
    s = ler(f'{MEU}/sessoes/ml.json', None)
    if not s:
        raise SystemExit('ML não conectado em Conexões')
    def latin1(v):
        return ''.join(ch if ord(ch) < 256 else urllib.parse.quote(ch) for ch in str(v))
    fora = {'content-type', 'origin', 'x-csrf-token', 'traceparent'}
    h = {latin1(k): latin1(v) for k, v in s['headers'].items() if k.lower() not in fora}
    h['accept'] = 'application/json'
    h['referer'] = 'https://www.mercadolivre.com.br/afiliados/dashboard'
    return h


def pegar(caminho, ini, fim, extra=None):
    q = {'metric_tab': 'general', 'type': 'GENERAL',
         'filter_time_range': f'{ini:%Y-%m-%d}T00:00:00.000-03:00--{fim:%Y-%m-%d}T00:00:00.000-03:00',
         '_t': int(time.time() * 1000), **(extra or {})}
    req = urllib.request.Request(BASE + caminho + '?' + urllib.parse.urlencode(q), headers=cabecalhos())
    with urllib.request.urlopen(req, timeout=30) as r:
        try:
            sys.path.insert(0, MEU)
            import sessao_cookies as _sc
            _sc.guardar('ml.json', r)
        except Exception:  # noqa: BLE001
            pass
        return json.loads(r.read())


def status(ok, detalhe=''):
    st = ler(f'{MEU}/sessoes-status.json', {})
    st['ml_ganhos'] = {'ok': ok, 'detalhe': detalhe[:200], 'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M')}
    tmp = f'{MEU}/sessoes-status.json.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o644)
    os.replace(tmp, f'{MEU}/sessoes-status.json')


def visitar_painel():
    """A cada 6 h abre o painel de afiliados como o navegador faz: perto do vencimento o ML troca o cookie de sessão
    (nsa_rotok) e o sessao_cookies guarda o novo. Assim a sessão colada em Conexões não vence."""
    marca = f'{MEU}/.ml-visita'
    try:
        if time.time() - os.path.getmtime(marca) < 6 * 3600:
            return
    except FileNotFoundError:
        pass
    open(marca, 'w').close()
    try:
        import sessao_cookies as _sc
        h = cabecalhos()
        h['accept'] = 'text/html'
        r = urllib.request.urlopen(urllib.request.Request('https://www.mercadolivre.com.br/afiliados/dashboard', headers=h), timeout=30)
        _sc.guardar('ml.json', r)
    except Exception:  # noqa: BLE001
        pass


def main():
    visitar_painel()
    hoje = datetime.now(BRT).date()
    ini, fim = hoje - timedelta(days=DIAS), hoje + timedelta(days=1)  # o fim do filtro é exclusivo: inclui hoje
    try:
        dias_lista, pagina = [], 1  # o painel aceita no máximo 50 por página
        while True:
            d = pegar('detalle-diario/general', ini, fim, {'items_per_page': 50, 'page': pagina})
            dias_lista += d.get('item_list', [])
            if len(dias_lista) >= int(d.get('total_results') or 0) or not d.get('item_list') or pagina > 5:
                break
            pagina += 1
        diario = {'item_list': dias_lista}
        vendas, pagina = [], 1
        while True:
            d = pegar('sales/general', ini, fim, {'items_per_page': 50, 'page': pagina})
            vendas += d.get('item_list', [])
            if len(vendas) >= int(d.get('total_results') or 0) or not d.get('item_list') or pagina > 40:
                break
            pagina += 1
    except urllib.error.HTTPError as e:
        status(False, f'painel do ML recusou (HTTP {e.code}): reconecte o ML em Conexões')
        raise SystemExit(1)
    except Exception as e:  # noqa: BLE001
        status(False, f'{type(e).__name__}: {str(e)[:150]}')
        raise SystemExit(1)

    linhas, ids, canceladas = [], set(), []
    for v in vendas:
        if v.get('id') in ids:
            continue
        ids.add(v.get('id'))
        if v.get('status') in ('CANCELLED', 'CANCELED'):
            # 02/12 Julio: "atualiza na dash quando tiver pedido devolvido". Fica fora da comissão (vale 0), mas
            # guardada à parte com a comissão que se perdeu, para a dash mostrar e o celular avisar.
            try:
                dia_c = datetime.strptime(v['date'], '%d/%m/%Y').strftime('%Y-%m-%d')
            except Exception:  # noqa: BLE001
                continue
            canceladas.append({'id': v.get('id'), 'compra': v.get('purchaseId'), 'data': dia_c,
                               'produto': (v.get('productName') or '')[:200], 'foto': v.get('productImage', ''),
                               'valor': v.get('saleValue'), 'unidades': int(v.get('saleUnits') or 1),
                               'motivo': {'REFUND': 'devolução'}.get(v.get('statusDetail') or '', (v.get('statusDetail') or 'cancelada').lower()),
                               'comissao_perdida': round(float(v.get('saleValue') or 0) * float(v.get('commissionPercentage') or 0) / 100, 2),
                               'tipo': v.get('saleType', '')})
            continue
        try:
            dia = datetime.strptime(v['date'], '%d/%m/%Y').strftime('%Y-%m-%d')
        except Exception:
            continue
        link = v.get('link') or ''
        num = ''.join(ch for ch in link.split('MLB-')[1].split('-')[0] if ch.isdigit()) if 'MLB-' in link else ''
        linhas.append({'fonte': 'ml', 'id': v.get('id'), 'data': dia, 'produto': (v.get('productName') or '')[:200],
                       'chave': f'MLB{num}' if num else '', 'vendas': int(v.get('saleUnits') or 1),
                       'comissao': float(v.get('commissionValue') or 0), 'cliques': 0,
                       'tipo': v.get('saleType', ''), 'status': v.get('status', ''), 'categoria': v.get('categoryName', ''),
                       'foto': v.get('productImage', ''), 'loja': v.get('storeName', ''), 'valor': v.get('saleValue')})
    c = ler(f'{MEU}/comissoes.json', {'linhas': [], 'importado': {}})
    datas = {l['data'] for l in linhas} | {(ini + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(DIAS + 1)}
    c['linhas'] = [l for l in c.get('linhas', []) if not (l.get('fonte') == 'ml' and l.get('data') in datas)] + linhas
    c['canceladas_ml'] = sorted(canceladas, key=lambda x: x['data'], reverse=True)
    c.setdefault('importado', {})['ml'] = {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'linhas': len(linhas),
                                           'de': str(ini), 'ate': str(hoje), 'via': 'api do painel'}
    gravar(f'{MEU}/comissoes.json', c)
    gravar(f'{MEU}/ml-diario.json', {'atualizado': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'),
                                     'dias': {x['date']: {'cliques': x.get('touchpoints', 0), 'pedidos': x.get('orders', 0),
                                                          'unidades': x.get('quantity', 0), 'ganhos': x.get('earnings', 0)}
                                              for x in diario.get('item_list', [])}})
    status(True, f'{len(linhas)} vendas em {DIAS} dias')
    try:
        import sys as _s
        _s.path.insert(0, MEU)
        import atualizacao
        hoje_s = str(hoje)
        atualizacao.registrar('ml', [len(linhas), round(sum(l['comissao'] for l in linhas), 2),
                                     [(x['date'], x.get('touchpoints'), x.get('earnings')) for x in diario.get('item_list', []) if str(x.get('date', '')) >= str(hoje - timedelta(days=2))]], 15)
    except Exception:  # noqa: BLE001
        pass
    print(f'{len(linhas)} vendas; R$ {sum(l["comissao"] for l in linhas):.2f}')


if __name__ == '__main__':
    main()
