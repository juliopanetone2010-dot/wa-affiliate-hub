#!/usr/bin/env python3
"""API do painel (somente leitura sobre /root/waha).

Lê os arquivos que os robôs já gravam e devolve JSON agregado para a dashboard na Vercel.
Não escreve nada em /root/waha. As únicas gravações vão para /root/painel-dash
(comissões importadas, gastos manuais, favoritos e pedidos de ação vindos da dash).

Roda em 127.0.0.1:8787 (systemd: painel-api.service). Fica exposta só pelo proxy PHP
https://grupo.conferidos.com/painel-api/ e exige o token de /root/painel-dash/.env.
"""
import collections
import hmac
import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

WAHA = '/root/waha'
DADOS = '/home/conferidos.com/dados'
MEU = '/root/painel-dash'
BRT = timezone(timedelta(hours=-3))
PORTA = int(os.environ.get('PAINEL_PORTA', '8787'))


def ler_env(caminho):
    out = {}
    try:
        for linha in open(caminho, encoding='utf-8'):
            linha = linha.strip()
            if '=' in linha and not linha.startswith('#'):
                k, v = linha.split('=', 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return out


TOKEN = ler_env(os.path.join(MEU, '.env')).get('PAINEL_API_TOKEN', '')


def agora():
    return time.time()


def brt_para_ts(s):
    """'2026-11-30 10:06:09' ou '2026-11-30 10:06' (hora de Brasília) -> epoch."""
    if not s:
        return 0
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
        try:
            return datetime.strptime(s[:19], fmt).replace(tzinfo=BRT).timestamp()
        except ValueError:
            continue
    return 0


def ts_brt(ts):
    return datetime.fromtimestamp(ts, BRT).strftime('%Y-%m-%d %H:%M')


def inicio_do_dia_brt(ts=None):
    d = datetime.fromtimestamp(ts or agora(), BRT)
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', (s or '').lower()) if unicodedata.category(c) != 'Mn')


# ---------------------------------------------------------------- leitura incremental de JSONL
class Jsonl:
    """Lê só o que foi acrescentado desde a última vez. Mantém os registros das últimas `janela_dias`."""

    def __init__(self, caminho, conv, janela_dias=None):
        self.caminho, self.conv, self.janela = caminho, conv, janela_dias
        self.pos, self.ino, self.itens = 0, None, []
        self.trava = threading.Lock()

    def ler(self):
        with self.trava:
            try:
                st = os.stat(self.caminho)
            except FileNotFoundError:
                return []
            if st.st_ino != self.ino or st.st_size < self.pos:
                self.pos, self.ino, self.itens = 0, st.st_ino, []
            if st.st_size > self.pos:
                with open(self.caminho, 'rb') as f:
                    f.seek(self.pos)
                    bloco = f.read()
                fim = bloco.rfind(b'\n') + 1
                self.pos += fim
                for linha in bloco[:fim].splitlines():
                    if not linha.strip():
                        continue
                    try:
                        r = self.conv(json.loads(linha))
                    except Exception:
                        continue
                    if r is not None:
                        self.itens.append(r)
                if self.janela:
                    corte = agora() - self.janela * 86400
                    if self.itens and self.itens[0].get('ts', 0) < corte:
                        self.itens = [x for x in self.itens if x.get('ts', 0) >= corte]
            return self.itens


def ler_json(caminho, padrao=None):
    try:
        with open(caminho, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return padrao


def gravar_json(caminho, dados):
    os.makedirs(MEU, exist_ok=True)
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)


# ---------------------------------------------------------------- grupos e nichos
def grupos_nossos():
    """[{id, nome, funil, numero, link}] de todos os grupos-ids*.json."""
    out = []
    for nome in sorted(os.listdir(WAHA)):
        if nome.startswith('grupos-ids') and nome.endswith('.json'):
            for g in ler_json(os.path.join(WAHA, nome), []) or []:
                if g.get('id'):
                    out.append({'id': g['id'], 'nome': g.get('nome', ''), 'funil': g.get('funil', ''),
                                'numero': g.get('numero'), 'link': g.get('link', '')})
    return out


def nome_grupo(gid, cache={}):
    if not cache or agora() - cache.get('_t', 0) > 300:
        cache.clear()
        cache.update({g['id']: g['nome'] for g in grupos_nossos()})
        cache['_t'] = agora()
    return cache.get(gid, gid)


NICHOS = [
    ('ar-condicionado', ['ar condicionado', 'ar-condicionado', 'split', 'inverter btu', 'btus']),
    ('climatizacao', ['ventilador', 'circulador', 'climatizador', 'umidificador']),
    ('air fryer', ['air fryer', 'fritadeira']),
    ('tv e som', ['smart tv', 'televis', ' tv ', 'soundbar', 'caixa de som', 'fone']),
    ('geladeira e freezer', ['geladeira', 'refrigerador', 'freezer', 'frigobar']),
    ('lavanderia', ['lavadora', 'lava e seca', 'maquina de lavar', 'tanquinho', 'ferro de passar', 'ferro a vapor', 'sabao', 'lava roupas', 'amaciante']),
    ('cozinha', ['panela', 'frigideira', 'micro-ondas', 'microondas', 'cafeteira', 'liquidificador', 'batedeira', 'mixer', 'forno', 'cooktop', 'fogao', 'faca', 'talher', 'pote', 'garrafa', 'chaleira', 'sanduicheira', 'processador', 'jarra', 'escorredor', 'assadeira', 'purificador', 'bebedouro']),
    ('limpeza', ['aspirador', 'robo aspirador', 'mop', 'vassoura', 'detergente', 'desinfetante', 'limpa', 'lixeira', 'pano', 'esponja']),
    ('casa e decoracao', ['organizador', 'toalha', 'lencol', 'edredom', 'travesseiro', 'cortina', 'tapete', 'colchao', 'cama', 'luminaria', 'decor', 'cabide', 'prateleira', 'sofa', 'cadeira', 'mesa']),
    ('ferramentas', ['furadeira', 'parafusadeira', 'ferramenta', 'chave de', 'serra', 'trena', 'lavadora de alta', 'compressor', 'wap']),
    ('celular e info', ['smartphone', 'celular', 'iphone', 'galaxy', 'notebook', 'tablet', 'monitor', 'mouse', 'teclado', 'ssd', 'carregador', 'smartwatch', 'fone bluetooth']),
    ('games', ['ps5', 'playstation', 'xbox', 'nintendo', 'controle dualsense']),
    ('fitness', ['whey', 'creatina', 'pre treino', 'pre-treino', 'proteina', 'barra de proteina', 'pasta de amendoim', 'bcaa', 'glutamina', 'multivitaminico', 'coqueteleira', 'halter', 'anilha', 'kettlebell', 'legging', 'dry fit', 'top fitness', 'academia', 'tenis de corrida', 'bicicleta', 'esteira', 'corda de pular', 'elastico']),
    ('beleza e perfume', ['perfume', 'colonia', 'maquiagem', 'batom', 'secador', 'chapinha', 'prancha', 'barbeador', 'creme', 'hidratante']),
    ('moda', ['tenis', 'camiseta', 'camisa', 'cueca', 'calca', 'bermuda', 'vestido', 'sandalia', 'chinelo', 'bolsa', 'mochila', 'relogio', 'meia', 'jaqueta', 'moletom']),
    ('bebe e pet', ['bebe', 'infantil', 'brinquedo', 'carrinho', 'pet', 'cachorro', 'gato']),
]


def nicho_de(nome):
    n = ' ' + sem_acento(nome) + ' '
    for nicho, chaves in NICHOS:
        for c in chaves:
            if c in n:
                return nicho
    return 'outros'


def chave_produto(r):
    """Identidade do produto entre fontes: MLB/ASIN quando houver, senão nome normalizado."""
    for k in ('mlb', 'pid', 'asin'):
        v = r.get(k)
        if v:
            return str(v).upper()
    url = r.get('url_produto') or r.get('url') or ''
    m = re.search(r'MLB-?(\d{6,})', url) or re.search(r'/dp/([A-Z0-9]{10})', url)
    if m:
        return ('MLB' + m.group(1)) if 'MLB' in m.group(0) else m.group(1)
    palavras = re.findall(r'[a-z0-9]+', sem_acento(r.get('nome', '')))
    return ' '.join(palavras[:6])


# ---------------------------------------------------------------- fontes
def conv_post(funil):
    def f(x):
        ts = brt_para_ts(x.get('data_brt'))
        cupom = x.get('cupom')
        if isinstance(cupom, dict):
            cupom = cupom.get('valor') or cupom.get('tipo')
        envios = x.get('envios') or []
        grupos = sorted({e.get('grupo') for e in envios if e.get('grupo')}) or x.get('grupos') or []
        if isinstance(grupos, int):
            grupos = []
        r = {
            'ts': ts, 'data': (x.get('data_brt') or '')[:16], 'funil': funil,
            'loja': x.get('loja', ''), 'fonte': x.get('fonte') or ('manual' if x.get('manual') else 'robô'),
            'espelho': x.get('espelho') or '', 'termo': x.get('termo') or '', 'categoria': x.get('categoria') or '',
            'nome': x.get('nome') or (x.get('texto') or '').split('\n')[0][:90],
            'por': x.get('por'), 'de': x.get('de'), 'desconto': x.get('desconto_pct'), 'pix': x.get('pix'),
            'cupom': cupom or '', 'foto': x.get('foto') or '', 'link': x.get('link') or '',
            'url': x.get('url_produto') or '', 'afiliado': x.get('afiliado'), 'grupos': grupos,
            'asin': x.get('asin'), 'pid': x.get('pid'),
        }
        r['chave'] = chave_produto(r)
        r['nicho'] = nicho_de(r['nome'])
        return r
    return f


def conv_espelho(funil):
    def f(x):
        ts = brt_para_ts(x.get('quando_brt'))
        motivo = x.get('motivo', '')
        dom = (x.get('dominio') or '').lower()
        if not motivo and x.get('situacao') == 'ignorado':
            if dom and not any(k in dom for k in ('mercadoli', 'amazon', 'amzn', 'meli.', 'mlb.')):
                motivo = f"link da {dom.replace('www.', '').split('.')[0].capitalize()}: loja sem afiliado nosso"
            elif not x.get('nome'):
                motivo = 'mensagem sem produto/preço'
            else:
                motivo = 'fora dos nichos do funil'
        r = {'ts': ts, 'data': x.get('quando_brt', ''), 'funil': funil, 'grupo': x.get('grupo', ''),
             'loja': x.get('loja') or x.get('dominio') or '', 'nome': x.get('nome', ''), 'por': x.get('por'),
             'de': x.get('de'), 'cupom': x.get('cupom', ''), 'mlb': x.get('mlb'), 'asin': x.get('asin'),
             'situacao': x.get('situacao', ''), 'motivo': motivo, 'dominio': x.get('dominio', ''),
             'msg': x.get('msg') if x.get('tem_foto') else None}
        r['chave'] = chave_produto(r)
        r['nicho'] = nicho_de(r['nome'])
        return r
    return f


def conv_membros(x):
    return {'ts': x.get('t', 0), 'grupo': x.get('grupo'), 'antes': x.get('antes', 0), 'agora': x.get('agora', 0)}


def conv_entrada(x):
    return {'ts': x.get('t', 0), 'grupo': x.get('grupo'), 'nome_grupo': x.get('nome_grupo', ''),
            'funil': x.get('funil', ''), 'clique': x.get('ligado_a_clique'), 'campanha': x.get('utm_campaign') or '',
            'anuncio': x.get('utm_content') or '', 'adset': x.get('utm_term') or '', 'lp': x.get('lp') or ''}


POSTS = [Jsonl(f'{WAHA}/ofertas-postadas.jsonl', conv_post('casa')),
         Jsonl(f'{WAHA}/ofertas-postadas-acai.jsonl', conv_post('mercado')),
         Jsonl(f'{WAHA}/ofertas-postadas-perfume.jsonl', conv_post('perfume'))]
ESPELHO = [Jsonl(f'{WAHA}/espelho-ofertas.jsonl', conv_espelho('casa'), janela_dias=10),
           Jsonl(f'{WAHA}/espelho-ofertas-acai.jsonl', conv_espelho('mercado'), janela_dias=10),
           Jsonl(f'{WAHA}/espelho-ofertas-perfume.jsonl', conv_espelho('perfume'), janela_dias=10)]
MEMBROS = Jsonl(f'{WAHA}/membros.jsonl', conv_membros)
ENTRADAS = Jsonl(f'{WAHA}/entradas-por-anuncio.jsonl', conv_entrada)


def todos_posts():
    out = []
    for j in POSTS:
        out.extend(j.ler())
    return out


def todo_espelho():
    out = []
    for j in ESPELHO:
        out.extend(j.ler())
    return out


# ---------------------------------------------------------------- dados da dash (gravados aqui)
def comissoes():
    return ler_json(f'{MEU}/comissoes.json', {'linhas': [], 'importado': {}})


def gastos_manuais():
    return ler_json(f'{MEU}/gastos.json', {'dias': {}})


def favoritos():
    return ler_json(f'{MEU}/favoritos.json', {'itens': {}})


def acoes():
    out = []
    try:
        for linha in open(f'{MEU}/acoes.jsonl', encoding='utf-8'):
            try:
                out.append(json.loads(linha))
            except Exception:
                pass
    except FileNotFoundError:
        pass
    # estado gravado pelo painel_executor.py (um arquivo por funil)
    estados = {}
    for nome in sorted(os.listdir(MEU)) if os.path.isdir(MEU) else []:
        if nome.startswith('acoes-estado') and nome.endswith('.json'):
            for aid, st in (ler_json(os.path.join(MEU, nome), {}) or {}).items():
                estados.setdefault(aid, []).append(st)
    canc = ler_json(f'{MEU}/acoes-canceladas.json', {}) or {}
    for a in out:
        sts = estados.get(a['id'])
        if sts:
            sts.sort(key=lambda s: s.get('quando', ''))
            a['status'] = sts[-1]['status']
            a['detalhe'] = ' · '.join(s['detalhe'] for s in sts if s.get('detalhe'))
            a['feito_em'] = sts[-1].get('quando')
        if a['id'] in canc and a.get('status', 'pendente') in ('pendente', 'na fila', 'cancelado'):
            a['status'] = 'cancelado'
        a['itens_cancelados'] = [k.split(':', 1)[1] for k in canc if k.startswith(a['id'] + ':')]
    return out


def prioridade():
    """Fila do painel com a previsão de saída: o executor solta 1 item quando passa o intervalo do espelho desde o
    último post do funil, dentro da janela de horário. Previsão = próximo horário livre + intervalo × posição."""
    out = []
    posts = todos_posts()
    for nome, funil, cfg_arq in (('prioridade.json', 'casa', 'robo-config.json'), ('prioridade-acai.json', 'mercado', 'robo-config-acai.json')):
        c = ler_json(f'{WAHA}/{cfg_arq}', {}) or {}
        passo = max(1.0, float(c.get('ESPELHO_INTERVALO_MIN') or 3)) * 60
        ult = max((p['ts'] for p in posts if p['funil'] == funil), default=0)
        prox = max(agora() + 60, ult + passo)  # o executor roda a cada minuto
        ini_h, fim_h = c.get('INICIO', '08:00'), c.get('FIM', '23:00')
        canc = ler_json(f'{MEU}/acoes-canceladas.json', {}) or {}
        itens = [i for i in (ler_json(os.path.join(MEU, nome), {}) or {}).get('itens', [])
                 if i.get('aid') not in canc and f"{i.get('aid')}:{i.get('chave')}" not in canc]
        for k, i in enumerate(itens):
            t = prox + k * passo
            hm = datetime.fromtimestamp(t, BRT).strftime('%H:%M')
            out.append({'nome': i.get('nome'), 'tipo': i.get('tipo'), 'funil': funil, 'desde': ts_brt(i.get('ts', 0)),
                        'aid': i.get('aid'), 'chave': i.get('chave'),
                        'previsao': ts_brt(t), 'fora_janela': not (ini_h <= hm < fim_h), 'posicao': k + 1})
    return out


def ritmo():
    return ler_json(os.path.join(MEU, 'ritmo.json'), {}) or {}


# ---------------------------------------------------------------- agregações
def serie_membros(dias=7):
    corte = agora() - dias * 86400
    por = collections.defaultdict(list)
    for m in MEMBROS.ler():
        if m['ts'] >= corte:
            por[m['grupo']].append([int(m['ts']), m['agora']])
    return {g: v for g, v in por.items()}


def fluxo_grupos(desde, ate=None):
    """Entradas e saídas por grupo a partir das variações de membros.jsonl."""
    ate = ate or agora() + 1
    out = collections.defaultdict(lambda: {'entradas': 0, 'saidas': 0})
    for m in MEMBROS.ler():
        if desde <= m['ts'] < ate:
            d = m['agora'] - m['antes']
            if d > 0:
                out[m['grupo']]['entradas'] += d
            elif d < 0:
                out[m['grupo']]['saidas'] += -d
    return out


PERIODOS = {'hoje': 'hoje', 'ontem': 'ontem', '7d': 'últimos 7 dias', '30d': 'últimos 30 dias',
            'mes': 'este mês', 'mes_passado': 'mês passado'}


def _inicio_mes(d, voltar=0):
    """Primeiro dia do mês de d (voltar=1: do mês anterior)."""
    y, m = d.year, d.month - voltar
    while m < 1:
        y, m = y - 1, m + 12
    return d.replace(year=y, month=m, day=1)


def janela(periodo, t):
    """(início, fim, início da comparação, fim da comparação) do período escolhido na dash."""
    hoje = inicio_do_dia_brt(t)
    if periodo == 'ontem':
        return hoje - 86400, hoje, hoje - 2 * 86400, hoje - 86400
    if periodo in ('7d', '30d'):
        n = 7 if periodo == '7d' else 30
        ini = hoje - (n - 1) * 86400  # mesmos dias do calendário que ROI e Anúncios
        return ini, t + 1, ini - n * 86400, t - n * 86400
    if periodo in ('mes', 'mes_passado'):
        # 10/12 Julio: "coloca opção na dash de ver no mês". Este mês x os mesmos dias do mês passado.
        d = datetime.fromtimestamp(hoje, BRT).date()
        if periodo == 'mes':
            i = _inicio_mes(d)
            ci = _inicio_mes(d, 1)
            ini = datetime(i.year, i.month, 1, tzinfo=BRT).timestamp()
            cini = datetime(ci.year, ci.month, 1, tzinfo=BRT).timestamp()
            return ini, t + 1, cini, min(cini + (t - ini), ini)
        i, ci = _inicio_mes(d, 1), _inicio_mes(d, 2)
        ini = datetime(i.year, i.month, 1, tzinfo=BRT).timestamp()
        fim = datetime(d.year, d.month, 1, tzinfo=BRT).timestamp()
        cini = datetime(ci.year, ci.month, 1, tzinfo=BRT).timestamp()
        return ini, fim, cini, ini
    return hoje, t + 1, hoje - 86400, t - 86400  # hoje x ontem até a mesma hora


def resumo(q=None):
    t = agora()
    periodo = (q or {}).get('periodo') if (q or {}).get('periodo') in PERIODOS else 'hoje'
    ini, fim, cini, cfim = janela(periodo, t)
    hoje = inicio_do_dia_brt(t)
    ontem = hoje - 86400
    gsel = (q or {}).get('grupo') or ''
    posts = [p for p in todos_posts() if not gsel or gsel in p['grupos']]
    esp = todo_espelho()
    membros_atual = ler_json(f'{WAHA}/membros-por-grupo.json', {}) or {}
    grupos = grupos_nossos()
    fl_hoje, fl_ontem, fl_7d = fluxo_grupos(ini, fim), fluxo_grupos(ontem, hoje), fluxo_grupos(t - 7 * 86400)
    entradas = ENTRADAS.ler()
    ent_anuncio_hoje = collections.Counter(e['grupo'] for e in entradas if ini <= e['ts'] < fim and (not gsel or e['grupo'] == gsel))

    lista = []
    vistos = set()
    for g in grupos:
        gid = g['id']
        if gid in vistos:
            continue
        vistos.add(gid)
        atual = (membros_atual.get(gid) or {}).get('n')
        if atual is None and not fl_7d.get(gid):
            continue  # grupo antigo sem leitura recente
        h, o, s = fl_hoje.get(gid, {}), fl_ontem.get(gid, {}), fl_7d.get(gid, {})
        ph = sum(1 for p in posts if ini <= p['ts'] < fim and gid in p['grupos'])
        lista.append({
            'id': gid, 'nome': g['nome'], 'funil': g['funil'], 'membros': atual,
            'entradas_hoje': h.get('entradas', 0), 'saidas_hoje': h.get('saidas', 0),
            'entradas_ontem': o.get('entradas', 0), 'saidas_ontem': o.get('saidas', 0),
            'entradas_7d': s.get('entradas', 0), 'saidas_7d': s.get('saidas', 0),
            'evasao_7d_pct': round(100 * s.get('saidas', 0) / s['entradas'], 1) if s.get('entradas') else None,
            'entradas_anuncio_hoje': ent_anuncio_hoje.get(gid, 0), 'posts_hoje': ph,
        })

    # posts por hora (últimas 24 h), por funil
    horas = collections.OrderedDict()
    base = int(t // 3600) * 3600
    for i in range(23, -1, -1):
        horas[base - i * 3600] = {'casa': 0, 'mercado': 0, 'perfume': 0}
    for p in posts:
        hb = int(p['ts'] // 3600) * 3600
        if hb in horas:
            horas[hb][p['funil']] = horas[hb].get(p['funil'], 0) + 1
    serie_horas = [{'hora': datetime.fromtimestamp(h, BRT).strftime('%H:00'), **v} for h, v in horas.items()]

    # posts por dia (14 dias)
    dias = collections.OrderedDict()
    for i in range(13, -1, -1):
        dias[datetime.fromtimestamp(hoje - i * 86400, BRT).strftime('%Y-%m-%d')] = 0
    for p in posts:
        d = (p['data'] or '')[:10]
        if d in dias:
            dias[d] += 1

    esp_hoje = collections.Counter(e['situacao'] for e in esp if ini <= e['ts'] < fim)
    ult = {}
    for p in posts:
        if p['ts'] > ult.get(p['funil'], 0):
            ult[p['funil']] = p['ts']
    todos_grupos = [{'id': x['id'], 'nome': x['nome'], 'funil': x['funil']} for x in lista]
    if gsel:
        lista = [x for x in lista if x['id'] == gsel]
    total = sum((x['membros'] or 0) for x in lista)
    fl_ont_ate = fluxo_grupos(cini, cfim)
    ids = {x['id'] for x in lista}
    return {
        'periodo': periodo, 'periodo_nome': PERIODOS[periodo],
        'ontem_ate_agora': {
            'posts': sum(1 for p in posts if cini <= p['ts'] < cfim),
            'entradas': sum(v['entradas'] for g, v in fl_ont_ate.items() if g in ids),
            'saidas': sum(v['saidas'] for g, v in fl_ont_ate.items() if g in ids),
        },
        'agora': ts_brt(t),
        'membros_total': total, 'membros_unicos': None if gsel else membros_unicos(),
        'grupo_sel': gsel, 'todos_grupos': todos_grupos,
        'posts_hoje': sum(1 for p in posts if ini <= p['ts'] < fim),
        'posts_ontem': sum(1 for p in posts if ontem <= p['ts'] < hoje),
        'posts_ultima_hora': sum(1 for p in posts if p['ts'] >= t - 3600),
        'ultimo_post': {k: ts_brt(v) for k, v in ult.items()},
        'entradas_hoje': sum(x['entradas_hoje'] for x in lista),
        'saidas_hoje': sum(x['saidas_hoje'] for x in lista),
        'entradas_ontem': sum(x['entradas_ontem'] for x in lista),
        'saidas_ontem': sum(x['saidas_ontem'] for x in lista),
        'entradas_anuncio_hoje': sum(ent_anuncio_hoje.values()),
        'grupos': lista,
        'posts_por_hora': serie_horas,
        'posts_por_dia': [{'dia': k[5:], 'posts': v} for k, v in dias.items()],
        'espelho_hoje': dict(esp_hoje),
        'concorrentes_lidos_hoje': sum(esp_hoje.values()),
    }


def lista_posts(q):
    posts = todos_posts()
    funil = q.get('funil')
    busca = sem_acento(q.get('q', ''))
    loja = q.get('loja')
    nicho = q.get('nicho')
    lim = min(int(q.get('limite', 120)), 500)
    fav = favoritos()['itens']
    out = []
    for p in sorted(posts, key=lambda x: x['ts'], reverse=True):
        if funil and p['funil'] != funil:
            continue
        if loja and loja.lower() not in p['loja'].lower():
            continue
        if nicho and p['nicho'] != nicho:
            continue
        if busca and busca not in sem_acento(p['nome']):
            continue
        r = dict(p)
        r['grupos_nomes'] = [nome_grupo(g) for g in p['grupos']]
        r['favorito'] = p['chave'] in fav
        out.append(r)
        if len(out) >= lim:
            break
    return {'itens': out, 'total': len(posts)}


def fila():
    out = []
    for arq, funil in (('espelho-postar.json', 'casa'), ('espelho-postar-acai.json', 'mercado'),
                       ('espelho-postar-perfume.json', 'perfume')):
        d = ler_json(f'{WAHA}/{arq}', {}) or {}
        cfgf = ler_json(f'{WAHA}/{arq.replace("espelho-postar", "robo-config")}', {}) or {}
        for i in d.get('itens', []):
            validade = float(cfgf.get('ESPELHO_VALIDADE_CUPOM_MIN' if i.get('cupom') else 'ESPELHO_VALIDADE_MIN') or 60) * 60
            resta = (i.get('ts', 0) + validade) - agora()
            if resta <= 0:
                continue  # venceu: o espelho não posta mais
            dr = i.get('direto') or {}
            r = {'funil': funil, 'loja': i.get('loja'), 'nome': i.get('nome') or dr.get('nome'),
                 'por': i.get('por') or dr.get('por'), 'por_post': i.get('por_post'), 'de': i.get('de') or dr.get('de'),
                 'cupom': i.get('cupom'), 'grupo_origem': i.get('grupo'), 'termo': i.get('termo'),
                 'url': i.get('url'), 'foto': dr.get('foto', ''), 'pid': i.get('pid'), 'asin': i.get('asin'),
                 'desde': ts_brt(i.get('ts', 0)) if i.get('ts') else '', 'ts': i.get('ts', 0), 'vence_min': int(resta // 60)}
            r['chave'] = chave_produto(r)
            r['nicho'] = nicho_de(r['nome'] or '')
            out.append(r)
    # 30/11 Julio: "na fila e ações coloca que horas vai sair os próximos". Mesma ordem do espelho (_postar_pendente):
    # termos do topo (ar), grupos prioritários, o mais novo. Antes deles sai a fila do painel. Um por intervalo.
    prio_painel = collections.Counter(p['funil'] for p in prioridade())
    recentes = {p['link'] for p in todos_posts() if p['ts'] > agora() - 86400} | {p.get('url') for p in todos_posts() if p['ts'] > agora() - 86400}
    for funil, cfg_arq in (('casa', 'robo-config.json'), ('mercado', 'robo-config-acai.json'), ('perfume', 'robo-config-perfume.json')):
        c = ler_json(f'{WAHA}/{cfg_arq}', {}) or {}
        passo = max(1.0, float(c.get('ESPELHO_INTERVALO_MIN') or 3)) * 60
        topo, gprio = set(c.get('TOPO_TERMOS') or []), set(c.get('ESPELHO_PRIORIDADE_GRUPOS') or [])
        ult = max((p['ts'] for p in todos_posts() if p['funil'] == funil), default=0)
        prox = max(agora() + 60, ult + passo) + prio_painel.get(funil, 0) * passo
        ini_h, fim_h = c.get('INICIO', '08:00'), c.get('FIM', '23:00')
        meus = sorted([r for r in out if r['funil'] == funil and r['url'] not in recentes],
                      key=lambda r: (r.get('termo') not in topo, r.get('grupo_origem') not in gprio, -r['ts']))
        for k, r in enumerate(meus):
            t = prox + k * passo
            r['posicao'] = k + 1
            r['previsao'] = datetime.fromtimestamp(t, BRT).strftime('%H:%M')
            r['vence_antes'] = t > agora() + r['vence_min'] * 60
            r['fora_janela'] = not (ini_h <= r['previsao'] < fim_h)
    out.sort(key=lambda r: (r['funil'], r.get('posicao') or 9999))
    pb = ler_json(f'{WAHA}/promobit-fila.json', [])
    return {'espelho': out, 'promobit': pb if isinstance(pb, list) else pb.get('itens', [])}


def concorrentes(q):
    horas = float(q.get('horas', 24))
    funil = q.get('funil')
    corte = agora() - horas * 3600
    esp = [e for e in todo_espelho() if e['ts'] >= corte and (not funil or e['funil'] == funil)]
    por = collections.defaultdict(lambda: {'msgs': 0, 'situacoes': collections.Counter(), 'nichos': collections.Counter(),
                                           'lojas': collections.Counter(), 'ultimas': [], 'ultima': 0, 'funis': set()})
    for e in esp:
        g = por[e['grupo']]
        g['msgs'] += 1
        g['funis'].add(e['funil'])
        g['situacoes'][e['situacao']] += 1
        if e['nome']:
            g['nichos'][e['nicho']] += 1
        g['lojas'][(e['loja'] or e['dominio'] or '?')[:24]] += 1
        g['ultima'] = max(g['ultima'], e['ts'])
        g['ultimas'].append(e)
    grupos = []
    for nome, g in por.items():
        ult = sorted(g['ultimas'], key=lambda e: e['ts'], reverse=True)[:8]
        aproveitado = g['situacoes'].get('espelho', 0)
        grupos.append({
            'grupo': nome, 'funil': sorted(g['funis'])[0] if g['funis'] else '', 'funis': sorted(g['funis']), 'msgs': g['msgs'], 'por_hora': round(g['msgs'] / max(horas, 1), 1),
            'aproveitadas': aproveitado, 'aproveitamento_pct': round(100 * aproveitado / g['msgs'], 1) if g['msgs'] else 0,
            'nichos': g['nichos'].most_common(5), 'lojas': g['lojas'].most_common(4),
            'situacoes': dict(g['situacoes']), 'ultima': ts_brt(g['ultima']),
            'ultimas': [{'data': e['data'], 'nome': e['nome'], 'por': e['por'], 'de': e['de'], 'loja': e['loja'],
                         'situacao': e['situacao'], 'motivo': e['motivo'], 'nicho': e['nicho']} for e in ult],
        })
    # membros e chaves do espelho; grupos configurados que não postaram no período também aparecem
    cfg = espelho_cfg()
    memb = membros_concorrentes()
    vistos = {g['grupo'] for g in grupos}
    for nome, c in cfg.items():
        if nome not in vistos and (not funil or funil in c['funis']):
            grupos.append({'grupo': nome, 'funil': next(iter(c['funis'])), 'funis': sorted(c['funis']), 'msgs': 0, 'por_hora': 0,
                           'aproveitadas': 0, 'aproveitamento_pct': 0, 'nichos': [], 'lojas': [], 'situacoes': {},
                           'ultima': '—', 'ultimas': []})
    for g in grupos:
        c = cfg.get(g['grupo']) or {}
        g['id'] = c.get('id')
        g['membros'] = memb.get(c.get('id')) if c.get('id') else None
        g['canal'] = bool(c.get('id') and c['id'].endswith('@newsletter'))
        g['config'] = c.get('funis') or {}
    grupos.sort(key=lambda g: g['msgs'], reverse=True)
    nichos = collections.Counter(e['nicho'] for e in esp if e['nome'])
    return {'horas': horas, 'grupos': grupos, 'nichos': nichos.most_common(),
            'total': len(esp)}


_MEMB = {'t': 0, 'dados': {}}


def membros_concorrentes():
    """{id do grupo: membros} pelas sessões do WAHA (lista de participantes). Cache de 15 min."""
    if agora() - _MEMB['t'] < 900:
        return _MEMB['dados']
    out = {}
    for sess in ('conferidos2', 'conferidos'):
        try:
            for g in waha('GET', f'/api/{sess}/groups?limit=500') or []:
                jid = g.get('JID') or g.get('id')
                n = len(g.get('Participants') or []) or int(g.get('ParticipantCount') or 0)
                if jid and n and n > out.get(jid, 0):
                    out[jid] = n
        except Exception:
            continue
    _MEMB.update({'t': agora(), 'dados': out})
    return out


_UNI = {'t': 0, 'n': None}


def membros_unicos():
    """Pessoas diferentes somando os nossos grupos, sem contar admins (os nossos números). Cache de 10 min."""
    if agora() - _UNI['t'] < 600:
        return _UNI['n']
    ids = {g['id'] for g in grupos_nossos()}
    pessoas, admins = set(), set()
    for sess in ('conferidos2', 'conferidos'):
        try:
            for g in waha('GET', f'/api/{sess}/groups?limit=500') or []:
                if (g.get('JID') or '') in ids:
                    for pp in g.get('Participants') or []:
                        j = pp.get('LID') or pp.get('JID')
                        (admins if pp.get('IsAdmin') or pp.get('IsSuperAdmin') else pessoas).add(j)
        except Exception:
            continue
    _UNI.update({'t': agora(), 'n': len(pessoas - admins) if pessoas else None})
    return _UNI['n']


def espelho_cfg():
    """Grupos espelhados por funil com as chaves da dash: espelhar (postar), prioridade e passa tudo."""
    out = {}
    for arq, funil in (('robo-config.json', 'casa'), ('robo-config-acai.json', 'mercado')):
        c = ler_json(f'{WAHA}/{arq}', {}) or {}
        prio = set(c.get('ESPELHO_PRIORIDADE_GRUPOS') or [])
        tudo = set(c.get('ESPELHO_TUDO_GRUPOS') or [])
        for g in c.get('ESPELHO_GRUPOS') or []:
            if isinstance(g, dict) and g.get('nome'):
                out.setdefault(g['nome'], {'id': g.get('id'), 'funis': {}})['funis'][funil] = {
                    'espelhar': g.get('postar', True) is not False, 'prioridade': g['nome'] in prio, 'tudo': g['nome'] in tudo}
    return out


def em_alta(horas=6, minimo=2, funil=None):
    """Produtos que vários concorrentes postaram nas últimas horas (sinal de que vende)."""
    corte = agora() - horas * 3600
    por = {}
    for e in todo_espelho():
        if e['ts'] < corte or not e['nome'] or (funil and e['funil'] != funil):
            continue
        p = por.setdefault(e['chave'], {'chave': e['chave'], 'nome': e['nome'], 'grupos': set(), 'menor': None,
                                        'loja': e['loja'], 'nicho': e['nicho'], 'ultima': 0, 'mlb': e['mlb'],
                                        'asin': e['asin'], 'funil': e['funil'], 'situacoes': collections.Counter()})
        p['grupos'].add(e['grupo'])
        p['situacoes'][e['situacao']] += 1
        p['mlb'] = p['mlb'] or e['mlb']
        p['asin'] = p['asin'] or e['asin']
        if e['loja'] in ('Mercado Livre', 'Amazon'):
            p['loja'] = e['loja']
        if e.get('msg') and e['ts'] >= p.get('_ts_foto', 0):
            p['msg_foto'], p['_ts_foto'] = e['msg'], e['ts']
        if e['por'] and (p['menor'] is None or e['por'] < p['menor']):
            p['menor'] = e['por']
        p['ultima'] = max(p['ultima'], e['ts'])
    nossos = {}
    for p in todos_posts():
        nossos[p['chave']] = max(nossos.get(p['chave'], 0), p['ts'])
    out = []
    for p in por.values():
        if len(p['grupos']) < minimo:
            continue
        ult_nosso = nossos.get(p['chave'])
        out.append({**{k: v for k, v in p.items() if k not in ('grupos', 'situacoes', '_ts_foto')},
                    'n_grupos': len(p['grupos']), 'grupos': sorted(p['grupos'])[:8], 'ultima': ts_brt(p['ultima']),
                    'situacoes': dict(p['situacoes']),
                    'nosso_ultimo': ts_brt(ult_nosso) if ult_nosso else None,
                    'postamos_48h': bool(ult_nosso and ult_nosso > agora() - 48 * 3600)})
    out.sort(key=lambda p: (p['n_grupos'], p['ultima']), reverse=True)
    return out


def _comissao_por_chave(desde=None):
    c = comissoes()
    por_chave = collections.defaultdict(lambda: {'vendas': 0, 'comissao': 0.0, 'cliques': 0, 'nome': ''})
    for l in c.get('linhas', []):
        if desde and (l.get('data') or '') < desde:
            continue
        k = (l.get('chave') or '').upper() or ' '.join(re.findall(r'[a-z0-9]+', sem_acento(l.get('produto', ''))[:6]))
        x = por_chave[k]
        x['vendas'] += int(l.get('vendas') or 0)
        x['comissao'] += float(l.get('comissao') or 0)
        x['cliques'] += int(l.get('cliques') or 0)
        x['nome'] = x['nome'] or l.get('produto', '')
        x['loja'] = l.get('fonte', '')
    return por_chave


def ranking(q):
    """Cruza posts, concorrentes e comissões importadas. Score simples e explicável."""
    dias = float(q.get('dias', 7))
    corte = agora() - dias * 86400
    posts = [p for p in todos_posts() if p['ts'] >= corte]
    esp = [e for e in todo_espelho() if e['ts'] >= corte and e['nome']]
    com = _comissao_por_chave(datetime.fromtimestamp(corte, BRT).strftime('%Y-%m-%d'))

    n = collections.defaultdict(lambda: {'posts': 0, 'concorrentes': 0, 'grupos_conc': set(), 'comissao': 0.0,
                                         'vendas': 0, 'ultimo_nosso': 0})
    for p in posts:
        n[p['nicho']]['posts'] += 1
        n[p['nicho']]['ultimo_nosso'] = max(n[p['nicho']]['ultimo_nosso'], p['ts'])
    for e in esp:
        n[e['nicho']]['concorrentes'] += 1
        n[e['nicho']]['grupos_conc'].add(e['grupo'])
    for k, c in com.items():
        nn = nicho_de(c['nome'])
        n[nn]['comissao'] += c['comissao']
        n[nn]['vendas'] += c['vendas']
    tot_conc = sum(x['concorrentes'] for x in n.values()) or 1
    tot_posts = sum(x['posts'] for x in n.values()) or 1
    tot_com = sum(x['comissao'] for x in n.values())
    nichos = []
    for nome, x in n.items():
        share_conc = x['concorrentes'] / tot_conc
        share_nosso = x['posts'] / tot_posts
        com_por_post = x['comissao'] / x['posts'] if x['posts'] >= 5 else 0
        # demanda dos concorrentes acima do nosso peso = espaço para postar mais
        gap = share_conc - share_nosso
        score = 50 * share_conc + 30 * max(gap, 0) / max(share_conc, 0.01) * share_conc + (
            20 * (x['comissao'] / tot_com) if tot_com else 0)
        nichos.append({'nicho': nome, 'posts': x['posts'], 'concorrentes': x['concorrentes'],
                       'grupos_concorrentes': len(x['grupos_conc']), 'share_concorrentes_pct': round(100 * share_conc, 1),
                       'share_nosso_pct': round(100 * share_nosso, 1), 'comissao': round(x['comissao'], 2),
                       'vendas': x['vendas'], 'comissao_por_post': round(com_por_post, 2),
                       'ultimo_nosso': ts_brt(x['ultimo_nosso']) if x['ultimo_nosso'] else None,
                       'score': round(score * 100, 1)})
    nichos.sort(key=lambda x: x['score'], reverse=True)

    # produtos que já deram comissão
    prods = []
    posts_por_chave = collections.Counter(p['chave'] for p in posts)
    for k, c in com.items():
        prods.append({'chave': k, 'nome': c['nome'], 'vendas': c['vendas'], 'comissao': round(c['comissao'], 2),
                      'cliques': c['cliques'], 'loja': c.get('loja'), 'posts': posts_por_chave.get(k, 0),
                      'nicho': nicho_de(c['nome'])})
    prods.sort(key=lambda x: x['comissao'], reverse=True)

    # sugestões: em alta nos concorrentes, não postado por nós em 48 h; peso extra se o nicho já vende
    peso_nicho = {x['nicho']: x['score'] for x in nichos}
    sugestoes = []
    # 30/11 Julio: o que já mandei para a fila não pode aparecer de novo (senão eu mando repetido)
    pedidos = {i.get('chave') for i in prioridade()} | {i.get('chave') for i in fila().get('espelho', [])}
    for a in acoes()[-150:]:
        if a.get('status', 'pendente') in ('pendente', 'na fila') and agora() - int(a['id']) / 1000 < 6 * 3600:
            pedidos |= {i.get('chave') for i in a.get('itens', [])}
    pedidos.discard(None)
    for p in em_alta(horas=float(q.get('horas', 6)), minimo=2):
        if p['postamos_48h'] or p['chave'] in pedidos:
            continue
        # só o que dá para afiliar (ML e Amazon); Shopee e lojas avulsas ficam de fora
        if not (p.get('mlb') or p.get('asin') or any(k in (p.get('loja') or '').lower() for k in ('mercado', 'amazon'))):
            continue
        motivo = [f"{p['n_grupos']} concorrentes postaram nas últimas horas"]
        bonus = 0
        if p['chave'] in com:
            bonus += 40
            motivo.append(f"já vendeu {com[p['chave']]['vendas']}x com a gente")
        if p['nicho'] == 'ar-condicionado':
            bonus += 25
            motivo.append('ar-condicionado é o que mais vende')
        if p['situacoes'].get('ignorado') or p['situacoes'].get('so_leitura'):
            motivo.append('o espelho não pegou (loja fora ou só leitura)')
        sugestoes.append({**p, 'score': round(p['n_grupos'] * 10 + peso_nicho.get(p['nicho'], 0) / 10 + bonus, 1),
                          'motivo': '; '.join(motivo)})
    sugestoes.sort(key=lambda x: x['score'], reverse=True)

    # horários: posts por hora do dia x entradas por hora do dia (quando o grupo está mais vivo)
    h_posts = collections.Counter(datetime.fromtimestamp(p['ts'], BRT).hour for p in posts)
    h_ent = collections.Counter()
    for m in MEMBROS.ler():
        if m['ts'] >= corte and m['agora'] > m['antes']:
            h_ent[datetime.fromtimestamp(m['ts'], BRT).hour] += m['agora'] - m['antes']
    h_conc = collections.Counter(datetime.fromtimestamp(e['ts'], BRT).hour for e in esp)
    horas = [{'hora': f'{h:02d}h', 'nossos': h_posts.get(h, 0), 'concorrentes': h_conc.get(h, 0),
              'entradas': h_ent.get(h, 0)} for h in range(24)]

    return {'dias': dias, 'nichos': nichos, 'produtos_comissao': prods[:50], 'sugestoes': sugestoes[:30],
            'horas': horas, 'comissoes_importadas': comissoes().get('importado', {})}


def anuncios():
    ret = ler_json(f'{WAHA}/retencao-anuncios.json', {}) or {}
    entradas = ENTRADAS.ler()
    hoje = inicio_do_dia_brt()
    por = collections.defaultdict(lambda: {'hoje': 0, 'ontem': 0, '7d': 0, 'campanha': '', 'funil': '', 'grupo': ''})
    for e in entradas:
        k = e['anuncio'] or '(sem anúncio)'
        x = por[k]
        x['campanha'] = e['campanha'] or x['campanha']
        x['funil'] = e['funil'] or x['funil']
        x['grupo'] = e['nome_grupo'] or x['grupo']
        if e['ts'] >= hoje:
            x['hoje'] += 1
        elif e['ts'] >= hoje - 86400:
            x['ontem'] += 1
        if e['ts'] >= hoje - 6 * 86400:
            x['7d'] += 1
    lista = []
    for k, x in por.items():
        r = (ret.get('anuncios') or {}).get(k, {})
        r7 = r.get('retencao_7d_pct') if (r.get('avaliadas_7d') or 0) >= 20 and (r.get('avaliadas_7d') or 0) < (r.get('entradas') or 0) + 1 and r.get('retencao_7d_pct', 101) <= (r.get('retencao_1d_pct') or 100) else None
        lista.append({'anuncio': k, **x, 'entradas_total': r.get('entradas'),
                      'retencao_1d_pct': r.get('retencao_1d_pct') if (r.get('avaliadas_1d') or 0) >= 10 else None, 'retencao_7d_pct': r7})
    lista.sort(key=lambda x: (x['7d'], x['hoje']), reverse=True)
    dias = collections.OrderedDict()
    for i in range(13, -1, -1):
        dias[datetime.fromtimestamp(hoje - i * 86400, BRT).strftime('%Y-%m-%d')] = 0
    for e in entradas:
        d = datetime.fromtimestamp(e['ts'], BRT).strftime('%Y-%m-%d')
        if d in dias:
            dias[d] += 1
    return {'anuncios': lista, 'entradas_por_dia': [{'dia': k, 'entradas': v} for k, v in dias.items()],
            'retencao_atualizada': ts_brt(ret.get('atualizado', 0)) if ret.get('atualizado') else None}


def roi(q):
    dias = int(q.get('dias', 30))
    hoje = inicio_do_dia_brt()
    c = comissoes()
    g = gastos_manuais()['dias']
    serie = collections.OrderedDict()
    for i in range(dias - 1, -1, -1):
        d = datetime.fromtimestamp(hoje - i * 86400, BRT).strftime('%Y-%m-%d')
        serie[d] = {'dia': d, 'comissao_ml': 0.0, 'comissao_amazon': 0.0, 'gasto_manual': float(g.get(d, 0) or 0),
                    'entradas': 0}
    for l in c.get('linhas', []):
        d = (l.get('data') or '')[:10]
        if d in serie:
            serie[d]['comissao_amazon' if l.get('fonte') == 'amazon' else 'comissao_ml'] += float(l.get('comissao') or 0)
    for e in ENTRADAS.ler():
        d = datetime.fromtimestamp(e['ts'], BRT).strftime('%Y-%m-%d')
        if d in serie:
            serie[d]['entradas'] += 1
    meta, erro_meta = None, None
    try:
        meta = meta_gasto(max(dias, 7))
    except Exception as e:  # noqa: BLE001
        erro_meta = str(e)[:160]
    for d, v in serie.items():
        v['comissao_ml'] = round(v['comissao_ml'], 2)
        v['comissao_amazon'] = round(v['comissao_amazon'], 2)
        v['gasto'] = round(meta.get(d, 0.0), 2) if meta is not None else v['gasto_manual']
        v['cliques_ml'] = int(((ler_json(f'{MEU}/ml-diario.json', {}) or {}).get('dias', {}).get(d) or {}).get('cliques') or 0)
    return {'serie': list(serie.values()), 'importado': c.get('importado', {}),
            'fonte_gasto': 'meta' if meta is not None else 'manual', 'erro_meta': erro_meta}


def saude():
    arquivos = {}
    for nome in ('ofertas-postadas.jsonl', 'ofertas-postadas-acai.jsonl', 'espelho-ofertas.jsonl',
                 'espelho-ofertas-acai.jsonl', 'membros.jsonl', 'entradas-por-anuncio.jsonl', 'grupos.log',
                 'robo-config.json', 'espelho-postar.json'):
        try:
            m = os.stat(f'{WAHA}/{nome}').st_mtime
            arquivos[nome] = {'mtime': ts_brt(m), 'min_atras': round((agora() - m) / 60, 1)}
        except FileNotFoundError:
            arquivos[nome] = None
    sessoes = []
    try:
        chave = ler_env(f'{WAHA}/.env').get('WAHA_API_KEY', '')
        req = urllib.request.Request('http://127.0.0.1:3010/api/sessions', headers={'X-Api-Key': chave})
        for s in json.load(urllib.request.urlopen(req, timeout=5)):
            me = s.get('me') or {}
            sessoes.append({'nome': s.get('name'), 'status': s.get('status'),
                            'numero': (me.get('id') or '').split('@')[0][-4:]})
    except Exception as e:
        sessoes.append({'nome': 'waha', 'status': f'erro: {type(e).__name__}'})
    # 01/12 Julio ("que isso?"): o robô não apaga o arquivo quando a pausa acaba; ele só compara a idade. Antes o alerta
    # ficava na tela para sempre (o do Fitness era de 30/11). Agora só conta se a pausa ainda está valendo.
    def _pausado(f):
        try:
            m = os.stat(f'{WAHA}/{f}').st_mtime
        except FileNotFoundError:
            return False
        if f == '.amazon-recusou':
            minutos = int((ler_json(f'{WAHA}/robo-config.json', {}) or {}).get('PAUSA_RECUSA_MIN', 180))
        else:
            try:
                minutos = int(float(open(f'{WAHA}/{f}').read().strip() or 5))
            except (OSError, ValueError):
                minutos = 5
        return time.time() - m < minutos * 60
    flags = {f: _pausado(f) for f in ('.amazon-recusou', '.ml-429', '.ml-429-acai', '.ml-busca-pausa')}
    return {'agora': ts_brt(agora()), 'arquivos': arquivos, 'sessoes': sessoes, 'pausas': flags}


def config():
    out = {}
    for arq, funil in (('robo-config.json', 'casa'), ('robo-config-acai.json', 'mercado'),
                       ('robo-config-perfume.json', 'perfume')):
        d = ler_json(f'{WAHA}/{arq}', {}) or {}
        out[funil] = {
            'intervalo_min': round((d.get('INTERVALO_MIN') or 0) / 60, 1), 'espelho_intervalo_min': d.get('ESPELHO_INTERVALO_MIN'), 'robo_preenche_min': d.get('ROBO_PREENCHE_MIN'), 'inicio': d.get('INICIO'), 'fim': d.get('FIM'),
            'desconto_min': d.get('DESCONTO_MIN'), 'preco_min': d.get('PRECO_MIN'),
            'nao_repetir_dias': d.get('NAO_REPETIR_DIAS'), 'min_membros_postar': d.get('MIN_MEMBROS_POSTAR'),
            'tag_amazon': d.get('TAG_AMAZON'), 'formato': d.get('FORMATO_ENVIO'),
            'termos': [b.get('termo') for b in d.get('BUSCAS', []) if b.get('termo')],
            'prioridade': d.get('PRIORIDADE_TERMOS') or d.get('PRIORIDADE_ANUNCIOS') or [],
            'max_por_dia': d.get('MAX_POR_DIA') or {},
            'notas': {k: v for k, v in d.items() if k.startswith('_') and isinstance(v, str)},
        }
    return out


def log(q):
    n = min(int(q.get('n', 200)), 1000)
    filtro = sem_acento(q.get('filtro', ''))
    tam = 600_000
    with open(f'{WAHA}/grupos.log', 'rb') as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - tam))
        linhas = f.read().decode('utf-8', 'replace').splitlines()[1:]
    if filtro:
        linhas = [l for l in linhas if filtro in sem_acento(l)]

    def brt(l):  # o grupos.log é gravado em UTC; a dash mostra Brasília
        try:
            t = datetime.strptime(l[:19], '%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc).astimezone(BRT)
            return t.strftime('%Y-%m-%d %H:%M:%S') + l[19:]
        except ValueError:
            return l
    def mascara(l):
        return re.sub(r'(\d{4})\d{5,9}(\d{2})@(c\.us|s\.whatsapp\.net|lid)', r'\1…\2@\3', l)
    return {'linhas': [mascara(brt(l))[:400] for l in linhas[-n:]][::-1]}


# ---------------------------------------------------------------- escrita (só em /root/painel-dash)
ACOES_VALIDAS = {'postar_agora', 'enviar_fila', 'turbo', 'desacelerar', 'inicio_fila', 'clonar', 'mudar_grupo',
                 'excluir', 'status_grupos', 'buscar_fotos', 'intervalo', 'espelho_grupo'}


def post_cancelar(corpo):
    """Apaga um pedido que ainda não rodou (ou um item dele na fila do painel). O executor respeita na próxima rodada."""
    aid = str(corpo.get('id') or '')
    chave = str(corpo.get('chave') or '')
    ped = next((a for a in acoes() if a['id'] == aid), None)
    if not ped:
        return 404, {'erro': 'pedido não encontrado'}
    na_fila = any(p.get('aid') == aid and (not chave or p.get('chave') == chave) for p in prioridade())
    if not na_fila and ped.get('status', 'pendente') not in ('pendente', 'na fila'):
        return 409, {'erro': f'esse pedido já está {ped.get("status")}: não dá mais para apagar'}
    canc = ler_json(f'{MEU}/acoes-canceladas.json', {}) or {}
    canc[f'{aid}:{chave}' if chave else aid] = ts_brt(agora())
    gravar_json(f'{MEU}/acoes-canceladas.json', canc)
    log_linha(f'painel: pedido {aid} apagado na dash' + (f' (item {chave})' if chave else ''))
    return 200, {'ok': True}


def _chaves(itens):
    return {str(i.get('chave') or i.get('url') or i.get('link') or '') for i in itens if isinstance(i, dict)} - {''}


def post_acao(corpo):
    acao = corpo.get('acao')
    if acao not in ACOES_VALIDAS:
        return 400, {'erro': 'ação desconhecida'}
    # 30/11 Julio: "quando eu mandar pra fila e tentar mandar de novo não deixa, porque é repetido"
    chaves = _chaves(corpo.get('itens', [])[:50])
    if chaves and acao in ('postar_agora', 'enviar_fila', 'inicio_fila', 'clonar', 'mudar_grupo', 'excluir'):
        for a in reversed(acoes()[-80:]):
            if a.get('acao') != acao:
                continue
            mesmos = chaves & _chaves(a.get('itens', []))
            if not mesmos:
                continue
            if a.get('status', 'pendente') in ('pendente', 'na fila') and _chaves(a.get('itens', [])) == chaves:
                return 409, {'erro': f'pedido repetido: o mesmo pedido de {a.get("quando", "")[11:16]} ainda está {a.get("status", "pendente")}'}
            if agora() - int(a['id']) / 1000 < 120:
                return 409, {'erro': f'{len(mesmos)} desses produtos já foram pedidos às {a.get("quando", "")[11:16]} (há menos de 2 min)'}
    campos = ('chave', 'nome', 'link', 'url', 'por', 'de', 'foto', 'funil', 'origem', 'loja', 'mlb', 'asin', 'cupom', 'via_link', 'pix', 'preco_pix')
    itens = [{k: i.get(k) for k in campos if i.get(k) not in (None, '')} for i in corpo.get('itens', [])[:50] if isinstance(i, dict)]
    grupos_ok = {g['id'] for g in grupos_nossos()}
    reg = {'id': f'{int(agora() * 1000)}', 'quando': ts_brt(agora()), 'acao': acao,
           'itens': itens, 'grupos': [g for g in corpo.get('grupos', [])[:20] if g in grupos_ok],
           'nota': str(corpo.get('nota', ''))[:300], 'status': 'pendente',
           'params': {k: v for k, v in (corpo.get('params') or {}).items() if k in ('funil', 'espelho_min', 'robo_min', 'grupo', 'campo', 'valor')}}
    os.makedirs(MEU, exist_ok=True)
    with open(f'{MEU}/acoes.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(reg, ensure_ascii=False) + '\n')
    return 200, {'ok': True, 'acao': reg}


def post_favorito(corpo):
    fav = favoritos()
    ch = corpo.get('chave')
    if not ch:
        return 400, {'erro': 'sem chave'}
    if ch in fav['itens']:
        del fav['itens'][ch]
        estado = False
    else:
        fav['itens'][ch] = {'nome': corpo.get('nome', ''), 'quando': ts_brt(agora())}
        estado = True
    gravar_json(f'{MEU}/favoritos.json', fav)
    return 200, {'ok': True, 'favorito': estado}


def post_comissoes(corpo):
    fonte = corpo.get('fonte')
    if fonte not in ('ml', 'amazon'):
        return 400, {'erro': 'fonte deve ser ml ou amazon'}
    linhas = corpo.get('linhas') or []
    c = comissoes()
    # substitui as linhas da mesma fonte no intervalo de datas importado
    datas = {(l.get('data') or '')[:10] for l in linhas}
    c['linhas'] = [l for l in c['linhas'] if not (l.get('fonte') == fonte and (l.get('data') or '')[:10] in datas)]
    for l in linhas[:20000]:
        c['linhas'].append({'fonte': fonte, 'data': (l.get('data') or '')[:10], 'produto': str(l.get('produto', ''))[:200],
                            'chave': str(l.get('chave') or '')[:40], 'vendas': int(l.get('vendas') or 0),
                            'comissao': float(l.get('comissao') or 0), 'cliques': int(l.get('cliques') or 0)})
    c.setdefault('importado', {})[fonte] = {'quando': ts_brt(agora()), 'linhas': len(linhas),
                                            'de': min(datas) if datas else None, 'ate': max(datas) if datas else None}
    gravar_json(f'{MEU}/comissoes.json', c)
    return 200, {'ok': True, 'linhas': len(linhas)}


def post_gasto(corpo):
    g = gastos_manuais()
    d = (corpo.get('dia') or '')[:10]
    if not re.match(r'\d{4}-\d{2}-\d{2}$', d):
        return 400, {'erro': 'dia inválido'}
    g['dias'][d] = float(corpo.get('valor') or 0)
    gravar_json(f'{MEU}/gastos.json', g)
    return 200, {'ok': True}


# ---------------------------------------------------------------- conexões (ML, Amazon, Meta) e WhatsApp
import sys as _sys  # noqa: E402
_sys.path.insert(0, MEU)


def _enc():
    import importlib
    import encurtador
    return importlib.reload(encurtador)


def meta_cfg():
    return ler_json(f'{MEU}/sessoes/meta.json', None)


_META_CACHE = {}


def meta_gasto(dias=30):
    """Gasto diário do Meta Ads pela Marketing API (token de System User colado em Conexões). Cache de 30 min."""
    cfg = meta_cfg()
    if not cfg:
        return None
    dias = max(dias, 60)
    if _META_CACHE.get('t', 0) > agora() - 900 and _META_CACHE.get('dados') is not None:
        return _META_CACHE['dados']
    hoje = datetime.now(BRT).date()
    qs = urllib.parse.urlencode({
        'fields': 'spend,clicks,impressions', 'time_increment': 1, 'level': 'account',
        'time_range': json.dumps({'since': str(hoje - timedelta(days=dias - 1)), 'until': str(hoje)}),
        'access_token': cfg['token']})
    url = f"https://graph.facebook.com/v23.0/{cfg['conta']}/insights?{qs}"
    out = {}
    while url:
        d = json.load(urllib.request.urlopen(url, timeout=20))
        for x in d.get('data', []):
            out[x['date_start']] = float(x.get('spend') or 0)
        url = (d.get('paging') or {}).get('next')
    _META_CACHE.update({'t': agora(), 'dias': dias, 'dados': out})
    return out


def waha(metodo, caminho, corpo=None, cru=False):
    chave = ler_env(f'{WAHA}/.env').get('WAHA_API_KEY', '')
    req = urllib.request.Request('http://127.0.0.1:3010' + caminho, method=metodo,
                                 data=json.dumps(corpo).encode() if corpo is not None else None,
                                 headers={'X-Api-Key': chave, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        b = r.read()
        return b if cru else (json.loads(b) if b else {})


def post_waha_evento(corpo):
    """Webhook do WAHA (30/11): votos de enquete chegam só como evento poll.vote. Guarda em votos.jsonl."""
    ev = corpo.get('event') or ''
    if ev not in ('poll.vote', 'poll.vote.failed'):
        return 200, {'ok': True, 'ignorado': ev}
    pl = corpo.get('payload') or {}
    voto, enq = pl.get('vote') or {}, pl.get('poll') or {}
    reg = {'t': agora(), 'evento': ev, 'sessao': corpo.get('session'), 'enquete': enq.get('id'), 'chat': enq.get('to') or voto.get('to'),
           'quem': voto.get('participant') or voto.get('from'), 'opcoes': voto.get('selectedOptions') or [],
           'ts': voto.get('timestamp')}
    with open(f'{MEU}/votos.jsonl', 'a', encoding='utf-8') as f:
        f.write(json.dumps(reg, ensure_ascii=False) + '\n')
    return 200, {'ok': True}


def interagir(q=None):
    cfg = ler_json(f'{MEU}/interagir.json', {}) or {}
    rodadas = []
    for nome, funil in (('interagir-estado.json', 'casa'), ('interagir-estado-acai.json', 'mercado')):
        for x in (ler_json(f'{MEU}/{nome}', {}) or {}).get('rodadas', []):
            rodadas.append({**{k: v for k, v in x.items() if k != 'grupos'}, 'funil': funil,
                            'grupos': [g.get('nome') or gid for gid, g in (x.get('grupos') or {}).items()],
                            'erros': [g.get('erro') for g in (x.get('grupos') or {}).values() if g.get('erro')]})
    rodadas.sort(key=lambda x: x.get('ts', 0), reverse=True)
    return {'config': {'ativo': bool(cfg.get('ativo')), 'horarios': cfg.get('horarios') or ['11:00', '19:00'],
                       'espera_min': int(cfg.get('espera_min') or 30), 'max_posts': int(cfg.get('max_posts') or 5),
                       'desconto_min': float(cfg.get('desconto_min') or 20), 'marcar_todos': cfg.get('marcar_todos', True) is not False,
                       'funis': cfg.get('funis') or {'casa': True, 'mercado': True}, 'textos': cfg.get('textos') or {},
                       'enquetes': cfg.get('enquetes') or {}},
            'rodadas': rodadas[:20]}


def post_interagir(corpo):
    cfg = ler_json(f'{MEU}/interagir.json', {}) or {}
    hs = [h for h in (corpo.get('horarios') or cfg.get('horarios') or []) if re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', str(h))][:4]
    novo = {'ativo': bool(corpo.get('ativo', cfg.get('ativo'))), 'horarios': sorted(set(hs)) or ['11:00', '19:00'],
            'espera_min': max(10, min(120, int(corpo.get('espera_min') or cfg.get('espera_min') or 30))),
            'max_posts': max(1, min(10, int(corpo.get('max_posts') or cfg.get('max_posts') or 5))),
            'desconto_min': max(5, min(80, float(corpo.get('desconto_min') or cfg.get('desconto_min') or 20))),
            'marcar_todos': bool(corpo.get('marcar_todos', cfg.get('marcar_todos', True))),
            'funis': {k: bool(v) for k, v in (corpo.get('funis') or cfg.get('funis') or {'casa': True, 'mercado': True}).items() if k in ('casa', 'mercado')},
            'textos': {k: str(v)[:700] for k, v in (corpo.get('textos') or cfg.get('textos') or {}).items() if k in ('casa', 'mercado') and str(v).strip()},
            'enquetes': {k: {'pergunta': str((v or {}).get('pergunta') or '')[:250],
                             'opcoes': [{'nome': str(o.get('nome') or '')[:90], 'busca': str(o.get('busca') or o.get('nome') or '')[:60]}
                                        for o in ((v or {}).get('opcoes') or []) if isinstance(o, dict) and str(o.get('nome') or '').strip()][:12]}
                         for k, v in (corpo.get('enquetes') or cfg.get('enquetes') or {}).items() if k in ('casa', 'mercado')}}
    gravar_json(f'{MEU}/interagir.json', novo)
    log_linha(f"painel: interagir {'ligado' if novo['ativo'] else 'desligado'} ({', '.join(novo['horarios'])})")
    return 200, {'ok': True, 'config': novo}


def foto_msg(q):
    """Foto que o concorrente postou junto da oferta (30/11: sugestões sem imagem). Vem do WhatsApp do próprio
    servidor (a mensagem está nos grupos em que os nossos números estão), guardada em fotos-msg/. Base64 para a dash."""
    import base64
    m = str(q.get('m') or '')
    if not re.fullmatch(r'(true|false)_[\w.@-]+', m):
        return {'erro': 'mensagem inválida'}
    pasta = f'{MEU}/fotos-msg'
    os.makedirs(pasta, exist_ok=True)
    arq = os.path.join(pasta, re.sub(r'[^\w.-]', '_', m)[-120:])
    if not os.path.exists(arq):
        chat = m.split('_')[1]
        for ses in (sessao_do_robo() or 'conferidos2', 'conferidos2', 'conferidos'):
            try:
                d = waha('GET', f'/api/{ses}/chats/{urllib.parse.quote(chat)}/messages/{urllib.parse.quote(m)}?downloadMedia=true')
                url = ((d or {}).get('media') or {}).get('url') or ''
                if url:
                    b = waha('GET', '/' + url.split('/', 3)[3], cru=True)
                    if b and len(b) > 2000:
                        open(arq, 'wb').write(b)
                        break
            except Exception:  # noqa: BLE001
                continue
        else:
            return {'erro': 'foto não encontrada'}
    b = open(arq, 'rb').read()
    mime = 'image/png' if b[:4] == b'\x89PNG' else 'image/webp' if b[8:12] == b'WEBP' else 'image/jpeg'
    return {'mime': mime, 'b64': base64.b64encode(b).decode()}


def sessao_do_robo():
    try:
        linhas = [l for l in open(f'{WAHA}/comum.py', encoding='utf-8') if re.match(r"^SESSAO = '", l)]
        return re.match(r"^SESSAO = '([^']+)'", linhas[-1]).group(1)
    except Exception:
        return None


def whatsapp():
    out = []
    for s in waha('GET', '/api/sessions?all=true'):
        me = s.get('me') or {}
        num = (me.get('id') or '').split('@')[0]
        out.append({'nome': s['name'], 'status': s.get('status'), 'numero': num[:4] + '…' + num[-4:] if num else '',
                    'final': num[-2:] if num else '', 'pushname': me.get('pushName', '')})
    return {'sessoes': out, 'robo': sessao_do_robo()}


def whatsapp_qr(q):
    nome = q.get('sessao', '')
    if not re.fullmatch(r'[a-z0-9_-]{2,30}', nome):
        return {'erro': 'sessão inválida'}
    try:
        png = waha('GET', f'/api/{nome}/auth/qr?format=image', cru=True)
    except urllib.error.HTTPError as e:
        return {'erro': f'sem QR agora (HTTP {e.code}); aguarde a sessão pedir o QR'}
    import base64
    return {'qr': 'data:image/png;base64,' + base64.b64encode(png).decode()}


def post_whatsapp(corpo):
    """conectar: cria (se não existe) e inicia a sessão, para ler o QR. Nunca mexe numa sessão WORKING.
    usar_no_robo: troca o número que posta nos grupos (linha SESSAO do comum.py), só para sessão WORKING."""
    acao, nome = corpo.get('acao'), str(corpo.get('sessao', '')).strip().lower()
    if not re.fullmatch(r'[a-z0-9_-]{2,30}', nome):
        return 400, {'erro': 'nome de sessão inválido (letras minúsculas, números, - e _)'}
    atuais = {s['name']: s for s in waha('GET', '/api/sessions?all=true')}
    s = atuais.get(nome)
    if acao == 'conectar':
        if s and s.get('status') == 'WORKING':
            return 200, {'ok': True, 'msg': 'já está conectado'}
        if not s:
            waha('POST', '/api/sessions', {'name': nome, 'start': True})
        elif s.get('status') == 'STOPPED':
            waha('POST', f'/api/sessions/{nome}/start', {})
        elif s.get('status') == 'FAILED':
            waha('POST', f'/api/sessions/{nome}/restart', {})  # FAILED não aceita start: só restart volta a pedir o QR
        log_linha(f'painel: sessão WhatsApp {nome} iniciada pela dash para ler o QR')
        return 200, {'ok': True, 'msg': 'sessão iniciada: o QR aparece em alguns segundos'}
    if acao == 'usar_no_robo':
        if not s or s.get('status') != 'WORKING':
            return 400, {'erro': 'só dá para usar um número conectado (WORKING)'}
        caminho = f'{WAHA}/comum.py'
        txt = open(caminho, encoding='utf-8').read()
        linhas = txt.split('\n')
        idx = max(i for i, l in enumerate(linhas) if re.match(r"^SESSAO = '", l))
        antes = re.match(r"^SESSAO = '([^']+)'", linhas[idx]).group(1)
        if antes == nome:
            return 200, {'ok': True, 'msg': 'o robô já posta por esse número'}
        import shutil
        shutil.copy(caminho, caminho + f'.antes-painel-{int(agora())}')
        linhas[idx] = (f"SESSAO = '{nome}'  # {datetime.now(BRT):%d/%m %H:%M} Julio trocou pela dash (antes: '{antes}'). "
                       + linhas[idx].split('#', 1)[1].strip() if '#' in linhas[idx] else f"SESSAO = '{nome}'")
        tmp = caminho + '.tmp'
        open(tmp, 'w', encoding='utf-8').write('\n'.join(linhas))
        os.replace(tmp, caminho)
        log_linha(f'painel: robô passou a postar pela sessão {nome} (antes {antes})')
        return 200, {'ok': True, 'msg': f'o robô passa a postar pelo {nome} na próxima rodada'}
    return 400, {'erro': 'ação desconhecida'}


def log_linha(msg):
    with open(f'{WAHA}/grupos.log', 'a', encoding='utf-8') as f:
        f.write(f'{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S} {msg}\n')


def conexoes():
    enc = _enc()
    st = ler_json(enc.STATUS, {})
    out = {}
    for loja in ('ml', 'amazon'):
        s = ler_json(f'{MEU}/sessoes/{loja}.json', None)
        if not s and loja == 'amazon':
            s = ler_json(f'{MEU}/sessoes/amazon_status.json', None)  # amzn.to pela Central de Associados (30/11)
        out[loja] = {'conectado': bool(s), 'desde': (s or {}).get('salvo'), **st.get(loja, {})}
    s = ler_json(f'{MEU}/sessoes/amazon_ganhos.json', None)
    imp = (comissoes().get('importado') or {})
    out['amazon_ganhos'] = {'conectado': bool(s), 'desde': (s or {}).get('salvo'), **st.get('amazon_ganhos', {}),
                            'importado': imp.get('amazon')}
    out['ml_ganhos'] = {**st.get('ml_ganhos', {}), 'importado': imp.get('ml')}
    m = meta_cfg()
    out['meta'] = {'conectado': bool(m), 'conta': (m or {}).get('conta'), 'desde': (m or {}).get('salvo'),
                   'erro': (m or {}).get('erro')}
    try:
        import sessao_cookies
        v = sessao_cookies.vence_ml()
        out['ml']['vence'] = v.strftime('%d/%m/%Y') if v else None
        out['ml']['renovado'] = (ler_json(f'{MEU}/sessoes/ml.json', {}) or {}).get('renovado')
        out['amazon_ganhos']['renovado'] = (ler_json(f'{MEU}/sessoes/amazon_status.json', {}) or {}).get('renovado')
    except Exception:  # noqa: BLE001
        pass
    out['so_curto'] = enc.config().get('so_curto', True)
    try:
        import atualizacao
        out['atualizacao'] = atualizacao.resumo()
    except Exception:  # noqa: BLE001
        out['atualizacao'] = {}
    out['atualizacao']['meta'] = {'checa_min': 15, 'lido': datetime.fromtimestamp(_META_CACHE['t'], BRT).strftime('%d/%m %H:%M') if _META_CACHE.get('t') else None}
    # quanto dos posts de hoje saiu com link curto oficial
    hoje = inicio_do_dia_brt()
    ps = [p for p in todos_posts() if p['ts'] >= hoje and p['link'] and any(k in (p['loja'] or '').lower() for k in ('mercado', 'amazon'))]
    curtos = sum(1 for p in ps if 'meli.la' in p['link'] or 'amzn.to' in p['link'])
    out['posts_hoje'] = len(ps)
    out['curtos_hoje'] = curtos
    return out


def post_conexao(corpo):
    tipo = corpo.get('tipo')
    if tipo in ('ml', 'amazon'):
        ok, msg = _enc().salvar_sessao(tipo, str(corpo.get('curl') or ''))
        return 200, {'ok': ok, 'msg': msg}
    if tipo == 'amazon_ganhos':
        import importlib
        import amazon_ganhos
        importlib.reload(amazon_ganhos)
        ok, msg = amazon_ganhos.salvar_sessao(str(corpo.get('curl') or ''))
        return 200, {'ok': ok, 'msg': msg}
    if tipo == 'meta':
        token = str(corpo.get('token') or '').strip()
        conta = str(corpo.get('conta') or '').strip()
        if not re.fullmatch(r'act_\d{6,}', conta) or len(token) < 30:
            return 400, {'erro': 'informe a conta como act_123... e o token completo'}
        cfg = {'token': token, 'conta': conta, 'salvo': ts_brt(agora())}
        gravar_json(f'{MEU}/sessoes/meta.json', cfg)
        os.chmod(f'{MEU}/sessoes/meta.json', 0o600)
        _META_CACHE.clear()
        try:
            g = meta_gasto(7)
            return 200, {'ok': True, 'msg': f'conectado: R$ {sum(g.values()):.2f} gastos nos últimos 7 dias'}
        except Exception as e:  # noqa: BLE001
            cfg['erro'] = str(e)[:150]
            gravar_json(f'{MEU}/sessoes/meta.json', cfg)
            return 200, {'ok': False, 'msg': f'token salvo, mas a Meta recusou: {str(e)[:150]}'}
    if tipo == 'so_curto':
        gravar_json(f'{MEU}/links.json', {'so_curto': bool(corpo.get('valor'))})
        return 200, {'ok': True}
    return 400, {'erro': 'tipo desconhecido'}

# ---------------------------------------------------------------- anúncios com o Meta (gasto, miniatura, posicionamento, idade)
def _janela_dias(q):
    """dia=AAAA-MM-DD (um dia), mes=AAAA-MM ou periodo=hoje|ontem|7d|30d|mes|mes_passado -> (since, until, inicio_ts, fim_ts)."""
    hoje = datetime.now(BRT).date()
    if q.get('dia') and re.fullmatch(r'\d{4}-\d{2}-\d{2}', q['dia']):
        d = datetime.strptime(q['dia'], '%Y-%m-%d').date()
        a, b = d, d
    elif q.get('mes') and re.fullmatch(r'\d{4}-\d{2}', q['mes']):
        # 10/12 Julio: ver um mês inteiro (mes=AAAA-MM), até hoje se for o mês corrente
        a = datetime.strptime(q['mes'] + '-01', '%Y-%m-%d').date()
        b = min(_inicio_mes(a + timedelta(32)) - timedelta(1), hoje)
    elif q.get('periodo') in ('mes', 'mes_passado'):
        a = _inicio_mes(hoje, 1 if q['periodo'] == 'mes_passado' else 0)
        b = hoje if q['periodo'] == 'mes' else _inicio_mes(hoje) - timedelta(1)
    else:
        p = q.get('periodo', '7d')
        a, b = {'hoje': (hoje, hoje), 'ontem': (hoje - timedelta(1), hoje - timedelta(1)),
                '30d': (hoje - timedelta(29), hoje)}.get(p, (hoje - timedelta(6), hoje))
    ini = datetime(a.year, a.month, a.day, tzinfo=BRT).timestamp()
    fim = datetime(b.year, b.month, b.day, tzinfo=BRT).timestamp() + 86400
    return str(a), str(b), ini, fim


def _meta(caminho, **q):
    cfg = meta_cfg()
    q['access_token'] = cfg['token']
    out, url = [], f'https://graph.facebook.com/v23.0/{caminho}?' + urllib.parse.urlencode(q)
    while url and len(out) < 1000:
        d = json.load(urllib.request.urlopen(url, timeout=30))
        out += d.get('data', [])
        url = (d.get('paging') or {}).get('next')
    return out


def _acao(x, tipos):
    return sum(float(a.get('value') or 0) for a in (x.get('actions') or []) if a.get('action_type') in tipos)


_ADS_CACHE = {}
_THUMBS = {}


def anuncios_meta(q):
    cfg = meta_cfg()
    if not cfg:
        return {'erro': 'Meta não conectado (Conexões)'}
    a, b, ini, fim = _janela_dias(q)
    ck = (a, b, q.get('grupo') or '')
    hit = _ADS_CACHE.get(ck)
    if hit and hit[0] > agora() - (120 if b == str(datetime.now(BRT).date()) else 900):
        return hit[1]
    res = _anuncios_meta(q, cfg, a, b, ini, fim)
    _ADS_CACHE[ck] = (agora(), res)
    return res


def _anuncios_meta(q, cfg, a, b, ini, fim):
    tr = json.dumps({'since': a, 'until': b})
    conta = cfg['conta']
    ads = _meta(f'{conta}/insights', level='ad', time_range=tr, limit=200,
                fields='ad_id,ad_name,adset_id,adset_name,campaign_name,spend,clicks,impressions,cpc,ctr,actions')
    thumbs = _THUMBS
    ids = [x['ad_id'] for x in ads if x['ad_id'] not in _THUMBS]
    # miniatura do criativo (o parâmetro ids= foi descontinuado: filtra os anúncios da conta pelos ids)
    for i in range(0, len(ids), 50):
        try:
            for v in _meta(f'{conta}/ads', fields='id,creative{thumbnail_url,image_url}', limit=50,
                           filtering=json.dumps([{'field': 'ad.id', 'operator': 'IN', 'value': ids[i:i + 50]}])):
                cr = v.get('creative') or {}
                thumbs[v['id']] = cr.get('image_url') or cr.get('thumbnail_url') or ''
        except Exception:
            pass
    ret = (ler_json(f'{WAHA}/retencao-anuncios.json', {}) or {}).get('anuncios', {})
    gsel = q.get('grupo') or ''
    ent = [e for e in ENTRADAS.ler() if ini <= e['ts'] < fim]
    por_conj = collections.defaultdict(list)
    for x in ads:
        por_conj[x['adset_id']].append(x)

    def casa(e, x):
        c, n = e['anuncio'], x['ad_name']
        return c == n or c == x['ad_id'] or (c.split('-')[0] and c.split('-')[0] == n.split('-')[0])

    # cada entrada vai para UM anúncio: nome exato > mesmo prefixo (o que mais gastou) > único do conjunto > id
    dono = {}
    for k, e in enumerate(ent):
        conj = por_conj.get(e['adset'], [])
        alvo = next((x for x in conj if e['anuncio'] in (x['ad_name'], x['ad_id'])), None)
        if not alvo:
            pref = [x for x in conj if casa(e, x)]
            alvo = max(pref, key=lambda x: float(x.get('spend') or 0)) if pref else (conj[0] if len(conj) == 1 else None)
        if not alvo and e['anuncio']:
            alvo = next((x for x in ads if e['anuncio'] in (x['ad_name'], x['ad_id'])), None)
        if alvo:
            dono.setdefault(alvo['ad_id'], []).append(e)
    lista = []
    for x in ads:
        mine = dono.get(x['ad_id'], [])
        r = ret.get(x['ad_name']) or next((v for k, v in ret.items() if k.split('-')[0] == x['ad_name'].split('-')[0]
                                           and x['adset_id'] in (v.get('utm_term') or {})), {})
        spend = float(x.get('spend') or 0)
        r1 = r.get('retencao_1d_pct') if (r.get('avaliadas_1d') or 0) >= 10 else None
        lista.append({'id': x['ad_id'], 'nome': x['ad_name'], 'conjunto': x.get('adset_name', ''),
                      'campanha': x.get('campaign_name', ''), 'thumb': thumbs.get(x['ad_id'], ''),
                      'gasto': round(spend, 2), 'cliques': int(x.get('clicks') or 0),
                      'impressoes': int(x.get('impressions') or 0), 'ctr': round(float(x.get('ctr') or 0), 2),
                      'cpc': round(float(x.get('cpc') or 0), 2),
                      'entradas': len(mine), 'custo_entrada': round(spend / len(mine), 2) if mine else None,
                      'ficou_1d': r1, 'evasao_1d': round(100 - r1, 1) if r1 is not None else None})
    if gsel:
        # mantém os anúncios cujas entradas foram para esse grupo (a maior parte delas)
        def do_grupo(x):
            mine = dono.get(x['id'], [])
            return mine and sum(1 for e in mine if e['grupo'] == gsel) * 2 >= len(mine)
        for x, anc in zip(lista, ads):
            x['_adset'], x['_ad'] = anc['adset_id'], anc
        lista = [x for x in lista if do_grupo(x)]
        for x in lista:
            x.pop('_adset', None), x.pop('_ad', None)
        ent = [e for e in ent if e['grupo'] == gsel]
    lista.sort(key=lambda x: x['gasto'], reverse=True)
    ids_ads = [x['id'] for x in lista]

    def quebra(campos):
        extra = {'filtering': json.dumps([{'field': 'ad.id', 'operator': 'IN', 'value': ids_ads}])} if gsel and ids_ads else {}
        if gsel and not ids_ads:
            return []
        linhas = _meta(f'{conta}/insights', time_range=tr, breakdowns=campos, fields='spend,clicks,impressions,cpc,ctr', level='ad' if extra else 'account', **extra)
        out = []
        soma = {}
        for x in linhas:  # no nível de anúncio vêm várias linhas por chave: soma
            k = ' · '.join(str(x.get(c, '')) for c in campos.split(','))
            a = soma.setdefault(k, {'spend': 0.0, 'clicks': 0, 'impressions': 0})
            a['spend'] += float(x.get('spend') or 0)
            a['clicks'] += int(x.get('clicks') or 0)
            a['impressions'] += int(x.get('impressions') or 0)
        linhas = [{**{c: '' for c in campos.split(',')}, '_k': k, 'spend': v['spend'], 'clicks': v['clicks'],
                   'impressions': v['impressions'], 'cpc': v['spend'] / v['clicks'] if v['clicks'] else 0,
                   'ctr': 100 * v['clicks'] / v['impressions'] if v['impressions'] else 0} for k, v in soma.items()]
        for x in linhas:
            out.append({'chave': x['_k'],
                        'gasto': round(float(x.get('spend') or 0), 2), 'cliques': int(x.get('clicks') or 0),
                        'impressoes': int(x.get('impressions') or 0), 'cpc': round(float(x.get('cpc') or 0), 2),
                        'ctr': round(float(x.get('ctr') or 0), 2)})
        return sorted(out, key=lambda x: x['gasto'], reverse=True)

    camp = collections.defaultdict(lambda: {'entradas': 0, 'ficou_soma': 0.0, 'n': 0, 'gasto': 0.0})
    for x in lista:
        k = x['campanha']
        camp[k]['entradas'] += x['entradas']
        camp[k]['gasto'] += x['gasto']
        if x['ficou_1d'] is not None and x['entradas']:
            camp[k]['ficou_soma'] += x['ficou_1d'] * x['entradas']
            camp[k]['n'] += x['entradas']
    campanhas = [{'campanha': k, 'faixa': (re.search(r'(\d{2}-\d{2})', k) or [None, ''])[1], 'gasto': round(v['gasto'], 2),
                  'entradas': v['entradas'], 'custo_entrada': round(v['gasto'] / v['entradas'], 2) if v['entradas'] else None,
                  'evasao_1d': round(100 - v['ficou_soma'] / v['n'], 1) if v['n'] else None}
                 for k, v in camp.items() if v['gasto'] or v['entradas']]
    campanhas.sort(key=lambda x: x['gasto'], reverse=True)
    return {'de': a, 'ate': b, 'grupo': gsel, 'anuncios': lista, 'posicionamentos': quebra('publisher_platform,platform_position'),
            'idades': quebra('age'), 'campanhas': campanhas,
            'total': {'gasto': round(sum(x['gasto'] for x in lista), 2), 'entradas': len(ent),
                      'cliques': sum(x['cliques'] for x in lista)}}


def _chaves_post(nome='', *ids):
    """Chaves para achar o mesmo produto: números do MLB (anúncio ou catálogo), ASIN e as 4 primeiras palavras do nome."""
    out = set()
    for i in ids:
        for m in re.findall(r'MLB-?(\d{6,})', str(i or ''), re.I):
            out.add('mlb' + m)
        if re.fullmatch(r'B0[A-Z0-9]{8}', str(i or '')):
            out.add(str(i))
    pal = [w for w in re.findall(r'[a-z0-9]+', sem_acento((nome or '').lower())) if len(w) > 2][:4]
    if len(pal) >= 3:
        out.add('nome:' + ' '.join(pal))
    return out


def origem_vendas(vendas):
    """01/12 Julio: "você consegue saber de qual grupo saiu a venda?". Todos os grupos usam o mesmo link de afiliado,
    então o ML não diz o grupo. Aqui cruza o produto vendido com o que postamos nos 10 dias até a venda (id do MLB
    ou nome) e diz em quais grupos ele saiu. Casa #20 e #29 recebem os mesmos posts: aí aparecem os dois."""
    nomes = {g['id']: g['nome'].replace('Conferidos ', '').replace('Ofertas da ', '').replace(' | Conferidos', '')
             for g in grupos_nossos()}
    idx = collections.defaultdict(list)
    corte = time.time() - 40 * 86400
    for p in todos_posts():
        if p['ts'] < corte:
            continue
        for k in _chaves_post(p.get('nome'), p.get('pid'), p.get('url'), p.get('link'), p.get('asin')):
            idx[k].append(p)
    for v in vendas:
        if v.get('fonte') == 'amazon':
            continue
        fim = (v.get('data') or '') + ' 23:59'
        ini = (datetime.strptime(v['data'], '%Y-%m-%d') - timedelta(days=10)).strftime('%Y-%m-%d') if v.get('data') else ''
        achados = []
        for k in _chaves_post(v.get('produto'), v.get('chave')):
            achados += [p for p in idx.get(k, []) if ini <= p['data'] <= fim]
        if not achados:
            v['origem'] = 'indireta: comprou outro produto depois do clique' if v.get('tipo') != 'DIRECT' else 'não saiu nos grupos nos 10 dias antes (veio de outro link da conta: site, status ou link antigo)'
            continue
        ult = max(achados, key=lambda p: p['data'])
        grupos = sorted({nomes.get(g, g) for p in achados for g in (p.get('grupos') or [])})
        v['origem_grupos'] = grupos
        v['origem'] = (f"postado em {', '.join(grupos)}" if grupos else f"postado no funil {ult['funil']}") +             f" · último post {ult['data'][8:10]}/{ult['data'][5:7]} {ult['data'][11:16]}" +             (f" ({len(achados)} posts)" if len(achados) > 1 else '')
    return vendas


def roi_dia(q):
    """Detalhe de um dia ou período: vendas do ML (produto, comissão, direta/indireta), gasto, entradas, cliques."""
    a, b, ini, fim = _janela_dias(q)
    c = comissoes()
    vendas = [l for l in c.get('linhas', []) if a <= (l.get('data') or '') <= b]
    vendas.sort(key=lambda l: l.get('comissao') or 0, reverse=True)
    vendas = [dict(l) for l in vendas]
    try:
        origem_vendas(vendas)
    except Exception:  # noqa: BLE001
        pass
    diario = (ler_json(f'{MEU}/ml-diario.json', {}) or {}).get('dias', {})
    dias = [d for d in diario if a <= d <= b]
    gasto = None
    try:
        g = meta_gasto(max(31, (datetime.now(BRT).date() - datetime.strptime(a, '%Y-%m-%d').date()).days + 1))
        if g is not None:
            gasto = round(sum(v for d, v in g.items() if a <= d <= b), 2)
    except Exception:
        pass
    if gasto is None:
        gasto = round(sum(float(v or 0) for d, v in gastos_manuais()['dias'].items() if a <= d <= b), 2)
    gsel = q.get('grupo') or ''
    if gsel and meta_cfg():
        try:
            gasto = round(sum(x['gasto'] for x in anuncios_meta(q).get('anuncios', [])), 2)
        except Exception:
            pass
    com = round(sum(l.get('comissao') or 0 for l in vendas), 2)
    ent = sum(1 for e in ENTRADAS.ler() if ini <= e['ts'] < fim and (not gsel or e['grupo'] == gsel))
    cliques = sum(int(diario[d].get('cliques') or 0) for d in dias)
    posts = sum(1 for p in todos_posts() if ini <= p['ts'] < fim and (not gsel or gsel in p['grupos']))
    tipo = collections.Counter()
    # 30/11 Julio: "coloca pra eu ver a receita da amazon e ml" (comissão e valor vendido por loja)
    loja = {'ml': collections.Counter(), 'amazon': collections.Counter()}
    for l in vendas:
        f = 'amazon' if l.get('fonte') == 'amazon' else 'ml'
        if f == 'ml':
            tipo[l.get('tipo') or '?'] += l.get('comissao') or 0
        loja[f]['comissao'] += float(l.get('comissao') or 0)
        loja[f]['vendas'] += int(l.get('vendas') or 1) if f == 'ml' else int(l.get('vendas') or 0)
        loja[f]['receita'] += float(l.get('valor') or 0)
        if f == 'amazon':
            loja[f]['comissao_other' if l.get('tag') == 'Other' else 'comissao_grupo'] += float(l.get('comissao') or 0)
            loja[f]['pedidos'] += int(l.get('pedidos') or 0)
            loja[f]['receita_pedida'] += float(l.get('receita_pedida') or 0)
    por_loja = {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in loja.items()}
    por_loja['amazon']['atualizado'] = ((comissoes().get('importado') or {}).get('amazon') or {}).get('quando')
    return {'de': a, 'ate': b, 'comissao': com, 'gasto': gasto, 'lucro': round(com - gasto, 2),
            'roi_pct': round(100 * (com - gasto) / gasto, 1) if gasto else None, 'entradas': ent, 'cliques_ml': cliques,
            'epc': round(com / cliques, 2) if cliques else None, 'posts': posts,
            'comissao_por_post': round(com / posts, 2) if posts else None,
            'por_tipo': {k: round(v, 2) for k, v in tipo.items()}, 'por_loja': por_loja, 'vendas': vendas[:200],
            'atualizado_ml': (ler_json(f'{MEU}/ml-diario.json', {}) or {}).get('atualizado'), 'grupo': gsel,
            'comissao_da_conta': bool(gsel),
            'canceladas': [x for x in (c.get('canceladas_ml') or []) if a <= (x.get('data') or '') <= b][:100],
            'grupos': [{'id': g['id'], 'nome': g['nome']} for g in grupos_nossos() if (ler_json(f'{WAHA}/membros-por-grupo.json', {}) or {}).get(g['id'])]}



ROTAS_GET = {
    '/foto-msg': foto_msg, '/interagir': interagir, '/saude': lambda q: saude(), '/resumo': resumo, '/posts': lista_posts, '/fila': lambda q: fila(),
    '/concorrentes': concorrentes, '/em-alta': lambda q: {'itens': em_alta(float(q.get('horas', 6)), int(q.get('minimo', 2)), q.get('funil'))[:80]},
    '/ranking': ranking, '/anuncios': lambda q: anuncios(), '/roi': roi, '/config': lambda q: config(),
    '/membros': lambda q: {'series': serie_membros(int(q.get('dias', 7))), 'grupos': grupos_nossos()},
    '/log': log, '/favoritos': lambda q: favoritos(),
    '/acoes': lambda q: {'itens': acoes()[-200:][::-1], 'prioridade': prioridade(), 'ritmo': ritmo()},
}
def piloto_estado():
    out = {}
    for f, arq in (('casa', 'piloto.json'), ('mercado', 'piloto-acai.json')):
        p = ler_json(f'{MEU}/{arq}', None)
        if p:
            p = dict(p)
            p['ate'] = ts_brt(p.get('ate_ts', 0)) if p.get('ate_ts') else None
            out[f] = p
    import importlib
    import garimpo_painel
    importlib.reload(garimpo_painel)
    return {'pilotos': out, 'termos_que_vendem': garimpo_painel.termos_que_vendem(8)}


def post_piloto(corpo):
    funil = corpo.get('funil') if corpo.get('funil') in ('casa', 'mercado') else 'casa'
    arq = f"{MEU}/{'piloto.json' if funil == 'casa' else 'piloto-acai.json'}"
    if not corpo.get('ativo'):
        p = ler_json(arq, {}) or {}
        p.update({'ativo': False, 'status': f'desligado às {datetime.now(BRT):%H:%M}'})
        gravar_json(arq, p)
        return 200, {'ok': True}
    if not os.path.exists(f'{MEU}/sessoes/ml.json'):
        return 400, {'erro': 'conecte o Mercado Livre em Conexões primeiro'}
    horas = max(0.25, min(24.0, float(corpo.get('horas') or 2)))
    p = {'ativo': True, 'funil': funil, 'modo': 'termos' if corpo.get('modo') == 'termos' else 'vende',
         'termos': [str(t)[:60] for t in (corpo.get('termos') or [])][:12],
         'a_cada_min': max(5, min(240, int(corpo.get('a_cada_min') or 15))),
         'desconto_min': max(5, min(90, float(corpo.get('desconto_min') or 30))),
         'sem_repetir_h': 6, 'ate_ts': agora() + horas * 3600, 'ultimo_ts': 0, 'postados': 0,
         'status': f'ligado às {datetime.now(BRT):%H:%M}', 'ligado_em': ts_brt(agora())}
    gravar_json(arq, p)
    log_linha(f"painel: piloto automático ligado ({funil}, a cada {p['a_cada_min']} min por {horas:g} h, desconto >= {p['desconto_min']}%)")
    return 200, {'ok': True, 'piloto': p}


def push_info():
    import subprocess
    try:
        chave = subprocess.run([f'{MEU}/.venv/bin/python', f'{MEU}/push.py', 'chave'], capture_output=True, text=True,
                               timeout=20).stdout.strip()
    except Exception:
        chave = ''
    subs = (ler_json(f'{MEU}/push-assinaturas.json', {'itens': []}) or {}).get('itens', [])
    return {'chave': chave, 'aparelhos': [{'id': x['id'], 'nome': x.get('nome', ''), 'tipos': x.get('tipos', []),
                                           'desde': x.get('desde'), 'ultimo_envio': x.get('ultimo_envio')} for x in subs]}


def post_push(corpo):
    """assinar (com a assinatura do navegador), tipos, remover ou testar."""
    import hashlib
    import subprocess
    arq = f'{MEU}/push-assinaturas.json'
    subs = ler_json(arq, {'itens': []}) or {'itens': []}
    acao = corpo.get('acao')
    tipos = [t for t in (corpo.get('tipos') or []) if t in ('vendas', 'numeros', 'piloto', 'conexoes')]
    if acao == 'assinar':
        a = corpo.get('assinatura') or {}
        if not str(a.get('endpoint', '')).startswith('https://') or not (a.get('keys') or {}).get('p256dh'):
            return 400, {'erro': 'assinatura inválida'}
        sid = hashlib.sha1(a['endpoint'].encode()).hexdigest()[:12]
        subs['itens'] = [x for x in subs['itens'] if x['id'] != sid] + [{
            'id': sid, 'assinatura': a, 'tipos': tipos or ['vendas', 'numeros'], 'nome': str(corpo.get('nome') or '')[:40],
            'desde': ts_brt(agora())}]
    elif acao == 'tipos':
        for x in subs['itens']:
            if x['id'] == corpo.get('id'):
                x['tipos'] = tipos
    elif acao == 'remover':
        subs['itens'] = [x for x in subs['itens'] if x['id'] != corpo.get('id')]
    elif acao == 'testar':
        r = subprocess.run([f'{MEU}/.venv/bin/python', f'{MEU}/push.py', 'enviar', 'teste', 'Teste do Conferidos',
                            'Se você está vendo isto, as notificações estão funcionando.', '/'],
                           capture_output=True, text=True, timeout=60)
        return 200, {'ok': True, 'enviados': (r.stdout or '0').strip()}
    else:
        return 400, {'erro': 'ação desconhecida'}
    gravar_json(arq, subs)
    os.chmod(arq, 0o600)
    return 200, {'ok': True}


def post_link(corpo):
    """Prévia de um link colado (meli.la de outra pessoa, página do ML ou da Amazon) para postar com o nosso link."""
    import subprocess
    url = str(corpo.get('url') or '').strip()[:500]
    if not url:
        return 400, {'erro': 'cole um link'}
    r = subprocess.run(['python3', f'{MEU}/link_info.py', url], capture_output=True, text=True, timeout=60)
    try:
        return 200, json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return 200, {'ok': False, 'erro': 'não consegui ler esse link'}


def post_garimpar(corpo):
    import importlib
    import garimpo_painel
    importlib.reload(garimpo_painel)
    termos = [str(t)[:60] for t in (corpo.get('termos') or []) if str(t).strip()][:12]
    if not termos:
        return 400, {'erro': 'escolha pelo menos um produto'}
    loja = corpo.get('loja') if corpo.get('loja') in ('ml', 'amazon') else 'ambas'  # 11/12: escolher a loja
    if loja != 'amazon' and not os.path.exists(f'{MEU}/sessoes/ml.json'):
        return 400, {'erro': 'conecte o Mercado Livre em Conexões primeiro'}
    r = garimpo_painel.garimpar(termos, float(corpo.get('desconto_min') or 30), float(corpo.get('preco_min') or 0),
                                int(corpo.get('por_termo') or 10), mostrar_abaixo=True,
                                amazon=loja != 'ml', ml=loja != 'amazon')
    log_linha(f"painel: garimpo na hora ({', '.join(termos)[:80]}, desconto >= {corpo.get('desconto_min')}%): {len(r['itens'])} achados")
    return 200, r


def agenda(q):
    """08/12 Julio: "posta todos esses nas próximas horas e posta perfumes todos os dias, avisa a dash". Posts com
    horário (agenda-posts.json, posta_agenda.py a cada 5 min) e o perfume diário (Amazon pelo posta_perfume.py às
    12h30/19h30, ML pelo perfume_ml.py às 12h40/19h40)."""
    ag = ler_json(f'{MEU}/agenda-posts.json', {'itens': []}) or {'itens': []}
    itens = sorted(ag.get('itens', []), key=lambda x: x.get('quando', ''))
    perf = []
    for x in todos_posts()[::-1]:
        if len(perf) >= 8:
            break
        if re.search(r'perfum|lattafa|eau de (parfum|toilette)|edp|edt', x.get('nome') or '', re.I):
            perf.append({'data': x['data'], 'nome': x['nome'], 'por': x.get('por'), 'loja': x.get('loja')})
    ml = ler_json(f'{MEU}/perfume-ml.json', {}) or {}
    return {'itens': [{k: v for k, v in x.items() if k not in ('url_conferir',)} for x in itens][-60:],
            'perfume': {'amazon': {'ativo': os.path.exists('/etc/cron.d/perfume-diario'), 'horarios': ['12:30', '19:30'], 'qtd': 2},
                        'ml': {'ativo': os.path.exists('/etc/cron.d/perfume-ml'), 'horarios': ['12:40', '19:40'], 'qtd': 1,
                               'rodada': ml.get('rodada'), 'ultimo': ml.get('ultimo')},
                        'ultimos': perf}}


ROTAS_GET.update({'/anuncios-meta': anuncios_meta, '/roi-dia': roi_dia, '/agenda': agenda})
ROTAS_GET.update({'/piloto': lambda q: piloto_estado()})
ROTAS_GET.update({'/push': lambda q: push_info()})
ROTAS_GET.update({'/garimpo': lambda q: ler_json(f'{MEU}/garimpo.json', {'itens': []})})
ROTAS_GET.update({'/conexoes': lambda q: conexoes(), '/whatsapp': lambda q: whatsapp(), '/whatsapp-qr': whatsapp_qr})
ROTAS_POST = {'/acao': post_acao, '/favorito': post_favorito, '/comissoes': post_comissoes, '/gasto': post_gasto,
              '/conexao': post_conexao, '/whatsapp': post_whatsapp, '/garimpar': post_garimpar,
              '/piloto': post_piloto, '/push': post_push, '/link': post_link,
              '/cancelar': post_cancelar, '/interagir': post_interagir, '/waha-evento': post_waha_evento}


class H(BaseHTTPRequestHandler):
    server_version = 'painel-api'

    def log_message(self, *a):
        pass

    def _ok_token(self):
        rec = self.headers.get('Authorization', '').removeprefix('Bearer ').strip()
        return bool(TOKEN) and hmac.compare_digest(rec, TOKEN)

    def _resp(self, cod, dados):
        b = json.dumps(dados, ensure_ascii=False, default=str).encode()
        self.send_response(cod)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == '/ping':
            return self._resp(200, {'ok': True})
        if not self._ok_token():
            return self._resp(401, {'erro': 'token'})
        f = ROTAS_GET.get(u.path)
        if not f:
            return self._resp(404, {'erro': 'rota'})
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            self._resp(200, f(q))
        except Exception as e:
            self._resp(500, {'erro': f'{type(e).__name__}: {e}'})

    def do_POST(self):
        u = urlparse(self.path)
        if not self._ok_token():
            return self._resp(401, {'erro': 'token'})
        f = ROTAS_POST.get(u.path)
        if not f:
            return self._resp(404, {'erro': 'rota'})
        n = int(self.headers.get('Content-Length') or 0)
        if n > 8_000_000:
            return self._resp(413, {'erro': 'grande demais'})
        try:
            corpo = json.loads(self.rfile.read(n) or b'{}')
            cod, d = f(corpo)
            self._resp(cod, d)
        except Exception as e:
            self._resp(500, {'erro': f'{type(e).__name__}: {e}'})


if __name__ == '__main__':
    if not TOKEN:
        raise SystemExit('falta PAINEL_API_TOKEN em /root/painel-dash/.env')
    # aquece os caches antes de atender
    todos_posts(); todo_espelho(); MEMBROS.ler(); ENTRADAS.ler()
    def _aquecer():
        # 30/11: Anúncios de 30 dias leva ~13 s na Meta; o servidor recalcula antes do cache vencer, sem ninguém esperar
        while True:
            for per in ('7d', '30d', 'hoje'):
                try:
                    q = {'periodo': per}
                    cfg = meta_cfg()
                    if cfg:
                        a_, b_, i_, f_ = _janela_dias(q)
                        _ADS_CACHE[(a_, b_, '')] = (agora(), _anuncios_meta(q, cfg, a_, b_, i_, f_))
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(100)
    threading.Thread(target=_aquecer, daemon=True).start()
    ThreadingHTTPServer(('127.0.0.1', PORTA), H).serve_forever()
