import ast

BASE = r'C:\Users\AdminUser\Documents\GitHub\wa-affiliate-hub\vps'

# ------------------------------------------------------------------ API
p = BASE + r'\painel_api.py'
s = open(p, encoding='utf-8').read()

# 1) motivo do "ignorado"
a = """        r = {'ts': ts, 'data': x.get('quando_brt', ''), 'funil': funil, 'grupo': x.get('grupo', ''),"""
b = """        motivo = x.get('motivo', '')
        dom = (x.get('dominio') or '').lower()
        if not motivo and x.get('situacao') == 'ignorado':
            if dom and not any(k in dom for k in ('mercadoli', 'amazon', 'amzn', 'meli.la')):
                motivo = f"link da {dom.replace('www.', '').split('.')[0].capitalize()}: loja sem afiliado nosso"
            elif not x.get('nome'):
                motivo = 'mensagem sem produto/preço'
            else:
                motivo = 'fora dos nichos do funil'
        r = {'ts': ts, 'data': x.get('quando_brt', ''), 'funil': funil, 'grupo': x.get('grupo', ''),"""
assert a in s
s = s.replace(a, b, 1)
a = """             'situacao': x.get('situacao', ''), 'motivo': x.get('motivo', ''), 'dominio': x.get('dominio', '')}"""
assert a in s
s = s.replace(a, """             'situacao': x.get('situacao', ''), 'motivo': motivo, 'dominio': x.get('dominio', '')}""", 1)

# 2) membros dos grupos concorrentes + o que está configurado no espelho
a = "def em_alta(horas=6, minimo=2, funil=None):"
b = '''_MEMB = {'t': 0, 'dados': {}}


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


def em_alta(horas=6, minimo=2, funil=None):'''
assert a in s
s = s.replace(a, b, 1)

a = """    grupos.sort(key=lambda g: g['msgs'], reverse=True)
    nichos = collections.Counter(e['nicho'] for e in esp if e['nome'])"""
b = """    # membros e chaves do espelho; grupos configurados que não postaram no período também aparecem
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
    nichos = collections.Counter(e['nicho'] for e in esp if e['nome'])"""
assert a in s
s = s.replace(a, b, 1)

# 3) ação nova: espelho_grupo
a = "                 'excluir', 'status_grupos', 'buscar_fotos', 'intervalo'}"
assert a in s
s = s.replace(a, "                 'excluir', 'status_grupos', 'buscar_fotos', 'intervalo', 'espelho_grupo'}", 1)
a = "if k in ('funil', 'espelho_min', 'robo_min')}}"
assert a in s
s = s.replace(a, "if k in ('funil', 'espelho_min', 'robo_min', 'grupo', 'campo', 'valor')}}", 1)
ast.parse(s)
open(p, 'w', encoding='utf-8').write(s)

# ------------------------------------------------------------------ executor
p = BASE + r'\painel_executor.py'
s = open(p, encoding='utf-8').read()
a = "PILOTO = f'{MEU}/piloto{SUF}.json'"
b = '''def ajustar_espelho_grupo(params):
    """Chaves da tela Concorrentes: espelhar (postar), prioridade (ESPELHO_PRIORIDADE_GRUPOS) e passa tudo
    (ESPELHO_TUDO_GRUPOS) de um grupo concorrente, no funil escolhido."""
    arq = {'casa': 'robo-config.json', 'mercado': 'robo-config-acai.json'}.get(params.get('funil'))
    nome, campo, valor = params.get('grupo'), params.get('campo'), bool(params.get('valor'))
    if not arq or not nome or campo not in ('espelhar', 'prioridade', 'tudo'):
        return False, 'pedido inválido'
    caminho = f'{WAHA}/{arq}'
    c = ler(caminho, None)
    g = next((x for x in c.get('ESPELHO_GRUPOS') or [] if isinstance(x, dict) and x.get('nome') == nome), None)
    if not g:
        return False, f'{nome} não está no espelho do {params.get("funil")}'
    if campo == 'espelhar':
        g['postar'] = valor
    else:
        chave = 'ESPELHO_PRIORIDADE_GRUPOS' if campo == 'prioridade' else 'ESPELHO_TUDO_GRUPOS'
        lista = [x for x in (c.get(chave) or []) if x != nome]
        c[chave] = ([nome] + lista) if valor else lista
    c['_30_11_PAINEL_ESPELHO'] = f"{agora():%d/%m %H:%M} Julio pela dash: {nome} {campo}={'sim' if valor else 'não'}"
    tmp = caminho + '.painel.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)
    return True, f"{params.get('funil')}: {nome} · {campo} {'ligado' if valor else 'desligado'}"


PILOTO = f'{MEU}/piloto{SUF}.json\''''
b = b[:-1]  # tira a aspa extra do fim
assert a in s
s = s.replace(a, b, 1)
a = """        if acao in ('turbo', 'desacelerar', 'status_grupos', 'intervalo'):
            if FUNIL != 'casa':
                continue
            if acao == 'intervalo':
                ok, det = ajustar_intervalo(p.get('params') or {})"""
b = """        if acao in ('turbo', 'desacelerar', 'status_grupos', 'intervalo', 'espelho_grupo'):
            if FUNIL != 'casa':
                continue
            if acao == 'intervalo':
                ok, det = ajustar_intervalo(p.get('params') or {})
            elif acao == 'espelho_grupo':
                ok, det = ajustar_espelho_grupo(p.get('params') or {})"""
assert a in s
s = s.replace(a, b, 1)
ast.parse(s)
open(p, 'w', encoding='utf-8').write(s)
print('ok')
