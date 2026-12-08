#!/usr/bin/env python3
"""Agenda de posts com horário (08/12 Julio: "posta todos esses nas próximas horas ... avisa a dash").

/root/painel-dash/agenda-posts.json = {"itens": [{"id", "quando": "AAAA-MM-DD HH:MM" (Brasília), "funil": "casa",
"url", "nome", "por", "de", "foto", "chave", "mlb", "cupom", "conferir": true|false, "status", "resultado"}]}

Cron a cada 5 min: posta o que já venceu (1 por rodada, para não colar dois posts). Com "conferir", relê o link no
servidor (link_info) na hora e usa o preço de agora; se não conseguir ler ou o preço subiu mais de 5%, não posta.
O post sai pelo mesmo caminho do painel (painel_executor.postar_garimpo: card, meli.la, menor preço conferido).
"""
import fcntl
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

MEU = '/root/painel-dash'
AGENDA = f'{MEU}/agenda-posts.json'
BRT = timezone(timedelta(hours=-3))
sys.path.insert(0, MEU)


def ler():
    try:
        return json.load(open(AGENDA, encoding='utf-8'))
    except Exception:  # noqa: BLE001
        return {'itens': []}


def gravar(d):
    tmp = AGENDA + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, AGENDA)


def main():
    d = ler()
    agora = datetime.now(BRT).strftime('%Y-%m-%d %H:%M')
    vez = next((x for x in sorted(d['itens'], key=lambda x: x['quando'])
                if x.get('status', 'agendado') == 'agendado' and x['quando'] <= agora), None)
    if not vez:
        return
    sys.argv = ['x'] + (['--funil', 'acai'] if vez.get('funil') == 'mercado' else [])
    import painel_executor as p
    item = dict(vez)
    if vez.get('conferir'):
        try:
            import link_info
            info = link_info.info(vez.get('url_conferir') or vez['url'])
        except Exception as e:  # noqa: BLE001
            info = {'ok': False, 'erro': str(e)[:80]}
        if not info.get('ok') or not info.get('por'):
            vez['status'], vez['resultado'] = 'recusado', f"não consegui reconferir o preço agora ({info.get('erro', '')[:60]})"
            gravar(d)
            return
        if float(info['por']) > float(vez['por']) * 1.05:
            vez['status'], vez['resultado'] = 'recusado', f"preço subiu: R$ {vez['por']:.2f} -> R$ {float(info['por']):.2f}"
            gravar(d)
            return
        item.update({k: info[k] for k in ('por', 'de', 'foto', 'pix', 'preco_pix') if info.get(k) is not None})
    ok, det = p.postar_garimpo({**item, 'funil': vez.get('funil', 'casa'), 'origem': 'agenda'}, janela_min=60)
    if not ok and ('fora do horário' in det or 'sessão' in det):
        vez['resultado'] = f'esperando: {det}'  # tenta de novo na próxima rodada
    else:
        vez['status'], vez['resultado'] = ('postado' if ok else 'recusado'), det
        vez['feito'] = datetime.now(BRT).strftime('%Y-%m-%d %H:%M')
        p.r.log(f"painel: agenda {vez['nome'][:50]} -> {det}")
    gravar(d)


if __name__ == '__main__':
    with open('/tmp/posta-agenda.lock', 'a') as t:
        try:
            fcntl.flock(t, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            sys.exit(0)
        main()
