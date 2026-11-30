#!/usr/bin/env python3
"""Prévia de um link colado na dash (30/11 Julio: "a galera manda links assim... coloca uma opção de eu colocar o link
e vc montar o texto e a imagem e manda ... com nosso link de afiliado").

    python3 link_info.py URL  -> JSON {ok, loja, nome, por, de, foto, url, mlb, chave, desconto} ou {ok: false, erro}

Mercado Livre (meli.la de qualquer um, perfil social, página do produto): usa as mesmas funções do espelho
(destino_loja + social_card) e, se faltar preço, a busca da Central de Afiliados. O link postado é sempre o nosso
(o publicar() troca pelo meli.la nosso). Amazon: o VPS é bloqueado, então só devolve o ASIN e pede o preço na dash.
"""
import json
import re
import sys

sys.path.insert(0, '/root/waha')
sys.path.insert(0, '/root/painel-dash')
_argv, sys.argv = sys.argv, ['espelho']
import espelho_grupos as eg  # noqa: E402
sys.argv = _argv


def info(url):
    url = url.strip()
    if not re.match(r'https?://', url):
        url = 'https://' + url
    final = eg.destino_loja(url)
    if re.search(r'amazon\.com\.br|amzn\.', final):
        asin = (re.search(r'/(?:dp|gp/product)/([A-Z0-9]{10})', final) or [None, None])[1]
        if not asin:
            return {'ok': False, 'erro': 'link da Amazon sem o código do produto (ASIN)'}
        return {'ok': True, 'loja': 'Amazon', 'asin': asin, 'chave': asin, 'url': f'https://www.amazon.com.br/dp/{asin}',
                'nome': '', 'por': None, 'de': None, 'foto': '', 'precisa_preco': True,
                'aviso': 'A Amazon bloqueia o servidor: informe nome, preço e foto para postar.'}
    if not re.search(r'mercadoli[bv]re', final):
        return {'ok': False, 'erro': f'loja não suportada ({final.split("/")[2] if "//" in final else final[:40]}): só ML e Amazon'}
    d = eg.social_card(final) if '/social/' in final else None
    item = (d or {}).get('item') or (lambda m: f'MLB{m.group(1)}' if m else None)(re.search(r'MLB-?(\d{6,})', final))
    if not d:
        # página do produto: tenta a busca da Central de Afiliados pelo código
        try:
            import garimpo_painel as gp
            achados = [x for x in gp.buscar(item or final, 1) if not item or x['chave'] == item] or gp.buscar(item or final, 1)[:1]
            if achados:
                x = achados[0]
                d = {'item': x['chave'], 'pid': x['mlb'], 'nome': x['nome'], 'por': x['por'], 'de': x['de'], 'foto': x['foto']}
        except Exception:
            d = None
    if not d or not d.get('por'):
        return {'ok': False, 'erro': 'não consegui ler o produto e o preço desse link no ML'}
    item = d.get('item') or item
    num = re.sub(r'\D', '', item or '')
    por, de = float(d['por']), float(d.get('de') or 0)
    return {'ok': True, 'loja': 'Mercado Livre', 'chave': item, 'mlb': d.get('pid') or item, 'nome': d.get('nome', ''),
            'por': por, 'de': de or None, 'foto': d.get('foto', ''),
            'desconto': round(100 * (de - por) / de, 1) if de > por else 0,
            'url': f'https://produto.mercadolivre.com.br/MLB-{num}-_JM' if num else final.split('?')[0]}


if __name__ == '__main__':
    try:
        print(json.dumps(info(sys.argv[1]), ensure_ascii=False))
    except Exception as e:  # noqa: BLE001
        print(json.dumps({'ok': False, 'erro': f'{type(e).__name__}: {str(e)[:150]}'}, ensure_ascii=False))
