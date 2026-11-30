#!/usr/bin/env python3
"""Comissões da Amazon Associados puxadas pelo servidor, para o ROI (30/11 Julio: "roi ele não tá puxando da amazon,
corrija isso pra puxar via api").

A Amazon não tem API de ganhos para Associados no Brasil (a PA-API só traz produtos). O relatório de Ganhos da Central
de Associados (associados.amazon.com.br/home/reports) carrega a tabela por uma chamada JSON com a sessão logada.
O Julio conecta uma vez em Conexões colando o "Copiar como cURL" dessa chamada; o servidor repete a chamada trocando
as datas e paginando. Só leitura. A sessão fica em sessoes/amazon_ganhos.json (chmod 600), nunca vai para git.

Grava linhas fonte=amazon em comissoes.json (só da tag dos grupos, conferidosgrupo-20, quando o relatório traz a tag).
Cron a cada 30 min (/etc/cron.d/painel-dash-amazon).
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

MEU = '/root/painel-dash'
sys.path.insert(0, MEU)
import encurtador as enc  # noqa: E402  (parse_curl)

BRT = timezone(timedelta(hours=-3))
SESSAO = f'{MEU}/sessoes/amazon_ganhos.json'
AMOSTRA = f'{MEU}/sessoes/amazon-amostra.json'
TAG = 'conferidosgrupo'
DIAS = int(os.environ.get('AMZ_GANHOS_DIAS', '30'))


def ler(c, p):
    try:
        with open(c, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return p


def gravar(c, d, modo=0o644):
    tmp = c + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, modo)
    os.replace(tmp, c)


def status(ok, detalhe=''):
    st = ler(f'{MEU}/sessoes-status.json', {})
    st['amazon_ganhos'] = {'ok': ok, 'detalhe': detalhe[:200], 'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M')}
    gravar(f'{MEU}/sessoes-status.json', st)


# ------------------------------------------------------------------ chamada
def _troca_datas(url, ini, fim, pular, limite):
    pr = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qsl(pr.query, keep_blank_values=True)
    novo = []
    for k, v in q:
        kl = k.lower()
        if 'start_date' in kl or kl.endswith('[start]') or kl == 'startdate':
            v = str(ini)
        elif 'end_date' in kl or kl.endswith('[end]') or kl == 'enddate':
            v = str(fim)
        elif kl.endswith('[skip]') or kl == 'skip' or 'last_accessed_row_index' in kl or kl == 'offset':
            v = str(pular)
        elif kl.endswith('[limit]') or kl == 'limit':
            v = str(limite)
        elif kl.endswith('[date_range]') or kl == 'date_range':
            v = 'custom'
        elif kl.endswith('[tag_value]'):
            v = TAG + '-20'  # só a tag dos grupos (o site e o gta6dicas ficam fora do ROI)
        elif kl.endswith('[group_by]'):
            v = 'day'
        novo.append((k, v))
    return urllib.parse.urlunparse(pr._replace(query=urllib.parse.urlencode(novo)))


def _pedir(req, url):
    def latin1(v):
        return ''.join(ch if ord(ch) < 256 else urllib.parse.quote(ch) for ch in str(v))
    h = {latin1(k): latin1(v) for k, v in req['headers'].items()}
    corpo = req.get('corpo')
    r = urllib.request.Request(url, data=corpo.encode() if corpo else None, method=req.get('metodo') or 'GET', headers=h)
    with urllib.request.urlopen(r, timeout=30) as resp:
        txt = resp.read().decode('utf-8', 'replace')
    try:
        return json.loads(txt)
    except Exception:
        if '<html' in txt[:500].lower():
            raise RuntimeError('a Amazon devolveu a página de login: a sessão venceu, reconecte em Conexões')
        raise RuntimeError('resposta não é JSON: ' + re.sub(r'\s+', ' ', txt)[:100])


def _registros(o):
    """A maior lista de objetos dentro da resposta (a tabela do relatório)."""
    melhor = []
    def anda(x):
        nonlocal melhor
        if isinstance(x, list):
            if x and all(isinstance(i, dict) for i in x) and len(x) > len(melhor):
                melhor = x
            for i in x:
                anda(i)
        elif isinstance(x, dict):
            for v in x.values():
                anda(v)
    anda(o)
    return melhor


def _total(o):
    for k in ('total_rows', 'totalRows', 'total', 'records_count', 'total_records', 'count'):
        if isinstance(o, dict) and isinstance(o.get(k), (int, float)):
            return int(o[k])
        if isinstance(o, dict):
            for v in o.values():
                if isinstance(v, dict) and isinstance(v.get(k), (int, float)):
                    return int(v[k])
    return None


def _num(v):
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r'[^\d,.-]', '', str(v or ''))
    if not s:
        return 0.0
    if ',' in s and '.' in s:
        s = s.replace('.', '').replace(',', '.') if s.rfind(',') > s.rfind('.') else s.replace(',', '')
    elif ',' in s:
        s = s.replace(',', '.')
    try:
        return float(s)
    except ValueError:
        return 0.0


def _campo(r, *chaves, evita=()):
    for k, v in r.items():
        kl = k.lower()
        if any(c in kl for c in chaves) and not any(e in kl for e in evita):
            return v
    return None


def _data(v):
    s = str(v or '')
    for f in ('%Y-%m-%d', '%d/%m/%Y', '%m/%d/%Y', '%Y%m%d', '%d-%m-%Y'):
        try:
            return datetime.strptime(s[:10], f).strftime('%Y-%m-%d')
        except ValueError:
            pass
    if s.isdigit() and len(s) >= 10:  # epoch (s ou ms)
        t = int(s) / (1000 if len(s) > 11 else 1)
        return datetime.fromtimestamp(t, BRT).strftime('%Y-%m-%d')
    return None


def linhas_de(regs):
    out = []
    for r in regs:
        dia = _data(_campo(r, 'date', 'day', 'data'))
        if not dia:
            continue
        tag = str(_campo(r, 'tracking', 'tag_value') or TAG + '-20')
        if TAG not in tag.lower():
            continue  # comissão do site (conferidos-20) não entra no ROI dos grupos
        bruto = r.get('total_earnings', _campo(r, 'ad_fee', 'earning', 'commission', evita=('rate', 'hva', 'shipped', 'returned')))
        if str(bruto).strip() in ('-', '', 'None'):
            continue  # a Amazon esconde o valor da tag quando o volume é baixo: não inventa
        comissao = _num(bruto)
        valor = _num(r.get('total_ordered_revenue', _campo(r, 'revenue', evita=('fee', 'returned'))))
        qtd = int(_num(r.get('total_ordered_items', _campo(r, 'ordered_items', 'quantity'))) or 0)
        if not comissao and not qtd:
            continue
        asin = str(_campo(r, 'asin') or '')
        nome = str(_campo(r, 'title', 'product', 'produto', 'name', evita=('id',)) or '')
        out.append({'fonte': 'amazon', 'data': dia, 'produto': nome[:200], 'chave': asin, 'asin': asin, 'vendas': qtd,
                    'comissao': round(comissao, 2), 'cliques': 0, 'tipo': 'DIRECT', 'status': 'enviado',
                    'categoria': str(_campo(r, 'category', 'categoria', 'product_group') or ''), 'foto': '',
                    'loja': 'Amazon', 'valor': valor or None, 'tag': tag})
    return out


def puxar(req, dias=DIAS):
    hoje = datetime.now(BRT).date()
    ini, fim = hoje - timedelta(days=dias), hoje
    regs, pular, limite, primeira = [], 0, 200, None
    for _ in range(30):
        d = _pedir(req, _troca_datas(req['url'], ini, fim, pular, limite))
        primeira = primeira or d
        lote = _registros(d)
        regs += lote
        tot = _total(d)
        if not lote or (isinstance(tot, int) and len(regs) >= tot) or (not isinstance(tot, int) and len(lote) < min(limite, 25)):
            break
        pular += len(lote)
        time.sleep(1)
    # amostra só dos nomes de campo e 2 linhas, para conferir o formato (sem cookie nem cabeçalho)
    gravar(AMOSTRA, {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'registros': len(regs),
                     'campos': sorted({k for r in regs for k in r})[:60], 'exemplo': regs[:2],
                     'topo': list(primeira.keys())[:30] if isinstance(primeira, dict) else type(primeira).__name__}, 0o600)
    return ini, hoje, regs


def salvar_sessao(curl_texto):
    req = enc.parse_curl(curl_texto)
    if 'associados.amazon.com.br' not in req['url'] and 'affiliate-program.amazon' not in req['url']:
        return False, 'esse cURL não é da Central de Associados (associados.amazon.com.br > Relatórios > Ganhos).'
    req['salvo'] = datetime.now(BRT).strftime('%Y-%m-%d %H:%M')
    os.makedirs(os.path.dirname(SESSAO), exist_ok=True)
    gravar(SESSAO, req, 0o600)
    try:
        n = main()
    except SystemExit:
        n = None
    st = ler(f'{MEU}/sessoes-status.json', {}).get('amazon_ganhos', {})
    if n is None:
        os.remove(SESSAO)
        return False, st.get('detalhe') or 'não consegui ler o relatório'
    return True, f'conectado: {n} vendas da tag dos grupos em {DIAS} dias'


def main():
    req = ler(SESSAO, None)
    if not req:
        raise SystemExit('Amazon (relatório) não conectada em Conexões')
    try:
        ini, hoje, regs = puxar(req)
    except urllib.error.HTTPError as e:
        status(False, f'a Amazon recusou (HTTP {e.code}): reconecte em Conexões')
        raise SystemExit(1)
    except Exception as e:  # noqa: BLE001
        status(False, f'{type(e).__name__}: {str(e)[:150]}')
        raise SystemExit(1)
    linhas = linhas_de(regs)
    if regs and not linhas:
        cliques = sum(int(_num(r.get('clicks'))) for r in regs)
        status(True, f'{cliques} cliques da tag {TAG}-20 em {DIAS} dias; a Amazon esconde o ganho por tag quando o volume é baixo ("-"), então a comissão dos grupos ainda não aparece')
    c = ler(f'{MEU}/comissoes.json', {'linhas': [], 'importado': {}})
    datas = {(ini + timedelta(days=i)).strftime('%Y-%m-%d') for i in range(DIAS + 1)}
    c['linhas'] = [l for l in c.get('linhas', []) if not (l.get('fonte') == 'amazon' and l.get('data') in datas)] + linhas
    c.setdefault('importado', {})['amazon'] = {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'linhas': len(linhas),
                                               'de': str(ini), 'ate': str(hoje), 'via': 'api da Central de Associados'}
    gravar(f'{MEU}/comissoes.json', c)
    if linhas or not regs:
        status(True, f'{len(linhas)} vendas em {DIAS} dias')
    print(f'{len(linhas)} vendas Amazon; R$ {sum(l["comissao"] for l in linhas):.2f}')
    return len(linhas)


if __name__ == '__main__':
    main()
