#!/usr/bin/env python3
"""Encurtador oficial: meli.la (Mercado Livre) e amzn.to (Amazon) gerados pelo servidor.

30/11 Julio ("os produtos que vc posta tem que ser encurtados do meli e amazon"): não existe API oficial para isso.
O Gerador de links do ML e o SiteStripe da Amazon usam chamadas internas com a sessão logada. O Julio conecta a sessão
colando na dash o "Copiar como cURL" de uma chamada dessas (Conexões); o cURL fica só aqui, em
/root/painel-dash/sessoes/*.json (chmod 600), nunca vai para git nem volta para a dash.

    encurtar(url) -> 'https://meli.la/...' | 'https://amzn.to/...' | None
Cache em /root/painel-dash/curtos.json (por URL limpa). Sem sessão ou sessão vencida: None (e marca o status).
"""
import json
import os
import re
import shlex
import time
import urllib.error
import urllib.parse
import urllib.request

MEU = '/root/painel-dash'
SESSOES = f'{MEU}/sessoes'
CACHE = f'{MEU}/curtos.json'
STATUS = f'{MEU}/sessoes-status.json'
TAG_AMZ = 'conferidosgrupo-20'


def _ler(c, padrao):
    try:
        with open(c, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return padrao


def _gravar(c, d, modo=0o600):
    os.makedirs(os.path.dirname(c), exist_ok=True)
    tmp = c + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, modo)
    os.replace(tmp, c)


def _agora_brt():
    from datetime import datetime, timedelta, timezone
    return datetime.now(timezone(timedelta(hours=-3))).strftime('%Y-%m-%d %H:%M')


def _status(loja, ok, detalhe=''):
    st = _ler(STATUS, {})
    x = st.setdefault(loja, {})
    x.update({'ok': ok, 'detalhe': detalhe[:200], 'teste': _agora_brt()})
    if ok:
        x['ultimo_ok'] = x['teste']
        x['gerados'] = int(x.get('gerados', 0)) + 1
    _gravar(STATUS, st, 0o644)


# ------------------------------------------------------------------ cURL colado na dash
def parse_curl(texto):
    """'Copiar como cURL (bash)' do Chrome -> {url, metodo, headers, corpo}. Aceita a versão cmd do Windows também."""
    t = texto.strip().replace('\\\r\n', ' ').replace('\\\n', ' ').replace('^\r\n', ' ').replace('^\n', ' ')
    if t.lower().startswith('curl ^'):
        t = re.sub(r'\^(.)', r'\1', t)  # formato cmd.exe
    partes = shlex.split(t)
    if not partes or partes[0] != 'curl':
        raise ValueError('não é um comando curl')
    url, metodo, headers, corpo = None, None, {}, None
    i = 1
    while i < len(partes):
        p = partes[i]
        if p in ('-H', '--header'):
            k, _, v = partes[i + 1].partition(':')
            headers[k.strip()] = v.strip()
            i += 2
        elif p in ('-b', '--cookie'):
            headers['cookie'] = partes[i + 1]
            i += 2
        elif p in ('-X', '--request'):
            metodo = partes[i + 1]
            i += 2
        elif p in ('--data', '--data-raw', '--data-binary', '-d', '--data-ascii'):
            corpo = partes[i + 1]
            i += 2
        elif p.startswith('http'):
            url = p
            i += 1
        else:
            i += 1
    if not url:
        raise ValueError('sem URL no curl')
    headers = {k: v for k, v in headers.items() if k.lower() not in ('content-length', 'accept-encoding', 'priority')}
    return {'url': url, 'metodo': metodo or ('POST' if corpo else 'GET'), 'headers': headers, 'corpo': corpo}


def salvar_sessao(loja, curl_texto):
    """Guarda a sessão colada e testa gerando um link. Devolve (ok, mensagem) sem nada secreto."""
    req = parse_curl(curl_texto)
    if loja == 'ml' and 'createLink' not in req['url']:
        return False, 'esse cURL não é do Gerador de links (createLink). Gere um link no painel e copie essa chamada.'
    if loja == 'amazon' and 'amazon.' not in req['url']:
        return False, 'esse cURL não é da Amazon (SiteStripe > Link curto).'
    req['salvo'] = _agora_brt()
    _gravar(f'{SESSOES}/{loja}.json', req)
    teste = 'https://www.mercadolivre.com.br/p/MLB28726333' if loja == 'ml' else 'https://www.amazon.com.br/dp/B0B7283RDP'
    curto = _gerar(loja, teste, cache=False)
    if curto:
        return True, f'conectado: teste gerou {curto}'
    # sessão que não passou no teste não fica salva: senão o robô seguraria as ofertas dessa loja ("só link curto")
    os.remove(f'{SESSOES}/{loja}.json')
    st = _ler(STATUS, {})
    msg = st.get(loja, {}).get('detalhe') or 'não gerou o link de teste'
    st.pop(loja, None)
    _gravar(STATUS, st, 0o644)
    if loja == 'amazon' and '503' in msg:
        msg = ('a Amazon bloqueia o servidor (responde "Algo deu errado" para o IP do datacenter). '
               'Os posts da Amazon seguem com o link completo com a tag conferidosgrupo-20.')
    return False, msg


# ------------------------------------------------------------------ geração
def limpar(url):
    u = (url or '').strip()
    if 'mercadoli' in u:
        return u.split('?')[0].split('#')[0]
    m = re.search(r'/(?:dp|gp/product)/([A-Z0-9]{10})', u)
    if 'amazon.' in u and m:
        return f'https://www.amazon.com.br/dp/{m.group(1)}?tag={TAG_AMZ}'
    return u


def _pedir(req, url_alvo, loja):
    url, corpo = req['url'], req.get('corpo')
    if loja == 'ml':
        # troca a URL do produto do cURL original pela nova (no JSON do corpo)
        try:
            j = json.loads(corpo)
        except Exception:
            raise RuntimeError('corpo do cURL do ML não é JSON')
        def troca(o):
            if isinstance(o, dict):
                return {k: troca(v) for k, v in o.items()}
            if isinstance(o, list):
                return [troca(v) for v in o]
            if isinstance(o, str) and re.match(r'https?://[^ ]*(mercadoli[bv]re\.com|meli\.la|mlb\.)', o):
                return url_alvo
            return o
        corpo = json.dumps(troca(j))
    else:
        # SiteStripe: a URL longa vai num parâmetro da query (longUrl / url)
        pr = urllib.parse.urlparse(url)
        q = urllib.parse.parse_qs(pr.query, keep_blank_values=True)
        chave = next((k for k in q if k.lower() in ('longurl', 'url', 'long_url')), None)
        if not chave:
            raise RuntimeError('cURL da Amazon sem o parâmetro da URL longa')
        q[chave] = [url_alvo]
        for k in list(q):
            if k.lower() in ('storeid', 'tag'):
                q[k] = [TAG_AMZ]  # sempre a tag dos grupos, qualquer que seja a escolhida na SiteStripe
        url = urllib.parse.urlunparse(pr._replace(query=urllib.parse.urlencode(q, doseq=True)))
    # cabeçalho HTTP só aceita latin-1: caractere fora disso (copiado do Chrome) vai em %XX, como o navegador manda
    def latin1(v):
        return ''.join(ch if ord(ch) < 256 else urllib.parse.quote(ch) for ch in str(v))
    headers = {latin1(k): latin1(v) for k, v in req['headers'].items()}
    r = urllib.request.Request(url, data=corpo.encode() if corpo else None, method=req.get('metodo', 'POST'),
                               headers=headers)
    with urllib.request.urlopen(r, timeout=20) as resp:
        if loja == 'ml':
            try:
                import sessao_cookies as _sc
                _sc.guardar('ml.json', resp)
            except Exception:  # noqa: BLE001
                pass
        return resp.read().decode('utf-8', 'replace')


def _gerar_central(url_alvo, cache=True):
    """30/11: amzn.to pela Central de Associados (/tools/services/getShortUrl, o mesmo do botão "link curto" de lá).
    O SiteStripe bloqueia o IP do servidor; a Central não. Usa a sessão da Central conectada em Conexões
    (sessoes/amazon_status.json, a do relatório). A tag é sempre a dos grupos."""
    req = _ler(f'{SESSOES}/amazon_status.json', None)
    if not req:
        return None
    longa = url_alvo if 'tag=' in url_alvo else url_alvo + ('&' if '?' in url_alvo else '?') + f'tag={TAG_AMZ}'
    longa = re.sub(r'tag=[\w-]+', f'tag={TAG_AMZ}', longa)
    if 'linkCode=' not in longa:
        longa += '&linkCode=ll1'
    h = {k: v for k, v in req['headers'].items() if k.lower() not in ('content-length', 'accept-encoding', 'content-type')}
    h.update({'accept': 'application/json, text/javascript, */*; q=0.01', 'x-requested-with': 'XMLHttpRequest'})
    h = {''.join(ch if ord(ch) < 256 else urllib.parse.quote(ch) for ch in str(k)):
         ''.join(ch if ord(ch) < 256 else urllib.parse.quote(ch) for ch in str(v)) for k, v in h.items()}
    u = 'https://associados.amazon.com.br/tools/services/getShortUrl?' + urllib.parse.urlencode({'longUrl': longa})
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=20) as r:
            d = json.loads(r.read())
            try:
                import sessao_cookies as _sc
                _sc.guardar('amazon_status.json', r)
                _sc.guardar('amazon_export.json', r)
            except Exception:  # noqa: BLE001
                pass
    except urllib.error.HTTPError as e:
        _status('amazon', False, f'Central de Associados recusou (HTTP {e.code}): reconecte a Amazon (relatório) em Conexões')
        return None
    except Exception as e:  # noqa: BLE001
        _status('amazon', False, f'{type(e).__name__}: {str(e)[:120]}')
        return None
    curto = d.get('shortUrl') or ''
    if not re.match(r'https://amzn\.to/\w+', curto):
        _status('amazon', False, 'Central de Associados não devolveu amzn.to (sessão vencida?)')
        return None
    _status('amazon', True, 'via Central de Associados')
    if cache:
        c = _ler(CACHE, {})
        c[url_alvo] = {'curto': curto, 't': int(time.time())}
        _gravar(CACHE, c, 0o644)
    return curto


def _gerar(loja, url_alvo, cache=True):
    req = _ler(f'{SESSOES}/{loja}.json', None)
    if not req and loja == 'amazon':
        return _gerar_central(url_alvo, cache)
    if not req:
        return None
    try:
        txt = _pedir(req, url_alvo, loja)
    except urllib.error.HTTPError as e:
        _status(loja, False, f'sessão recusada (HTTP {e.code}): reconecte em Conexões')
        return None
    except Exception as e:  # noqa: BLE001
        _status(loja, False, f'{type(e).__name__}: {str(e)[:120]}')
        return None
    padrao = r'https://meli\.la/[A-Za-z0-9]+' if loja == 'ml' else r'https://amzn\.to/[A-Za-z0-9]+'
    m = re.search(padrao, txt.replace('\\/', '/'))
    if not m:
        _status(loja, False, 'resposta sem link curto: ' + re.sub(r'\s+', ' ', txt)[:120])
        return None
    _status(loja, True)
    if cache:
        c = _ler(CACHE, {})
        c[url_alvo] = {'curto': m.group(0), 't': int(time.time())}
        _gravar(CACHE, c, 0o644)
    return m.group(0)


def loja_de(url):
    u = (url or '').lower()
    if 'meli.la' in u or 'amzn.to' in u:
        return None  # já curto
    if 'mercadoli' in u:
        return 'ml'
    if 'amazon.com' in u:
        return 'amazon'
    return None


def encurtar(url):
    """Link curto oficial para a URL (cache primeiro). None quando não dá."""
    loja = loja_de(url)
    if not loja:
        return url if url and ('meli.la' in url or 'amzn.to' in url) else None
    alvo = limpar(url)
    c = _ler(CACHE, {}).get(alvo)
    if c and time.time() - c.get('t', 0) < 60 * 86400:
        return c['curto']
    return _gerar(loja, alvo)


def config():
    """painel-dash/links.json: {"so_curto": true} = sem link curto, a oferta não sai."""
    return _ler(f'{MEU}/links.json', {'so_curto': True})


if __name__ == '__main__':
    import sys
    print(encurtar(sys.argv[1]) if len(sys.argv) > 1 else json.dumps(_ler(STATUS, {}), ensure_ascii=False))
