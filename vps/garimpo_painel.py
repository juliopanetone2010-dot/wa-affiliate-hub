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
    # 30/11 Julio: "sempre posta o menor valor" -> no Pix vale o preço do Pix (o post diz "no Pix"). "Com Saldo no
    # Mercado Pago" não é para todo mundo: aí fica o preço normal (cartão, o total do parcelamento).
    rotulo = ((preco.get('discount_label') or {}).get('text') or '')
    por_pix, pix = None, False
    if re.search(r'pix|saldo|mercado pago', rotulo, re.I):
        total = next((v.get('price', {}).get('value') for v in (preco.get('installments') or {}).get('values') or []
                      if v.get('key') == 'price_total'), None)
        if 'pix' in rotulo.lower():
            por_pix, pix = por, True
        else:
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
    foto = f"https://http2.mlstatic.com/D_NQ_NP_2X_{fotos[0]['id']}-F.jpg" if fotos else ''  # .jpg: maior e o robô aceita (o .webp ficava abaixo de 15 KB)
    item = m.get('id') or ''
    url = 'https://' + m['url'] if m.get('url') and not m['url'].startswith('http') else (m.get('url') or '')
    num = re.sub(r'\D', '', item)
    return {
        'chave': item, 'mlb': m.get('product_id') or '', 'nome': titulo, 'por': float(por), 'de': float(de) if de else None,
        'desconto': round(100 * (de - por) / de, 1) if de and de > por else 0.0, 'comissao_pct': pct_com,
        'vendidos': (re.search(r'Mais de ([\d.]+(?:mil)?)', vend) or [None, ''])[1], 'foto': foto,
        'url': f'https://produto.mercadolivre.com.br/MLB-{num}-_JM' if num else url, 'url_catalogo': url.split('?')[0],
        'loja': 'Mercado Livre', 'pix': pix, 'preco_pix': float(por_pix) if por_pix and 'pix' in rotulo.lower() else None,
        'preco_saldo': float(por_pix) if por_pix and 'pix' not in rotulo.lower() else None, 'condicao': rotulo,
    }


def buscar(termo, paginas=2):
    out = []
    for p in range(paginas):
        corpo = json.dumps({'search': termo, 'sort': 'relevance', 'filters': [], 'offset': p * 18}).encode()
        req = urllib.request.Request(URL, data=corpo, headers=_headers(), method='POST')
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(r.read())
            try:
                import sessao_cookies as _sc
                _sc.guardar('ml.json', r)  # sessão do ML segue renovada como no navegador
            except Exception:  # noqa: BLE001
                pass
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

# 30/11 Julio: "o que eu adicionar ele tem que identificar o que eu quero e pesquisar" (ex.: "absorvente, papel
# higienico ofertas para casa"). Separa os pedidos, tira palavras de enfeite e troca nicho pelos produtos do nicho.
NICHOS = {
    'casa': ['papel higiênico', 'sabão para roupas', 'amaciante', 'detergente', 'desinfetante'],
    'limpeza': ['sabão para roupas', 'amaciante', 'detergente', 'desinfetante', 'água sanitária'],
    'higiene': ['papel higiênico', 'absorvente', 'creme dental', 'desodorante', 'sabonete'],
    'mercado': ['whey protein', 'creatina', 'pré treino', 'tênis corrida', 'legging fitness', 'smartwatch', 'halter'],
    'pet': ['ração para cães', 'ração para gatos', 'areia para gato'],
    'bebe': ['fralda', 'lenço umedecido', 'fórmula infantil'],
    'beleza': ['perfume', 'protetor solar', 'shampoo', 'hidratante'],
    'cozinha': ['jogo de panelas', 'air fryer', 'potes herméticos', 'cafeteira'],
    'eletro': ['geladeira frost free', 'lavadora de roupas', 'micro-ondas', 'smart tv'],
    'roupas': ['camiseta masculina', 'tênis masculino', 'tênis feminino', 'calça jeans'],
    'suplementos': ['whey protein', 'creatina', 'multivitamínico'],
    'fitness': ['whey protein', 'creatina', 'pré treino', 'tênis corrida', 'legging fitness', 'smartwatch', 'halter'],
    'ferramentas': ['parafusadeira', 'furadeira', 'lavadora de alta pressão'],
}
SINONIMOS = {'casa': 'casa', 'lar': 'casa', 'limpeza': 'limpeza', 'higiene': 'higiene', 'mercado': 'mercado',
             'supermercado': 'mercado', 'pet': 'pet', 'cachorro': 'pet', 'gato': 'pet', 'bebe': 'bebe', 'bebê': 'bebe',
             'beleza': 'beleza', 'cozinha': 'cozinha', 'eletro': 'eletro', 'eletrodomesticos': 'eletro',
             'eletrodomésticos': 'eletro', 'roupa': 'roupas', 'roupas': 'roupas', 'moda': 'roupas',
             'suplemento': 'suplementos', 'suplementos': 'suplementos', 'fitness': 'fitness', 'fit': 'fitness', 'treino': 'fitness',
             'academia': 'fitness', 'maromba': 'fitness', 'ferramenta': 'ferramentas', 'ferramentas': 'ferramentas'}
ENFEITE = {'oferta', 'ofertas', 'promo', 'promocao', 'promoção', 'promocoes', 'promoções', 'achadinho', 'achadinhos',
           'barato', 'barata', 'baratos', 'baratas', 'desconto', 'descontos', 'melhor', 'melhores', 'para', 'pra', 'pro',
           'de', 'do', 'da', 'dos', 'das', 'no', 'na', 'em', 'com', 'coisa', 'coisas', 'produto', 'produtos', 'item',
           'itens', 'tudo', 'top', 'boas', 'bons', 'boa', 'bom', 'quero', 'garimpar', 'garimpa', 'procura', 'busca',
           'um', 'uma', 'uns', 'umas', 'o', 'a', 'os', 'as', 'eu', 'me', 'meu', 'minha', 'tem', 'teria', 'procuro',
           'procurando', 'preciso', 'precisando', 'gostaria', 'queria', 'alguem', 'alguém', 'favor', 'pfv', 'pf', 'por',
           'mais', 'muito', 'nova', 'novo', 'urgente', 'hoje', 'ai', 'aí', 'aqui', 'esse', 'essa', 'isso', 'também', 'tambem'}


ACESSORIO = ('suport', 'porta', 'dispens', 'acessori', 'capa', 'organiz', 'refil', 'adesiv', 'peca', 'tapete', 'saboneteira', 'lixeira',
             'control', 'filtro', 'tubo', 'mangueira', 'capacitor', 'placa', 'sensor', 'protetor', 'cobertura', 'kit instal', 'kit de instal', 'gas')


def _sem_acento(t):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFD', (t or '').lower()) if unicodedata.category(c) != 'Mn')


def relevante(termo, nome):
    """O produto é o que foi pedido? Todas as palavras do termo (raiz de 5 letras) no nome, e não é acessório dele
    (busca de "papel higiênico" trazia suporte de papel higiênico com 70% off)."""
    n = _sem_acento(nome)
    # 01/12 Julio ("escrevi ar condicionado e ele não conseguiu"): palavra de 2 letras ("ar", "tv") também conta;
    # antes "ar condicionado" virava só "condicionado" e o nome tinha que começar com ela.
    palavras = [w[:max(4, len(w) - 2)] for w in _sem_acento(termo).split() if len(w) >= 2 and w not in ENFEITE]
    if palavras and not all(w in n for w in palavras):
        return False
    # a palavra principal tem que estar no começo do nome (o produto em si), não no meio ("tapete absorvente")
    inicio = [w for w in re.findall(r'[a-z0-9]+', n) if w not in ('kit', 'com', 'de', 'para', 'unidades', 'un', 'und', 'pacote', 'combo', 'leve', 'pague') and not w.isdigit() and not re.fullmatch(r'kit\d+|\d+x?|\d+un', w)][:3]
    # palavra única: o nome tem que COMEÇAR com ela ("café" não pega "Filtro de Café"; 30/11 interagir)
    inteira = [w for w in _sem_acento(termo).split() if len(w) >= 2 and w not in ENFEITE]
    # palavra única: o nome COMEÇA com ela inteira (aceita plural): "café" não pega "Cafeteira" nem "Filtro de Café"
    if len(palavras) == 1 and not (inicio and inicio[0].startswith(inteira[0]) and len(inicio[0]) - len(inteira[0]) <= 2):
        return False
    t = _sem_acento(termo)
    return not any(x.startswith(a) for x in inicio[:2] for a in ACESSORIO if a not in t)


def corrigir(termo, nomes):
    """30/11 Julio: "se eu adicionar bicicleta (ou escrever errado) ele tem que garimpar". O ML já corrige a busca
    ("biciclecta" traz bicicletas), mas o filtro procura a palavra digitada no nome. Troca cada palavra que não aparece
    em nenhum nome pela mais parecida que aparece (difflib, 75%). Sem correção, devolve o termo como veio."""
    import difflib
    vocab = {}
    for nm in nomes:
        for w in re.findall(r'[a-z0-9]+', _sem_acento(nm)):
            if len(w) > 2:
                vocab[w] = vocab.get(w, 0) + 1
    novas, mudou = [], False
    for w in _sem_acento(termo).split():
        if len(w) <= 2 or w in ENFEITE or any(w[:max(4, len(w) - 2)] in v for v in vocab):
            novas.append(w)
            continue
        perto = difflib.get_close_matches(w, sorted(vocab, key=vocab.get, reverse=True)[:300], n=1, cutoff=0.75)
        novas.append(perto[0] if perto else w)
        mudou = mudou or bool(perto)
    return ' '.join(novas) if mudou else termo


def entender(termos):
    """Lista de textos da dash -> (termos de busca, explicação). Mantém GERAIS como está."""
    out, explica = [], []
    for bruto in termos:
        t = str(bruto or '').strip()
        if not t:
            continue
        if t == GERAIS:
            out.append(t)
            continue
        t = re.sub(r'[?!.:;"()*_~]', ' ', t.lower())
        for comp in ('lava e seca', 'cama mesa e banho', 'tv e som', 'mesa e cadeira'):
            t = t.replace(comp, comp.replace(' e ', '_e_'))
        # "ofertas" no meio também separa: "papel higiênico ofertas para casa" = papel higiênico + casa
        for parte in re.split(r'\s*(?:[,;/+\n]|\be\b|\bou\b|\bofertas?\b|\bpromo[çc](?:ão|ao|ões|oes)\b)\s*', t):
            parte = parte.replace('_e_', ' e ')
            palavras = [w for w in parte.split() if w not in ENFEITE]
            if not palavras:
                continue
            nicho = next((SINONIMOS[w] for w in palavras if w in SINONIMOS), None)
            resto = [w for w in palavras if w not in SINONIMOS]
            if resto:
                out.append(' '.join(resto))
            elif nicho:
                out += NICHOS[nicho]
                explica.append(f'{" ".join(palavras)} = {", ".join(NICHOS[nicho])}')
    vistos, final = set(), []
    import unicodedata
    for t in out:
        k = ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
        if k not in vistos:
            vistos.add(k)
            final.append(t)
    return final[:12], explica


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


def cupons_vistos(horas=48):
    """01/12 Julio: "quando garimpar, garimpa cupom também e fala se tem ou não". A página do produto no ML pede
    reCAPTCHA para o servidor (não se contorna), então o cupom vem de duas fontes: (1) o mesmo produto postado com
    cupom por um concorrente nas últimas 48 h (espelho-ofertas*.jsonl), por id do anúncio ou do catálogo; (2) os códigos
    do canal oficial de afiliados do ML (cupons-ml.json), que valem em produtos elegíveis."""
    import os
    corte = (datetime.now(BRT) - timedelta(hours=horas)).strftime('%Y-%m-%d %H:%M')
    vistos = {}
    for arq in ('/root/waha/espelho-ofertas.jsonl', '/root/waha/espelho-ofertas-acai.jsonl'):
        if not os.path.exists(arq):
            continue
        with open(arq, 'rb') as f:
            f.seek(max(0, os.path.getsize(arq) - 6_000_000))
            linhas = f.read().decode('utf-8', 'replace').splitlines()[1:]
        for l in linhas:
            try:
                x = json.loads(l)
            except ValueError:
                continue
            cod = str(x.get('cupom') or '').strip()
            if not cod or (x.get('quando_brt') or '') < corte or not re.fullmatch(r'[A-Za-z0-9]{4,25}', cod):
                continue
            for k in (x.get('mlb'), x.get('asin')):
                if k:
                    vistos[str(k).upper()] = {'codigo': cod.upper(), 'onde': (x.get('grupo') or '')[:30],
                                              'quando': (x.get('quando_brt') or '')[5:16], 'por_post': x.get('por'),
                                              'quando_brt': x.get('quando_brt') or ''}
    return vistos


def preco_com_cupom(v, por):
    """01/12 Julio: "no preço coloca sempre o mais barato, com cupom e Pix ... mas confere antes pra ver se é aquilo
    mesmo". Só vale cupom VISTO NO MESMO PRODUTO nas últimas 24 h, e o preço do post do concorrente tem que fechar com
    o nosso: até 35% abaixo do preço de agora (mesma regra do espelho) e nunca acima. Cupom do canal não muda o preço
    (o ML não confirma quanto ele abate no item)."""
    if not v or not v.get('por_post'):
        return None
    corte = (datetime.now(BRT) - timedelta(hours=24)).strftime('%Y-%m-%d %H:%M')
    pp = float(v['por_post'])
    if (v.get('quando_brt') or '') < corte or not (por / 1.35 <= pp < por):
        return None
    # confere pela regra do código quando ele é do canal oficial (cupons-ml.json): o preço não pode ficar abaixo do que
    # o cupom dá sobre o nosso preço de agora (ex.: LARCOMESTILO 8% até R$ 30 em R$ 293,48 = R$ 263,48, e não os R$ 255
    # do post deles). Fica com o maior dos dois, o seguro.
    try:
        hoje = datetime.now(BRT).strftime('%Y-%m-%d')
        cods = json.load(open('/root/waha/cupons-ml.json', encoding='utf-8')).get('cupons', [])
        c = next((x for x in cods if x.get('codigo', '').upper() == v['codigo']), None)
        if c:
            if (c.get('valido_ate') or '9999') < hoje or float(c.get('minimo') or 0) > por:  # vencido ou abaixo do mínimo
                return None
            tira = float(c['valor']) if c['tipo'] == 'reais' else min(por * float(c['valor']) / 100, float(c.get('maximo') or 1e9))
            pp = max(pp, por - tira)
    except Exception:  # noqa: BLE001
        pass
    return round(pp, 2) if pp < por else None


def cupom_do_item(chave='', mlb='', asin=''):
    vistos = cupons_vistos(24)
    return vistos.get(str(chave or '').upper()) or vistos.get(str(mlb or '').upper()) or vistos.get(str(asin or '').upper())


def cupom_canal(nome, por):
    """Melhor código do canal oficial de afiliados do ML para o produto (mesma regra do robô: categoria e mínimo)."""
    try:
        import sys
        sys.path.insert(0, '/root/waha')
        import robo_ofertas as r
        txt = r.cupom_canal(nome, por)
    except Exception:  # noqa: BLE001
        return None
    m = re.search(r'\*([A-Z0-9]{4,25})\*\s*\S*\s*\(([^)]*)\)', txt or '')
    return {'codigo': m.group(1), 'regra': m.group(2)} if m else None


def por_cupom(achados):
    vistos = cupons_vistos()
    for x in achados:
        v = vistos.get(str(x.get('chave') or '').upper()) or vistos.get(str(x.get('mlb') or '').upper())             or vistos.get(str(x.get('asin') or '').upper())
        if v:
            x['cupom'], x['cupom_info'] = v['codigo'], f"cupom {v['codigo']} visto no {v['onde']} ({v['quando']})"
            base = min(float(x['por']), float(x.get('preco_pix') or x['por']))
            pc = preco_com_cupom(v, base)
            if pc:
                x['preco_cupom'] = pc
                x['cupom_info'] += f" · com o cupom R$ {pc:.2f}".replace('.', ',')
            continue
        if x.get('loja', 'Mercado Livre') == 'Mercado Livre':
            c = cupom_canal(x.get('nome', ''), float(x.get('por') or 0))
            if c:
                x['cupom'], x['cupom_info'] = c['codigo'], f"cupom do canal do ML {c['codigo']} ({c['regra']})"
                continue
        x['cupom'], x['cupom_info'] = None, 'sem cupom'
    return achados


def garimpar_amazon(termos, desconto_min, preco_min=0, por_termo=5, mostrar_abaixo=False, vistos=None):
    """09/12 Julio: "liga a Amazon no garimpar da dash". Busca por palavra na Creators API e confere preço, "de" e
    estoque no get_items. Só em estoque; desconto só quando a própria Amazon mostra o "de"."""
    import sys
    if '/root/waha' not in sys.path:
        sys.path.insert(0, '/root/waha')
    import amazon_api
    from concurrent.futures import ThreadPoolExecutor
    vistos = vistos if vistos is not None else set()

    def _um(t):
        achados = [x for x in amazon_api.search_items(t, n=10) if x.get('asin')]
        filtro = t
        if achados and not any(relevante(t, x.get('nome', '')) for x in achados):
            filtro = corrigir(t, [x.get('nome', '') for x in achados])
        achados = [x for x in achados if relevante(filtro, x.get('nome', ''))]
        info, _ = amazon_api.get_items([x['asin'] for x in achados][:10]) if achados else ({}, None)
        lista = []
        for a, y in (info or {}).items():
            por, de = float(y.get('por') or 0), float(y.get('de') or 0)
            if y.get('estoque') != 'IN_STOCK' or not por or por < float(preco_min or 0):
                continue
            desc = 100 * (de - por) / de if de > por else 0.0
            foto = re.sub(r'\._[A-Z]{2}\d+_\.', '._SL1500_.', y.get('foto') or '')
            lista.append({'url': f'https://www.amazon.com.br/dp/{a}', 'asin': a, 'chave': a, 'nome': y.get('nome', ''),
                          'por': round(por, 2), 'de': round(de, 2) if de > por else None, 'desconto': round(desc, 1),
                          'foto': foto, 'loja': 'Amazon', 'termo': filtro, 'comissao_pct': None})
        return lista

    def _tenta(t):
        try:
            return _um(t)
        except Exception:  # noqa: BLE001
            return []

    out = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        resultados = list(ex.map(_tenta, termos))
    for lista in resultados:
        lista = sorted([x for x in lista if x['chave'] not in vistos], key=lambda x: x['desconto'], reverse=True)
        bons = [x for x in lista if x['desconto'] >= float(desconto_min)]
        if not bons and mostrar_abaixo:
            bons = [dict(x, abaixo_min=True) for x in lista[:3]]
        for x in bons[:por_termo]:
            vistos.add(x['chave'])
            out.append(x)
    return out


def garimpar(termos, desconto_min=30, preco_min=0, por_termo=10, ignorar_min=10, mostrar_abaixo=False, amazon=False, ml=True):
    """Produtos dos termos com desconto >= desconto_min, ordenados pelo desconto. Grava em garimpo.json."""
    achados, vistos, erros = [], set(), []
    lista_termos, explica = entender(termos)
    from concurrent.futures import ThreadPoolExecutor
    def _busca(t):
        try:
            return t, buscar('' if t == GERAIS else t, 3 if t == GERAIS else 2), None
        except Exception as e:  # noqa: BLE001
            return t, None, e
    with ThreadPoolExecutor(max_workers=4) as ex:
        resultados = list(ex.map(_busca, lista_termos)) if ml else []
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
        filtro = t
        if t != GERAIS and lista and not any(relevante(t, x['nome']) for x in lista):
            filtro = corrigir(t, [x['nome'] for x in lista])
            if filtro != t:
                explica.append(f'{t} = {filtro} (corrigi a escrita)')
        bons = [x for x in lista if x['desconto'] >= float(desconto_min) and x['por'] >= float(preco_min or 0)
                and x['chave'] not in vistos and (t == GERAIS or relevante(filtro, x['nome']))]
        bons.sort(key=lambda x: (x['desconto'], x['comissao_pct'] or 0), reverse=True)
        if not bons and mostrar_abaixo and t != GERAIS:
            # 01/12: só na tela Garimpar. Nada passou no desconto: mostra os 5 melhores do produto, marcados, em vez de
            # voltar vazio (o ar quase nunca passa de 20% no ML). Os robôs não usam isso.
            bons = sorted([x for x in lista if x['chave'] not in vistos and x['por'] >= float(preco_min or 0)
                           and relevante(filtro, x['nome'])], key=lambda x: x['desconto'], reverse=True)[:5]
            for x in bons:
                x['abaixo_min'] = True
        t = 'ofertas gerais' if t == GERAIS else filtro
        for x in bons[:por_termo]:
            vistos.add(x['chave'])
            achados.append({**x, 'termo': t})
    if amazon:
        try:
            achados += garimpar_amazon([t for t in lista_termos if t != GERAIS], desconto_min, preco_min,
                                       min(por_termo, 5 if ml else 10), mostrar_abaixo, vistos)
        except Exception as e:  # noqa: BLE001
            erros.append(f'Amazon: {type(e).__name__}')
    achados.sort(key=lambda x: (not x.get('abaixo_min'), x['desconto']), reverse=True)
    # 30/11 Julio: "só garimpa o que a gente não postou nos últimos 10 min". O que saiu antes disso fica marcado.
    recentes = postados_recentes(ignorar_min)
    achados = [x for x in achados if x['url'] not in recentes]
    hoje = postados_recentes(24 * 60)
    for x in achados:
        x['postado_em'] = hoje.get(x['url'])
    try:
        por_cupom(achados)
    except Exception:  # noqa: BLE001
        pass
    res = {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'termos': termos, 'desconto_min': desconto_min,
           'itens': achados, 'erros': erros, 'buscados': lista_termos, 'entendi': explica}
    with open(f'{MEU}/garimpo.json', 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res


if __name__ == '__main__':
    import sys
    r = garimpar(sys.argv[1:] or ['smart tv'], 25)
    print(len(r['itens']), r['erros'])
    for x in r['itens'][:5]:
        print(x['desconto'], x['por'], x['de'], x['comissao_pct'], x['nome'][:60])
