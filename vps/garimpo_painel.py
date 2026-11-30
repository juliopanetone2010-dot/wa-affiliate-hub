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
        'loja': 'Mercado Livre', 'preco_pix': float(por_pix) if por_pix and 'pix' in rotulo.lower() else None,
        'preco_saldo': float(por_pix) if por_pix and 'pix' not in rotulo.lower() else None, 'condicao': rotulo,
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


# categoria do painel de vendas do ML -> buscas (para o piloto "o que a gente mais vende")
CATEGORIA_TERMOS = {
    'Ar e Ventilação': ['ar condicionado split inverter', 'ventilador', 'climatizador'],
    'Cozinha': ['jogo de panelas', 'panela de pressão', 'potes herméticos'],
    'Ferramentas Elétricas': ['parafusadeira', 'furadeira', 'lavadora de alta pressão'],
    'Pequenos Eletrodomésticos': ['air fryer', 'aspirador de pó', 'liquidificador', 'cafeteira'],
    'Cuidado da Casa e Lavanderia': ['mop', 'organizador', 'varal'],
    'Banheiros': ['chuveiro', 'kit banheiro'],
    'Malas e Bolsas': ['mala de viagem', 'mochila'],
    'Calçados': ['tênis masculino', 'tênis feminino'],
    'Eletrodomésticos': ['geladeira frost free', 'lavadora de roupas', 'micro-ondas'],
    'Televisores': ['smart tv'],
    'Suplementos Alimentares': ['whey protein', 'creatina'],
}
GERAIS = '__gerais__'  # busca vazia = ofertas gerais de todos os nichos


def termos_que_vendem(n=6):
    """As buscas das categorias que mais deram comissão nos últimos 30 dias (painel do ML), na ordem."""
    try:
        c = json.load(open(f'{MEU}/comissoes.json', encoding='utf-8'))
    except Exception:
        c = {'linhas': []}
    peso = {}
    for l in c.get('linhas', []):
        if l.get('fonte') == 'ml':
            peso[l.get('categoria') or ''] = peso.get(l.get('categoria') or '', 0) + float(l.get('comissao') or 0)
    termos = []
    for cat, _ in sorted(peso.items(), key=lambda x: -x[1]):
        for t in CATEGORIA_TERMOS.get(cat, []):
            if t not in termos:
                termos.append(t)
    return (termos or ['ar condicionado split inverter', 'smart tv', 'air fryer'])[:n]


def postados_recentes(minutos):
    """url_produto -> data do post, para o que saiu nos grupos nos últimos `minutos`."""
    corte = (datetime.now(BRT) - timedelta(minutes=minutos)).strftime('%Y-%m-%d %H:%M:%S')
    out = {}
    for arq in ('/root/waha/ofertas-postadas.jsonl', '/root/waha/ofertas-postadas-acai.jsonl'):
        try:
            for l in open(arq, encoding='utf-8').readlines()[-800:]:
                try:
                    x = json.loads(l)
                except ValueError:
                    continue
                if (x.get('data_brt') or '') >= corte and x.get('url_produto'):
                    out[x['url_produto']] = x['data_brt']
        except OSError:
            pass
    return out


def garimpar(termos, desconto_min=30, preco_min=0, por_termo=10, ignorar_min=10):
    """Produtos dos termos com desconto >= desconto_min, ordenados pelo desconto. Grava em garimpo.json."""
    achados, vistos, erros = [], set(), []
    lista_termos = [t.strip() for t in termos if t and t.strip()][:12]
    from concurrent.futures import ThreadPoolExecutor
    def _busca(t):
        try:
            return t, buscar('' if t == GERAIS else t, 3 if t == GERAIS else 2), None
        except Exception as e:  # noqa: BLE001
            return t, None, e
    with ThreadPoolExecutor(max_workers=4) as ex:
        resultados = list(ex.map(_busca, lista_termos))
    for t, lista, erro in resultados:
        try:
            if erro:
                raise erro
        except urllib.error.HTTPError as e:
            erros.append(f'{t}: o ML recusou (HTTP {e.code}); reconecte o ML em Conexões')
            break
        except Exception as e:  # noqa: BLE001
            erros.append(f'{t}: {type(e).__name__}')
            continue
        bons = [x for x in lista if x['desconto'] >= float(desconto_min) and x['por'] >= float(preco_min or 0)
                and x['chave'] not in vistos]
        bons.sort(key=lambda x: (x['desconto'], x['comissao_pct'] or 0), reverse=True)
        t = 'ofertas gerais' if t == GERAIS else t
        for x in bons[:por_termo]:
            vistos.add(x['chave'])
            achados.append({**x, 'termo': t})
    achados.sort(key=lambda x: x['desconto'], reverse=True)
    # 30/11 Julio: "só garimpa o que a gente não postou nos últimos 10 min". O que saiu antes disso fica marcado.
    recentes = postados_recentes(ignorar_min)
    achados = [x for x in achados if x['url'] not in recentes]
    hoje = postados_recentes(24 * 60)
    for x in achados:
        x['postado_em'] = hoje.get(x['url'])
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
