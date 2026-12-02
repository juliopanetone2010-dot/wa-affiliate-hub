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
    caminho = req['url'].split('?')[0].lower()
    if '/export' in caminho or 'download' in caminho or 'draw/' in req['url']:
        # 30/11: o relatório "Tracking-Id" do download traz o ganho da tag dos grupos (a tabela esconde com "-").
        # Três chamadas: gerar (export), status (lista os prontos) e baixar o arquivo.
        if caminho.endswith('/status'):
            nome, texto = 'amazon_status', 'status dos relatórios'
        elif 'download' in caminho or 'draw/' in req['url']:
            nome, texto = 'amazon_baixar', 'baixar relatório'
        else:
            nome, texto = 'amazon_export', 'gerar relatório'
        gravar(f'{MEU}/sessoes/{nome}.json', req, 0o600)
        falta = [t for n, t in (('amazon_export', 'gerar (export)'), ('amazon_status', 'status'), ('amazon_baixar', 'baixar (Fazer download)'))
                 if not os.path.exists(f'{MEU}/sessoes/{n}.json')]
        return True, f'chamada de {texto} guardada' + (f'. Falta: {", ".join(falta)}' if falta else '. Tenho as três.')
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


# ------------------------------------------------------------------ relatório Tracking-Id pelo download (30/11)
# A tabela da tela esconde o ganho por tag ("-"); o relatório de download "Tracking-Id" mostra a linha
# conferidosgrupo-20 com pedidos, enviados e ganhos. A Amazon aceita um pedido de relatório por vez e leva alguns
# minutos para gerar, então cada rodada (cron a cada 30 min) faz: baixa o que ficou pronto -> pede o próximo dia.
# Ordem dos dias: ontem e anteontem sempre (os ganhos mudam quando o pedido é enviado), depois os mais antigos.
PEDIDOS = f'{MEU}/amazon-relatorios.json'
# relatório de 1 dia esconde o ganho ("-"); acumulado desde a âncora mostra. Ganho do dia = acumulado(d) - acumulado(d-1)
ANCORA = '2026-10-31'
DOWNLOAD = 'https://associados.amazon.com.br/p/reporting/download?store_id={loja}&file={arq}&name=Tracking-Id.zip'


def _cab(req, so=None):
    def latin1(v):
        return ''.join(ch if ord(ch) < 256 else urllib.parse.quote(ch) for ch in str(v))
    return {latin1(k): latin1(v) for k, v in req['headers'].items() if not so or k.lower() in so}


def _xlsx_linhas(b):
    import io
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(b))
    xlsx = next(n for n in z.namelist() if n.endswith('.xlsx'))
    x = zipfile.ZipFile(io.BytesIO(z.read(xlsx)))
    folha = x.read('xl/worksheets/sheet1.xml').decode('utf-8', 'replace')
    comp = []
    if 'xl/sharedStrings.xml' in x.namelist():
        comp = re.findall(r'<t[^>]*>([^<]*)</t>', x.read('xl/sharedStrings.xml').decode('utf-8', 'replace'))
    out = []
    for row in re.findall(r'<row[^>]*>(.*?)</row>', folha, re.S):
        cel = []
        for c in re.findall(r'<c\b([^>]*)>(.*?)</c>', row, re.S):
            m = re.search(r'<(?:t|v)[^>]*>([^<]*)</(?:t|v)>', c[1])
            v = m.group(1) if m else ''
            cel.append(comp[int(v)] if 't="s"' in c[0] and v.isdigit() else v)
        out.append(cel)
    return out


def _linha_grupo(tabela, alvo=TAG):
    """Linha de uma tag no Tracking-Id (padrão: a dos grupos; 'other' = venda que a Amazon não liga a uma tag) -> dict."""
    cab = [c.lower() for c in tabela[0]] if tabela else []
    for l in tabela[1:]:
        if l and (l[0].strip().lower() == 'other' if alvo == 'other' else alvo in l[0].lower()):
            d = dict(zip(cab, l))
            def n(*chaves):
                for k in chaves:
                    for kk, v in d.items():
                        if kk.startswith(k):
                            return _num(v) if str(v).strip() not in ('-', '') else None
                return None
            return {'cliques': n('cliques'), 'pedidos': n('produtos pedidos'), 'receita_pedida': n('receita solicitada'),
                    'enviados': n('produtos enviados'), 'receita_enviada': n('receita de produtos enviados'),
                    'ganhos': n('ganhos totais'), 'devolvidos': n('produtos devolvidos')}
    return None


def _total_tabela(tabela):
    """01/12 Julio ("teve +300 de comissão ontem"): soma de TODAS as tags do Tracking-Id. A Amazon troca a venda de
    balde conforme o período (no dia 30/11 sozinho os R$ 351 caem em "Other"; no acumulado do mês, em conferidos-20),
    então só o total da conta é estável. "-" (tráfego baixo, escondido) conta 0."""
    cab = [c.lower() for c in tabela[0]] if tabela else []
    campos = {'cliques': 'cliques', 'pedidos': 'produtos pedidos', 'receita_pedida': 'receita solicitada',
              'enviados': 'produtos enviados', 'receita_enviada': 'receita de produtos enviados',
              'ganhos': 'ganhos totais', 'devolvidos': 'produtos devolvidos'}
    tot = {k: 0.0 for k in campos}
    for l in tabela[1:]:
        d = dict(zip(cab, l))
        for k, pre in campos.items():
            v = next((vv for kk, vv in d.items() if kk.startswith(pre)), None)
            if v is not None and str(v).strip() not in ('-', ''):
                tot[k] += _num(v) or 0
    return tot


def _pedir_relatorio(exp, dia):
    corpo = json.loads(exp['corpo'])
    q = corpo['query']
    ini, fim = datetime.strptime(ANCORA, '%Y-%m-%d'), datetime.strptime(dia, '%Y-%m-%d')
    q.update({'fromDate': ini.strftime('%Y-%m-%dT03:00:00.000Z'), 'toDate': fim.strftime('%Y-%m-%dT03:00:00.000Z'),
              'start_date': ANCORA, 'end_date': dia, 'selectionType': 'custom', 'cache_filter': 'custom',
              'trackingIdValues': '', 'trackingId': 'all', 'types': ['trackingid'], 'trackingid_filter': {'tag_id': 'all'}})
    for k, v in list(q.items()):
        if isinstance(v, dict) and 'enabled' in v:
            q[k] = {'enabled': k == 'trackingid'}
    r = urllib.request.Request(exp['url'], data=json.dumps(corpo).encode(), method='POST', headers=_cab(exp))
    with urllib.request.urlopen(r, timeout=30) as resp:
        return resp.read().decode('utf-8', 'replace')


def _renovar_token(*reqs):
    """O "authorization: Bearer" do cURL vence em ~1 h; os cookies duram. A página da Central traz um token novo
    (associateIdentityToken) a cada carga: pega ele e troca nas chamadas."""
    h = {k: v for k, v in _cab(reqs[0]).items() if k.lower() in ('cookie', 'user-agent', 'accept-language')}
    _resp = urllib.request.urlopen(urllib.request.Request('https://associados.amazon.com.br/p/reporting/earnings', headers=h),
                                   timeout=30)
    html = _resp.read().decode('utf-8', 'replace')
    try:
        import sessao_cookies as _sc  # a Amazon renova os cookies na carga da página: guarda nas duas chamadas
        if _sc.guardar('amazon_status.json', _resp) + _sc.guardar('amazon_export.json', _resp):
            for r in reqs:
                novo = ler(f'{MEU}/sessoes/amazon_status.json', {}).get('headers', {})
                ck = next((v for k, v in novo.items() if k.lower() == 'cookie'), None)
                for k in list(r['headers']):
                    if k.lower() == 'cookie' and ck:
                        r['headers'][k] = ck
    except Exception:  # noqa: BLE001
        pass
    m = re.search(r'associateIdentityToken\\?"\s*:\s*\\?"([A-Za-z0-9._\-]{50,})', html)
    if not m:
        return False
    for r in reqs:
        for k in list(r['headers']):
            if k.lower() == 'authorization':
                r['headers'][k] = 'Bearer ' + m.group(1)
    return True


def rodada_download():
    exp, st = ler(f'{MEU}/sessoes/amazon_export.json', None), ler(f'{MEU}/sessoes/amazon_status.json', None)
    if not exp or not st:
        return None
    _renovar_token(st, exp)
    ped = ler(PEDIDOS, {'dias': {}, 'pendente': None})
    loja = re.search(r'store_id=([\w-]+)', st['url']).group(1)
    lista = json.loads(urllib.request.urlopen(urllib.request.Request(st['url'], headers=_cab(st)), timeout=30).read())
    pend = ped.get('pendente')
    if pend:
        meus = [x for x in lista if x.get('report_name') == 'Tracking-Id' and int(x.get('scheduled_timestamp') or 0) >= pend['ts'] - 5000]
        x = min(meus, key=lambda x: x['scheduled_timestamp']) if meus else None
        if x and x['status'] in ('FILE_GENERATED', 'RECORD_LIMIT_EXCEEDED') and x.get('file_path'):
            b = urllib.request.urlopen(urllib.request.Request(DOWNLOAD.format(loja=loja, arq=x['file_path']),
                                                              headers=_cab(st, {'cookie', 'user-agent', 'accept-language'})), timeout=60).read()
            tab = _xlsx_linhas(b)
            # 30/11 Julio: "coloca other também" (venda sem tag identificada entra na Amazon, separada da tag dos grupos)
            ped['dias'][pend['dia']] = {**(_linha_grupo(tab) or {'ganhos': 0, 'pedidos': 0}),
                                        'other': _linha_grupo(tab, 'other') or {'ganhos': 0, 'pedidos': 0},
                                        'total': _total_tabela(tab),
                                        'lido': datetime.now(BRT).strftime('%Y-%m-%d %H:%M')}
            ped['pendente'] = None
        elif x and x['status'] == 'NO_DATA':
            ped['dias'][pend['dia']] = {'ganhos': 0, 'pedidos': 0, 'total': {'ganhos': 0, 'pedidos': 0}, 'lido': datetime.now(BRT).strftime('%Y-%m-%d %H:%M')}
            ped['pendente'] = None
        elif x and x['status'] in ('FAILED', 'IN_AMBIGUOUS_STATE') or time.time() * 1000 - pend['ts'] > 3 * 3600 * 1000:
            ped['pendente'] = None  # tenta de novo depois
        else:
            gravar(PEDIDOS, ped)
            return 'aguardando a Amazon gerar o relatório de ' + pend['dia']
    if not ped.get('pendente'):
        hoje = datetime.now(BRT).date()
        recentes = [str(hoje - timedelta(days=i)) for i in (1, 2)]
        # 01/12 Julio: "teve venda na Amazon e a dash não avisou". Hoje também entra (a cada 1 h) para o aviso no celular.
        antigos = [str(hoje - timedelta(days=i)) for i in range(3, DIAS + 1) if str(hoje - timedelta(days=i)) >= ANCORA]
        def velho(d, horas):
            x = ped['dias'].get(d)
            return not x or 'total' not in x or (datetime.now(BRT) - datetime.strptime(x['lido'], '%Y-%m-%d %H:%M').replace(tzinfo=BRT)).total_seconds() > horas * 3600
        # ontem/anteontem a cada 6 h; 3 a 14 dias a cada 2 dias (pedido enviado vira ganho); mais antigos uma vez
        prox = (str(hoje) if velho(str(hoje), 0.5) else None) or next((d for d in recentes if velho(d, 6)), None) or \
            next((d for d in antigos[:12] if velho(d, 48)), None) or next((d for d in antigos if 'total' not in (ped['dias'].get(d) or {})), None)
        if prox:
            _pedir_relatorio(exp, prox)
            ped['pendente'] = {'dia': prox, 'ts': int(time.time() * 1000)}
    gravar(PEDIDOS, ped)
    # grava no comissoes.json (uma linha por dia com ganho; o ROI soma por data)
    # cada entrada de ped['dias'] é o ACUMULADO de ANCORA até o dia; o dia = diferença para o último acumulado visível
    linhas = []
    # 01/12: a 2ª série é o resto da conta (total de todas as tags menos a dos grupos): site conferidos-20, Other e afins.
    # Fica com tag 'Other' para a API/dash separarem da tag dos grupos.
    def _resto(x0):
        t = x0.get('total')
        if not t:
            return None
        return {k: float(t.get(k) or 0) - float(x0.get(k) or 0) for k in ('ganhos', 'enviados', 'pedidos', 'receita_enviada', 'receita_pedida')}
    for serie, rotulo, tagv in (('grupo', 'Amazon (tag conferidosgrupo-20)', f'{TAG}-20'), ('other', 'Amazon (site conferidos-20, Other e outras tags)', 'Other')):
        ant = {'ganhos': 0.0, 'enviados': 0, 'pedidos': 0, 'receita_enviada': 0.0, 'receita_pedida': 0.0}
        for d, x0 in sorted(ped['dias'].items()):
            x = x0 if serie == 'grupo' else _resto(x0)
            if not x or x.get('ganhos') is None:
                continue  # a Amazon escondeu ("-") ou dia lido antes do Other: fica para o próximo acumulado visível
            dif = {k: float(x.get(k) or 0) - float(ant[k] or 0) for k in ant}
            ant = {k: x.get(k) or 0 for k in ant}
            if abs(dif['ganhos']) < 0.005 and not dif['pedidos']:
                continue
            linhas.append({'fonte': 'amazon', 'data': d, 'produto': rotulo, 'chave': '',
                           'vendas': int(dif['enviados']), 'comissao': round(dif['ganhos'], 2), 'cliques': 0, 'tipo': 'DIRECT',
                           'status': 'enviado', 'categoria': '', 'foto': '', 'loja': 'Amazon', 'valor': round(dif['receita_enviada'], 2),
                           'pedidos': int(dif['pedidos']), 'receita_pedida': round(dif['receita_pedida'], 2), 'tag': tagv})
    c = ler(f'{MEU}/comissoes.json', {'linhas': [], 'importado': {}})
    c['linhas'] = [l for l in c.get('linhas', []) if l.get('fonte') != 'amazon'] + linhas
    dias_ok = sorted(ped['dias'])
    c.setdefault('importado', {})['amazon'] = {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'linhas': len(linhas),
                                               'de': dias_ok[0] if dias_ok else '', 'ate': dias_ok[-1] if dias_ok else '',
                                               'via': 'relatório Tracking-Id da Central de Associados'}
    gravar(f'{MEU}/comissoes.json', c)
    tot = sum(l['comissao'] for l in linhas)
    try:
        import atualizacao
        ult = sorted(ped['dias'])[-1] if ped['dias'] else None
        x = ped['dias'].get(ult) or {}
        # só o acumulado mais recente diz se a Amazon publicou número novo
        atualizacao.registrar('amazon', [ult, x.get('ganhos'), x.get('pedidos'), (x.get('total') or {}).get('ganhos')], 10)
    except Exception:  # noqa: BLE001
        pass
    status(True, f'{len(dias_ok)} de {DIAS} dias lidos · R$ {tot:.2f} na Amazon (todas as tags)' + (f' · gerando {ped["pendente"]["dia"]}' if ped.get('pendente') else ''))
    return f'{len(dias_ok)} dias, R$ {tot:.2f}'


if __name__ == '__main__':
    if os.path.exists(f'{MEU}/sessoes/amazon_export.json') and os.path.exists(f'{MEU}/sessoes/amazon_status.json'):
        try:
            print(rodada_download())
        except urllib.error.HTTPError as e:
            status(False, f'a Amazon recusou (HTTP {e.code}): reconecte as chamadas export e status em Conexões')
            raise SystemExit(1)
    else:
        main()
