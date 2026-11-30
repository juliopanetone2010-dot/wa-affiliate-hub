"""Liga o encurtador oficial (meli.la / amzn.to) no publicar() do robo_ofertas.py. Idempotente; backup antes."""
import shutil
import sys

ARQ = '/root/waha/robo_ofertas.py'
s = open(ARQ, encoding='utf-8').read()
if 'encurtador as _enc' in s:
    print('já aplicado')
    sys.exit(0)
shutil.copy(ARQ, ARQ + '.antes-encurtar-3011')

ANTES_LC = '''def link_curto(c, reg, chave):
    """09/11 (pedido do Julio via gestor): cada oferta sai com grupo.conferidos.com/o/<código>, que anota o clique e
    redireciona para o link de afiliado. Se der erro, a oferta sai com o link direto."""
'''
NOVO_LC = ANTES_LC + '''    # 30/11 Julio ("os produtos que vc posta tem que ser encurtados do meli e amazon"): link curto oficial (meli.la /
    # amzn.to) gerado no servidor com a sessão que ele conecta na dash (/root/painel-dash/encurtador.py). Sessão nunca
    # conectada: segue como antes. Conectada mas falhou e links.json so_curto: a oferta não sai (('bloquear', motivo)).
    try:
        sys.path.insert(0, '/root/painel-dash')
        import encurtador as _enc
        _loja = _enc.loja_de(reg.get('link'))
        if _loja:
            _curto = _enc.encurtar(reg['link'])
            if _curto:
                return 'oficial', _curto
            if _enc.config().get('so_curto', True) and os.path.exists(f'/root/painel-dash/sessoes/{_loja}.json'):
                return 'bloquear', f'sem link curto {_loja} (sessão na dash recusou)'
    except Exception as e:  # noqa: BLE001
        log(f'robô: encurtador falhou ({str(e)[:100]}); segue o fluxo antigo')
'''
assert ANTES_LC in s, 'link_curto mudou; não aplico'
s = s.replace(ANTES_LC, NOVO_LC, 1)

ANTES_PUB = '''    curto = link_curto(c, reg, chave)
    if curto and reg['link'] in texto:
        reg['codigo'], reg['link_curto'] = curto
        texto = texto.replace(reg['link'], reg['link_curto'])
'''
NOVO_PUB = '''    curto = link_curto(c, reg, chave)
    if curto and curto[0] == 'bloquear':
        log(f'robô: {chave} não postado: {curto[1]}')
        return False
    if curto and reg['link'] in texto:
        reg['codigo'], reg['link_curto'] = curto
        texto = texto.replace(reg['link'], reg['link_curto'])
        if curto[0] == 'oficial':  # 30/11: o link curto oficial vira o link do registro (o longo fica guardado)
            reg['link_longo'], reg['link'] = reg['link'], reg['link_curto']
'''
assert ANTES_PUB in s, 'publicar mudou; não aplico'
s = s.replace(ANTES_PUB, NOVO_PUB, 1)
open(ARQ, 'w', encoding='utf-8').write(s)
print('aplicado')
