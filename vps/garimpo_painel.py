#!/usr/bin/env python3
"""Garimpo na hora pela dash, sem o PC (30/11 Julio: "garimpar na hora via servidor ... porcentagem de desconto e oq eu
quero garimpar geladeira tv etc, e opção de postar no grupo aquela hora").

A API pública do ML não dá mais preço (/products/X/items -> 403). A busca da Central de Afiliados
(/affiliate-program/api/hub/search, a mesma da tela "Busque produtos") devolve preço atual, preço antigo, desconto,
comissão e vendidos. Usamos a sessão do ML conectada em Conexões (sessoes/ml.json), só leitura.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

MEU = '/root/painel-dash'
BRT = timezone(timedelta(hours=-3))
URL = 'https://www.mercadolivre.com.br/affiliate-program/api/hub/search?is_affiliate=true&device=desktop'


def _headers():
    s = json.load(open(f'{MEU}/sessoes/ml.json', encoding='utf-8'))
    lat = lambda v: ''.join(c if ord(c) < 256 else urllib.parse.quote(c) for c in str(v))  # noqa: E731
    h = {lat(k): lat(v) for k, v in s['headers'].items() if k.lower() != 'traceparent'}
    h['content-type'] = 'application/json'
    h['referer'] = 'https://www.mercadolivre.com.br/afiliados/hub'
    return h


def _comp(card, tipo):
    for c in card.get('components') or []:
        if c.get('type') == tipo:
            return c.get(tipo) or {}
    return {}


def _card(card):
    m = card.get('metadata') or {}
    preco = _comp(card, 'price')
    por = (preco.get('current_price') or {}).get('value')
    de = (preco.get('previous_price') or {}).get('value')
    if not por:
        return None
    # "40% OFF no Pix" / "com Saldo no Mercado Pago": o preço grande só vale nessa condição. Usamos o preço normal
    # (cartão, o "ou R$ X em 10x" do parcelamento), que é o que o robô sempre posta; o do Pix fica só de informação.
    rotulo = ((preco.get('discount_label') or {}).get('text') or '')
    por_pix = None
    if re.search(r'pix|saldo|mercado pago', rotulo, re.I):
        total = next((v.get('price', {}).get('value') for v in (preco.get('installments') or {}).get('values') or []
                      if v.get('key') == 'price_total'), None)
        if not total:
            return None  # sem o preço normal não dá para postar com segurança
        por_pix, por = por, total
    titulo = _comp(card, 'title').get('text', '')
    com = ''
    for c in card.get('components') or []:
        if c.get('id') == 'affiliates_commission_chip':
            com = ((c.get('chip') or {}).get('pill') or {}).get('text', '')
    pct_com = float(re.search(r'(\d+(?:[.,]\d+)?)\s*%', com).group(1).replace(',', '.')) if re.search(r'\d', com) else None
    vend = (_comp(card, 'review_compacted') or {}).get('alt_text', '')
    fotos = (card.get('pictures') or {}).get('pictures') or []
    foto = f"https://http2.mlstatic.com/D_NQ_NP_2X_{fotos[0]['id']}-F.webp" if fotos else ''
    item = m.get('id') or ''
    url = 'https://' + m['url'] if m.get('url') and not m['url'].startswith('http') else (m.get('url') or '')
    num = re.sub(r'\D', '', item)
    return {
        'chave': item, 'mlb': m.get('product_id') or '', 'nome': titulo, 'por': float(por), 'de': float(de) if de else None,
        'desconto': round(100 * (de - por) / de, 1) if de and de > por else 0.0, 'comissao_pct': pct_com,
        'vendidos': (re.search(r'Mais de ([\d.]+(?:mil)?)', vend) or [None, ''])[1], 'foto': foto,
        'url': f'https://produto.mercadolivre.com.br/MLB-{num}-_JM' if num else url, 'url_catalogo': url.split('?')[0],
        'loja': 'Mercado Livre', 'preco_pix': float(por_pix) if por_pix else None, 'condicao': rotulo,
    }


def buscar(termo, paginas=2):
    out = []
    for p in range(paginas):
        corpo = json.dumps({'search': termo, 'sort': 'relevance', 'filters': [], 'offset': p * 18}).encode()
        req = urllib.request.Request(URL, data=corpo, headers=_headers(), method='POST')
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read())
        cards = (d.get('polycard_client_model') or {}).get('polycards') or []
        out += [x for x in (_card(c) for c in cards) if x]
        if not d.get('next_offset'):
            break
        time.sleep(1)
    return out


def garimpar(termos, desconto_min=30, preco_min=0, por_termo=10):
    """Produtos dos termos com desconto >= desconto_min, ordenados pelo desconto. Grava em garimpo.json."""
    achados, vistos, erros = [], set(), []
    for t in [t.strip() for t in termos if t and t.strip()][:12]:
        try:
            lista = buscar(t)
        except urllib.error.HTTPError as e:
            erros.append(f'{t}: o ML recusou (HTTP {e.code}); reconecte o ML em Conexões')
            break
        except Exception as e:  # noqa: BLE001
            erros.append(f'{t}: {type(e).__name__}')
            continue
        bons = [x for x in lista if x['desconto'] >= float(desconto_min) and x['por'] >= float(preco_min or 0)
                and x['chave'] not in vistos]
        bons.sort(key=lambda x: (x['desconto'], x['comissao_pct'] or 0), reverse=True)
        for x in bons[:por_termo]:
            vistos.add(x['chave'])
            achados.append({**x, 'termo': t})
        time.sleep(1)
    achados.sort(key=lambda x: x['desconto'], reverse=True)
    # marca o que já saiu nos grupos nas últimas 24 h (o robô não repete nesse prazo)
    corte = (datetime.now(BRT) - timedelta(hours=24)).strftime('%Y-%m-%d %H:%M:%S')
    postados = {}
    for arq in ('/root/waha/ofertas-postadas.jsonl', '/root/waha/ofertas-postadas-acai.jsonl'):
        try:
            for l in open(arq, encoding='utf-8').readlines()[-600:]:
                try:
                    x = json.loads(l)
                except ValueError:
                    continue
                if (x.get('data_brt') or '') >= corte and x.get('url_produto'):
                    postados[x['url_produto']] = x['data_brt']
        except OSError:
            pass
    for x in achados:
        x['postado_em'] = postados.get(x['url'])
    res = {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'termos': termos, 'desconto_min': desconto_min,
           'itens': achados, 'erros': erros}
    with open(f'{MEU}/garimpo.json', 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res


if __name__ == '__main__':
    import sys
    r = garimpar(sys.argv[1:] or ['smart tv'], 25)
    print(len(r['itens']), r['erros'])
    for x in r['itens'][:5]:
        print(x['desconto'], x['por'], x['de'], x['comissao_pct'], x['nome'][:60])
