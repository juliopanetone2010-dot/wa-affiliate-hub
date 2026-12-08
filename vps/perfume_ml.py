#!/usr/bin/env python3
"""Perfume do Mercado Livre todo dia (08/12 Julio: "posta perfumes todos os dias").

O /root/waha/posta_perfume.py (cron perfume-diario, 12h30 e 19h30) só posta perfume vendido pela Amazon. Os membros
pedem árabe (Lattafa, Asad) e importado (Armani, Invictus, One Million, CH), que estão mais no ML. Este script roda
10 min depois dele: garimpa esses perfumes na Central de Afiliados do ML (preço com Pix e cupom conferidos), pega o de
maior desconto que não saiu nos últimos 7 dias e posta N no Casa pelo painel (card, meli.la).
Uso: python3 perfume_ml.py [N]
"""
import fcntl
import json
import re
import sys
import time
from datetime import datetime, timedelta, timezone

MEU = '/root/painel-dash'
BRT = timezone(timedelta(hours=-3))
TERMOS = ['perfume arabe lattafa', 'asad lattafa', 'perfume arabe masculino', 'perfume arabe feminino',
          'perfume importado masculino', 'perfume importado feminino', 'invictus', 'one million', 'carolina herrera']
FORA = re.compile(r'contratipo|inspirad|decant|amostra|miniatura|bo[dr]y ?splash|kit (de )?amostra|refil|kit \d', re.I)
DESCONTO_MIN = 25
EST = f'{MEU}/perfume-ml.json'


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    sys.argv = ['x']
    sys.path.insert(0, MEU)
    import garimpo_painel as gp
    import painel_executor as p
    est = p.ler(EST, {'postados': {}})
    sete = time.time() - 7 * 86400
    ja = {k for k, t in est.get('postados', {}).items() if t > sete}
    res = gp.garimpar(TERMOS, desconto_min=DESCONTO_MIN, por_termo=4, ignorar_min=7 * 24 * 60)
    itens = [i for i in res.get('itens', []) if 'perfum' in i['nome'].lower() or re.search(r'lattafa|asad|eau de|edp|edt', i['nome'], re.I)]
    itens = [i for i in itens if not FORA.search(i['nome']) and i['chave'] not in ja and i.get('por', 0) >= 60]
    itens.sort(key=lambda i: i.get('desconto') or 0, reverse=True)
    feitos = 0
    for i in itens:
        if feitos >= n:
            break
        ok, det = p.postar_garimpo({**i, 'funil': 'casa', 'origem': 'perfume-ml'}, janela_min=7 * 24 * 60)
        p.r.log(f"painel: perfume do ML {i['nome'][:50]} R$ {i['por']:.2f} ({i.get('desconto')}%) -> {det}")
        if ok:
            est.setdefault('postados', {})[i['chave']] = time.time()
            est['ultimo'] = {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'nome': i['nome'], 'por': i['por'],
                             'desconto': i.get('desconto')}
            feitos += 1
            time.sleep(60)
    est['rodada'] = {'quando': datetime.now(BRT).strftime('%Y-%m-%d %H:%M'), 'achados': len(itens), 'postados': feitos}
    p.gravar(EST, est)


if __name__ == '__main__':
    with open('/tmp/perfume-ml.lock', 'a') as t:
        try:
            fcntl.flock(t, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            sys.exit(0)
        main()
