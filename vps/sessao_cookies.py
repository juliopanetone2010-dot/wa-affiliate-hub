"""Mantém viva a sessão colada em Conexões (30/11 Julio: "faz isso", renovar sozinho e avisar antes de vencer).

Quando o ML ou a Amazon mandam cookie novo numa resposta (Set-Cookie, por exemplo o nsa_rotok do ML, que vence em 30
dias), guardamos no cookie da sessão em /root/painel-dash/sessoes/<arquivo>.json. Assim a sessão segue como no
navegador, que também troca o cookie a cada visita. Cookie apagado pela loja (valor vazio ou "deleted") não é
gravado: preferimos o antigo e o aviso de sessão caída.

    guardar(arquivo_sessao, resposta)   # resposta = objeto do urlopen (ou HTTPError), lê os Set-Cookie
    vence_ml() -> datetime | None       # data do nsa_rotok (sessão do ML)
"""
import base64
import json
import os
import re
from datetime import datetime, timedelta, timezone

MEU = '/root/painel-dash'
BRT = timezone(timedelta(hours=-3))


def _ler(c):
    try:
        with open(c, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def guardar(arquivo, resposta):
    """Junta os Set-Cookie da resposta no cookie guardado. Nunca levanta erro (é só manutenção)."""
    try:
        heads = resposta.headers.get_all('Set-Cookie') if hasattr(resposta.headers, 'get_all') else []
        if not heads:
            return 0
        caminho = f'{MEU}/sessoes/{arquivo}'
        s = _ler(caminho)
        if not s:
            return 0
        chave = next((k for k in s['headers'] if k.lower() == 'cookie'), None)
        if not chave:
            return 0
        partes = [c.strip() for c in s['headers'][chave].split(';') if '=' in c]
        atual = dict(c.split('=', 1) for c in partes)
        ordem = [c.split('=', 1)[0] for c in partes]
        mudou = 0
        for h in heads:
            nome, _, resto = h.partition('=')
            valor = resto.split(';', 1)[0]
            nome = nome.strip()
            if not nome or not valor or valor.lower() in ('deleted', '""') or 'max-age=0' in h.lower():
                continue
            if atual.get(nome) != valor:
                if nome not in atual:
                    ordem.append(nome)
                atual[nome] = valor
                mudou += 1
        if mudou:
            s['headers'][chave] = '; '.join(f'{n}={atual[n]}' for n in ordem)
            s['renovado'] = datetime.now(BRT).strftime('%Y-%m-%d %H:%M')
            tmp = caminho + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(s, f, ensure_ascii=False, indent=1)
            os.chmod(tmp, 0o600)
            os.replace(tmp, caminho)
        return mudou
    except Exception:  # noqa: BLE001
        return 0


def vence_ml():
    """Validade da sessão do ML: o exp do token nsa_rotok (JWT) guardado no cookie."""
    s = _ler(f'{MEU}/sessoes/ml.json')
    if not s:
        return None
    ck = next((v for k, v in s['headers'].items() if k.lower() == 'cookie'), '')
    m = re.search(r'(?:^|;\s*)nsa_rotok=(eyJ[\w-]+\.([\w-]+)\.[\w-]*)', ck)
    if not m:
        return None
    try:
        p = json.loads(base64.urlsafe_b64decode(m.group(2) + '=='))
        return datetime.fromtimestamp(int(p['exp']), BRT)
    except Exception:  # noqa: BLE001
        return None
