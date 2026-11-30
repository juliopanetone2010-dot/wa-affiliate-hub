"""Quando cada fonte de dinheiro mudou de verdade (30/11 Julio: "vê de quanto em quanto tempo cada um atualiza").

O ML e a Amazon não dizem na resposta a hora em que atualizaram os números. A cada leitura, o coletor chama
registrar(fonte, assinatura): se a assinatura (totais) mudou desde a leitura anterior, anota a hora. Com as
mudanças anotadas a dash mostra o intervalo típico entre atualizações de cada loja.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone

ARQ = '/root/painel-dash/atualizacao.json'
BRT = timezone(timedelta(hours=-3))


def registrar(fonte, assinatura, checa_min):
    try:
        d = json.load(open(ARQ, encoding='utf-8'))
    except Exception:
        d = {}
    x = d.setdefault(fonte, {'mudancas': []})
    agora = time.time()
    x['checa_min'] = checa_min
    x['lido'] = agora
    assinatura = json.dumps(assinatura, sort_keys=True)
    if x.get('assinatura') != assinatura:
        if x.get('assinatura') is not None:
            x['mudancas'] = (x.get('mudancas') or [])[-40:] + [agora]
        x['assinatura'] = assinatura
    tmp = ARQ + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f)
    os.replace(tmp, ARQ)


def resumo():
    try:
        d = json.load(open(ARQ, encoding='utf-8'))
    except Exception:
        d = {}
    out = {}
    for fonte, x in d.items():
        m = x.get('mudancas') or []
        inter = [b - a for a, b in zip(m, m[1:]) if b - a > 120]
        inter.sort()
        out[fonte] = {
            'checa_min': x.get('checa_min'),
            'lido': datetime.fromtimestamp(x['lido'], BRT).strftime('%d/%m %H:%M') if x.get('lido') else None,
            'proxima': datetime.fromtimestamp(x['lido'] + 60 * (x.get('checa_min') or 30), BRT).strftime('%H:%M') if x.get('lido') else None,
            'mudou': datetime.fromtimestamp(m[-1], BRT).strftime('%d/%m %H:%M') if m else None,
            'mudancas_24h': sum(1 for t in m if t > time.time() - 86400),
            'intervalo_tipico_min': round(inter[len(inter) // 2] / 60) if inter else None,
        }
    return out
