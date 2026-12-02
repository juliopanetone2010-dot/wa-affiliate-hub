#!/usr/bin/env python3
"""Executa os pedidos dos botões da dash (/root/painel-dash/acoes.jsonl).

30/11 Julio ("Sim, ligar"): liga os botões da dash aos robôs. Não edita os robôs: usa as funções deles
(espelho_grupos._postar_pendente, guardar_pendente, texto_post, card, robo_ofertas.enviar) com as mesmas regras:
- preço da fila é reconferido na loja pelo próprio espelho antes de postar;
- repostar oferta já postada só com preço visto hoje há no máximo 6 h (a regra do casa_rodizio), com "Preço visto às";
- só posta nos nossos grupos (grupos-ids*.json) e só com a sessão do WhatsApp WORKING.

Um processo por funil (o robo_ofertas fixa o funil na importação):
    python3 painel_executor.py              # casa (também cuida de turbo/desacelerar e status dos grupos)
    python3 painel_executor.py --funil acai # mercado
O estado de cada pedido vai para /root/painel-dash/acoes-estado[-funil].json (a API junta com acoes.jsonl).
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

MEU = '/root/painel-dash'
WAHA = '/root/waha'
BRT = timezone(timedelta(hours=-3))
FUNIL = sys.argv[sys.argv.index('--funil') + 1] if '--funil' in sys.argv[1:-1] else 'casa'
SUF = '' if FUNIL == 'casa' else '-' + FUNIL
NOME_FUNIL = {'casa': 'casa', 'acai': 'mercado', 'perfume': 'perfume'}[FUNIL]
ACOES = f'{MEU}/acoes.jsonl'
ESTADO = f'{MEU}/acoes-estado{SUF}.json'  # um por funil (os dois processos rodam ao mesmo tempo)
PRIORIDADE = f'{MEU}/prioridade{SUF}.json'   # itens "pro início" / "enviar pra fila" esperando a vez
RITMO = f'{MEU}/ritmo.json'
VALIDADE_PEDIDO_H = 6

sys.path.insert(0, WAHA)
_argv, sys.argv = sys.argv, ['espelho', '--funil', FUNIL]
import espelho_grupos as eg  # noqa: E402
sys.argv = _argv
r = eg.r
from card_oferta import card  # noqa: E402


def agora():
    return datetime.now(BRT)


def ler(caminho, padrao):
    try:
        with open(caminho, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return padrao


def gravar(caminho, dados):
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)


@contextmanager
def trava(caminho, espera=90):
    """flock com espera (o cron do espelho usa flock -n: enquanto seguramos, ele pula a rodada)."""
    f = open(caminho, 'a')
    fim = time.time() + espera
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if time.time() > fim:
                f.close()
                raise TimeoutError(caminho)
            time.sleep(2)
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


def travas_fila():
    """A trava do postar_pendente (robô e espelho postam da fila só com ela). A rodada do espelho segura
    /tmp/espelho.lock quase o minuto inteiro, então não esperamos por ela: o guardar_pendente dela relê o arquivo a
    cada item e, no fim do postar_da_fila, relemos a fila antes de devolver os outros itens (nada se perde)."""
    return trava('/tmp/espelho_postar.lock')


CANCELADOS = f'{MEU}/acoes-canceladas.json'  # 30/11 Julio: "coloca opção de apagar" (pedido inteiro ou um item)


def cancelados():
    return ler(CANCELADOS, {})


def item_cancelado(canc, aid, chave):
    return aid in canc or f'{aid}:{chave}' in canc


def marcar(estado, aid, status, detalhe=''):
    estado[aid] = {'status': status, 'detalhe': detalhe[:300], 'quando': agora().strftime('%Y-%m-%d %H:%M')}
    r.log(f'painel: pedido {aid} {status}{": " + detalhe[:120] if detalhe else ""}')


def funil_do_item(i):
    f = (i.get('funil') or 'casa').lower()
    return {'mercado': 'acai', 'acai': 'acai', 'perfume': 'perfume'}.get(f, 'casa')


def nossos_grupos():
    out = {}
    for nome in os.listdir(WAHA):
        if nome.startswith('grupos-ids') and nome.endswith('.json'):
            for g in ler(os.path.join(WAHA, nome), []) or []:
                if str(g.get('id', '')).endswith('@g.us'):
                    out[g['id']] = g
    return out


# ------------------------------------------------------------------ fila do espelho
def pend():
    return r.ler_json(eg.PEND, {'itens': []}).get('itens', [])


def achar_na_fila(itens, i):
    url = i.get('url') or ''
    chave = (i.get('chave') or '').upper()
    for x in itens:
        if url and x.get('url') == url:
            return x
        if chave and chave in {str(x.get('pid') or '').upper(), str(x.get('asin') or '').upper()}:
            return x
    return None


def ja_postado(url, minutos=24 * 60):
    """Hora em que o mesmo produto saiu nos grupos nos últimos `minutos` (o espelho não repete em 24 h), ou None."""
    if not url:
        return None
    corte = (agora() - timedelta(minutes=minutos)).strftime('%Y-%m-%d %H:%M:%S')
    for x in reversed(r.postadas()[-400:]):
        if x.get('url_produto') == url and (x.get('data_brt') or '') >= corte:
            return x['data_brt']
    return None


def postar_da_fila(alvo):
    """Posta já um item da fila do espelho: o próprio espelho confere o preço na loja e monta card e texto.
    Só o item escolhido fica visível para o espelho nessa rodada; o intervalo entre posts é ignorado."""
    quando = ja_postado(alvo.get('url'))
    if quando:
        return False, (f'já saiu nos grupos em {quando[8:10]}/{quando[5:7]} às {quando[11:16]}; o robô não repete o mesmo '
                       f'produto em 24 h (para repetir, use Postar agora na tela Ofertas postadas)')
    with travas_fila():
        todos = pend()
        x = achar_na_fila(todos, alvo)
        if not x:
            return False, 'saiu da fila (venceu ou já foi postado)'
        x['ts'] = time.time()  # renova a validade de 60 min da fila
        outros = [y for y in todos if y is not x]
        r.gravar_json(eg.PEND, {'itens': [x]}, modo=0o600)
        c = r.config()
        c['ESPELHO_INTERVALO_MIN'] = 0
        c['INTERVALO_MIN'] = 0
        c['ESPELHO_TOPO_NA_HORA'] = False
        try:
            ok = eg._postar_pendente(c)
        finally:
            sobra = r.ler_json(eg.PEND, {'itens': []}).get('itens', [])
            r.gravar_json(eg.PEND, {'itens': sobra + outros}, modo=0o600)
        if ok:
            return True, 'postado pelo espelho com o preço reconferido'
        if sobra:
            return False, 'o espelho não postou agora (preço não bateu, falta meli.la ou loja em pausa); continua na fila'
        return False, 'o espelho descartou na conferência (preço pior na loja ou desconto fraco)'


def colocar_na_fila(i):
    """Sugestão vinda dos concorrentes: entra na fila do espelho pelo mesmo guardar_pendente da rodada."""
    c = r.config()
    loja = i.get('loja') or ''
    mlb = (i.get('mlb') or '').upper()
    asin = (i.get('asin') or '').upper()
    if not mlb and not asin:
        k = (i.get('chave') or '').upper()
        if re.fullmatch(r'MLB\d{5,}', k):
            mlb = k
        elif re.fullmatch(r'[A-Z0-9]{10}', k):
            asin = k
    por = float(i.get('por') or 0)
    if not por:
        return False, 'sem preço do concorrente'
    with travas_fila():
        if mlb:
            res = eg.guardar_pendente(c, 'Mercado Livre', mlb, f'https://www.mercadolivre.com.br/p/{mlb}', i.get('nome', ''),
                                      por, i.get('cupom') or '', 'Painel (Julio)')
            url = f'https://www.mercadolivre.com.br/p/{mlb}'
        elif asin or 'amazon' in loja.lower():
            if not asin:
                return False, 'Amazon sem ASIN'
            res = eg.guardar_pendente(c, 'Amazon', asin, f'https://www.amazon.com.br/dp/{asin}', i.get('nome', ''),
                                      por, i.get('cupom') or '', 'Painel (Julio)')
            url = f'https://www.amazon.com.br/dp/{asin}'
        else:
            return False, 'loja sem afiliado (só ML e Amazon)'
    if res in ('fila do espelho', 'já na fila do espelho'):
        return True, url
    return False, f'o espelho recusou: {res}'


def colocar_garimpo(i):
    """Oferta do garimpo na hora: entra na fila do espelho já com o preço do ML (card "direto", igual ao do perfil
    social), então sai sem esperar outra consulta; o link vira meli.la no publicar()."""
    mlb, item = (i.get('mlb') or '').upper(), (i.get('chave') or '').upper()
    if not mlb or not i.get('por') or not i.get('url'):
        return False, 'oferta do garimpo incompleta'
    c = r.config()
    with travas_fila():
        todos = pend()
        if not any(x.get('url') == i['url'] for x in todos):
            todos.append({'loja': 'Mercado Livre', 'pid': mlb, 'asin': None, 'url': i['url'], 'nome': i.get('nome', ''),
                          'por_post': float(i['por']), 'por': float(i['por']), 'de': float(i.get('de') or 0),
                          'cupom': '', 'grupo': 'Garimpo na hora (painel)',
                          'termo': r.termo_do_nome(c, i.get('nome', '')) or 'achadinho', 'geral': False, 'ps5': False,
                          'ts': time.time(), 'direto': {'item': item, 'pid': mlb, 'nome': i.get('nome', ''),
                                                        'por': float(i['por']), 'de': float(i.get('de') or 0),
                                                        'foto': i.get('foto') or ''}})
            r.gravar_json(eg.PEND, {'itens': todos}, modo=0o600)
    return True, i['url']


def postar_garimpo(i, janela_min=10):
    """30/11 Julio: oferta do garimpo na hora sai direto (preço do ML de segundos atrás), sem a trava de 24 h do espelho;
    só não repete o mesmo produto que saiu nos últimos `janela_min` minutos. O link vira meli.la no publicar()."""
    if not i.get('url') or not i.get('por'):
        return False, 'oferta do garimpo incompleta'
    quando = ja_postado(i['url'], janela_min)
    if quando:
        return False, f'já saiu às {quando[11:16]} (menos de {janela_min} min)'
    c = r.config()
    if not r.na_janela(c, agora()):
        return False, 'fora do horário de postar do robô'
    if r.status_sessao() != 'WORKING':
        return False, 'sessão do WhatsApp fora do ar'
    por, de = float(i['por']), float(i.get('de') or 0)
    loja = 'Amazon' if 'amazon.' in i['url'] else 'Mercado Livre'
    if loja == 'Amazon':
        link = i['url'].split('?')[0] + '?tag=' + (c.get('TAG_AMAZON') or 'conferidosgrupo-20')
    else:
        af = c.get('ML_AFILIADO_PARAMS') or 'matt_word=juliopanetone2010&matt_tool=29326156'
        link = f"{i['url']}?{af}"
    pix = bool(i.get('pix'))
    if i.get('preco_pix') and float(i['preco_pix']) < por:  # sempre o menor preço (30/11 Julio)
        por, pix = float(i['preco_pix']), True
    cupom = str(i.get('cupom') or '').strip()[:30]
    # 01/12 Julio: sempre o menor preço, com cupom e Pix, conferido: cupom visto no MESMO produto em 24 h e preço do
    # post do concorrente fechando com o nosso (garimpo_painel.preco_com_cupom). Vale para garimpo, enquete,
    # tapa-buraco, foco-ar e Postar link.
    try:
        import garimpo_painel as gp
        v = gp.cupom_do_item(i.get('chave'), i.get('mlb'), i.get('asin'))
        pc = gp.preco_com_cupom(v, por) if v else None
        if pc:
            por, cupom = pc, v['codigo']
            r.log(f"painel: {i.get('chave') or i.get('mlb')} sai com o cupom {cupom} visto no {v['onde']} ({v['quando']}): R$ {pc:.2f}")
    except Exception:  # noqa: BLE001
        pass
    texto = eg.texto_post(loja, i.get('nome', ''), por, de, cupom, link, pix)
    reg = {'loja': loja, 'fonte': 'link-painel' if i.get('via_link') else 'garimpo-painel', 'asin': i.get('asin'), 'termo': r.termo_do_nome(c, i.get('nome', '')) or 'achadinho',
           'url_produto': i['url'], 'link': link, 'nome': i.get('nome', ''), 'de': de or por, 'por': por, 'pix': pix,
           'desconto_pct': round(100 * (de - por) / de, 1) if de > por else 0, 'cupom': cupom or None, 'pid': i.get('mlb'),
           'preco_visto_brt': agora().strftime('%Y-%m-%d %H:%M'), 'reconferido_api': False,
           'regra': '30/11 Julio: garimpo na hora pela dash (preço da Central de Afiliados do ML na hora do post)'}
    ok = r.publicar(c, reg, texto, i.get('foto') or '', i.get('mlb') or i.get('chave') or 'garimpo')
    return (True, 'postado nos grupos') if ok else (False, 'o robô não conseguiu postar (sem foto, link curto recusado ou WhatsApp)')


def ajustar_intervalo(params):
    """Intervalo escolhido na dash: espelho (ESPELHO_INTERVALO_MIN) e garimpo do robô (ROBO_PREENCHE_MIN), por funil."""
    arq = {'casa': 'robo-config.json', 'mercado': 'robo-config-acai.json', 'acai': 'robo-config-acai.json'}.get(params.get('funil'))
    if not arq:
        return False, 'funil inválido'
    caminho = f'{WAHA}/{arq}'
    c = ler(caminho, None)
    if not c:
        return False, 'config não encontrada'
    feito = []
    rit = ler(RITMO, {})
    # espelho: mínimo entre posts; robô: entra garimpando quando o grupo fica esse tempo sem post (ROBO_PREENCHE_MIN)
    for chave, campo, lo, hi in (('espelho_min', 'ESPELHO_INTERVALO_MIN', 1, 120), ('robo_min', 'ROBO_PREENCHE_MIN', 2, 240)):
        if params.get(chave) in (None, ''):
            continue
        v = max(lo, min(hi, int(float(params[chave]))))
        antes = c.get(campo)
        c[campo] = v
        feito.append(f'{campo} {antes}→{v}')
        if campo == 'ESPELHO_INTERVALO_MIN':
            rit[arq] = {'base': v, 'modo': 'normal'}
    c['_30_11_PAINEL_INTERVALO'] = f"30/11 Julio pela dash ({agora():%d/%m %H:%M}): {'; '.join(feito)}"
    tmp = caminho + '.painel.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)
    gravar(RITMO, rit)
    return True, f"{params.get('funil')}: " + '; '.join(feito)


def ajustar_espelho_grupo(params):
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
        return False, f"{nome} não está no espelho do {params.get('funil')}"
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


PILOTO = f'{MEU}/piloto{SUF}.json'


def rodar_piloto():
    """Piloto automático (30/11 Julio: "postar nos próximos minutos ou horas o que a gente costuma vender"): a cada
    `a_cada_min`, até `ate_ts`, garimpa (as categorias que mais vendem, ou os produtos escolhidos) e posta a melhor
    oferta que não saiu nas últimas `sem_repetir_h` horas."""
    p = ler(PILOTO, None)
    if not p or not p.get('ativo'):
        return
    if time.time() > p.get('ate_ts', 0):
        p['ativo'] = False
        p['status'] = f'terminou às {agora():%H:%M}'
        gravar(PILOTO, p)
        return
    if time.time() - p.get('ultimo_ts', 0) < float(p.get('a_cada_min', 15)) * 60 - 20:
        return
    p['ultimo_ts'] = time.time()
    gravar(PILOTO, p)
    sys.path.insert(0, MEU)
    import garimpo_painel as gp
    if p.get('modo') == 'vende':
        # 30/11: no funil do grupo fitness (#23) "o que costuma vender" = os termos de fitness (as vendas da conta são de casa)
        termos = TERMOS_TAPA['acai'][:6] if FUNIL == 'acai' else gp.termos_que_vendem(6)
    else:
        termos = p.get('termos') or []
    try:
        res = gp.garimpar(termos, float(p.get('desconto_min', 30)), 0, 6, ignorar_min=10)
    except Exception as e:  # noqa: BLE001
        p['status'] = f'{agora():%H:%M} garimpo falhou: {str(e)[:80]}'
        gravar(PILOTO, p)
        return
    rec = gp.postados_recentes(int(float(p.get('sem_repetir_h', 6)) * 60))
    candidatos = [x for x in res['itens'] if x['url'] not in rec]
    if not candidatos:
        p['status'] = f'{agora():%H:%M} nada novo com {p.get("desconto_min")}% ou mais'
        gravar(PILOTO, p)
        return
    x = candidatos[0]
    ok, det = postar_garimpo({**x, 'funil': p.get('funil', 'casa')}, 10)
    p['status'] = f'{agora():%H:%M} {"postou" if ok else "não postou"}: {x["nome"][:50]} ({x["desconto"]:.0f}%){"" if ok else " · " + det}'
    p['postados'] = int(p.get('postados', 0)) + (1 if ok else 0)
    gravar(PILOTO, p)


def excluir_da_fila(i):
    with travas_fila():
        todos = pend()
        x = achar_na_fila(todos, i)
        if not x:
            return False, 'não estava na fila'
        todos.remove(x)
        r.gravar_json(eg.PEND, {'itens': todos}, modo=0o600)
    return True, 'tirado da fila'


# ------------------------------------------------------------------ repostar oferta já postada
def registro_postado(i):
    """A linha de ofertas-postadas*.jsonl desse produto, a mais recente."""
    arq = r.POSTADAS
    chave = (i.get('chave') or '').upper()
    link = i.get('link') or ''
    url = i.get('url') or ''
    achado = None
    with open(arq, encoding='utf-8') as f:
        for l in f:
            try:
                x = json.loads(l)
            except Exception:
                continue
            if not x.get('afiliado') or not x.get('foto'):
                continue
            if (link and x.get('link') == link) or (url and x.get('url_produto') == url) or \
                    (chave and chave in (str(x.get('url_produto') or '') + str(x.get('asin') or '') + str(x.get('pid') or '')).upper().replace('-', '')):
                achado = x
    return achado


def repostar(i, destinos=None):
    """Mesmo jeito do casa_rodizio: card + texto do espelho com "Preço visto às HH:MM". Só preço visto hoje, até 6 h."""
    x = registro_postado(i)
    if not x:
        return False, 'não achei a oferta com foto no histórico'
    if not re.search(r'tag=conferidosgrupo-20|meli\.la|juliopanetone2010', x.get('link') or ''):
        return False, 'link não é o nosso de afiliado'
    v = x.get('preco_visto_brt') or x.get('data_brt') or ''
    a = agora()
    if v[:10] != a.strftime('%Y-%m-%d') or v[:16] < (a - timedelta(hours=6)).strftime('%Y-%m-%d %H:%M'):
        return False, f'preço visto em {v[8:10]}/{v[5:7]} {v[11:16]}: mais de 6 h, não reposto sem reconferir'
    if not x.get('por'):
        return False, 'sem preço'
    if not r.na_janela(r.config(), a):
        return False, 'fora do horário de postar do robô'
    gs = nossos_grupos()
    if destinos:
        alvo = [g for g in destinos if g in gs]
    else:
        alvo = [g['id'] for g in r.grupos(todos=True)]
    if not alvo:
        return False, 'nenhum grupo nosso escolhido'
    if r.status_sessao() != 'WORKING':
        return False, 'sessão do WhatsApp fora do ar'
    por, de = float(x['por']), float(x.get('de') or x['por'])
    dados = urllib.request.urlopen(urllib.request.Request(x['foto'], headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read()
    cup = (x.get('cupom') or {}).get('valor') if isinstance(x.get('cupom'), dict) else (x.get('cupom') or '')
    img = card(dados, x['nome'], de, por, x['loja'], '', '', r.config().get('CARD_ESTILO', 'amarelo'))
    texto = eg.texto_post(x['loja'], x['nome'], por, de, cup or '', x['link'], bool(x.get('pix')))
    texto = texto.replace('Preço de agora, pode acabar a qualquer momento', f'Preço visto às {v[11:16]}, pode mudar a qualquer momento')
    envios = []
    for n, gid in enumerate(alvo):
        if n:
            time.sleep(4)
        try:
            tipo, mid = r.enviar(gid, texto, None, img)
            envios.append({'grupo': gid, 'tipo': tipo, 'id': mid})
        except Exception as e:  # noqa: BLE001
            r.log(f'painel: repost falhou em {gid}: {str(e)[:100]}')
    if not envios:
        return False, 'o WhatsApp recusou o envio'
    reg = {k: val for k, val in x.items() if k not in ('envios', 'texto', 'card_arquivo', 'link_curto', 'codigo')}
    reg.update({'fonte': 'painel', 'data_brt': a.strftime('%Y-%m-%d %H:%M:%S'), 'texto': texto, 'envios': envios,
                'repeticao': True, 'regra': '30/11 Julio: repostado pelo botão da dash (preço visto hoje, até 6 h)'})
    # grava no histórico do funil de cada grupo (o card do casa pode ir para o mercado num "clonar")
    por_arq = {}
    for e in envios:
        f = gs.get(e['grupo'], {}).get('funil', 'casa')
        arq = f'{WAHA}/ofertas-postadas.jsonl' if f == 'casa' else f'{WAHA}/ofertas-postadas-{f}.jsonl'
        por_arq.setdefault(arq, []).append(e)
    for arq, es in por_arq.items():
        with open(arq, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(dict(reg, envios=es), ensure_ascii=False) + '\n')
    return True, f'repostado em {len(envios)} grupo(s)'


# ------------------------------------------------------------------ ritmo e status
def ajustar_ritmo(modo):
    """turbo: intervalo do espelho 30% menor; desacelerar: volta ao normal (ou 30% maior se já estava normal)."""
    rit = ler(RITMO, {})
    feitos = []
    for arq in ('robo-config.json', 'robo-config-acai.json'):
        caminho = f'{WAHA}/{arq}'
        c = ler(caminho, None)
        if not c or 'ESPELHO_INTERVALO_MIN' not in c:
            continue
        info = rit.setdefault(arq, {'base': c['ESPELHO_INTERVALO_MIN'], 'modo': 'normal'})
        base = float(info['base'])
        if modo == 'turbo':
            novo, info['modo'] = max(2, round(base * 0.7)), 'turbo'
        elif info['modo'] == 'turbo':
            novo, info['modo'] = base, 'normal'
        else:
            novo, info['modo'] = round(base * 1.3) or base + 1, 'lento'
        antes = c['ESPELHO_INTERVALO_MIN']
        c['ESPELHO_INTERVALO_MIN'] = int(novo) if float(novo).is_integer() else novo
        c['_30_11_PAINEL_RITMO'] = (f'30/11 Julio (botão {modo} da dash): ESPELHO_INTERVALO_MIN {antes} -> '
                                    f'{c["ESPELHO_INTERVALO_MIN"]}; normal = {info["base"]}')
        tmp = caminho + '.painel.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(c, f, ensure_ascii=False, indent=1)
        os.replace(tmp, caminho)
        feitos.append(f'{arq.replace("robo-config", "").strip("-.json") or "casa"}: {antes}→{c["ESPELHO_INTERVALO_MIN"]} min')
    gravar(RITMO, rit)
    return True, '; '.join(feitos)


def status_grupos():
    saidas = []
    for extra in ([], ['mercado']):
        p = subprocess.run(['flock', '-w', '100', '/tmp/grupo_status.lock', 'python3', f'{WAHA}/grupo_status_auto.py', *extra],
                           capture_output=True, text=True, timeout=400)
        saidas.append('ok' if p.returncode == 0 else f'erro {p.returncode}')
    return True, 'status dos grupos rodado (casa ' + saidas[0] + ', mercado ' + saidas[1] + ')'


# ------------------------------------------------------------------ fila de prioridade (pro início / enviar pra fila)
def ultima_post():
    return r.ultima_do_robo(r.postadas())


def rodar_prioridade(estado):
    """1 item por minuto, respeitando o intervalo do espelho do funil (pro início = o próximo a sair)."""
    prio = ler(PRIORIDADE, {'itens': []})
    canc = cancelados()
    antes = len(prio['itens'])
    prio['itens'] = [x for x in prio['itens'] if not item_cancelado(canc, x.get('aid'), x.get('chave'))]
    if len(prio['itens']) != antes:
        gravar(PRIORIDADE, prio)
    if not prio['itens']:
        return
    c = r.config()
    if not r.na_janela(c, agora()):
        return
    ult = ultima_post()
    passo = float(c.get('ESPELHO_INTERVALO_MIN', 3)) * 60
    desde_ult = (agora() - ult).total_seconds() if ult else 1e9
    # 30/11: o que o Julio mandou tem preferência. Sai quando passou o intervalo desde o último post OU quando o item
    # espera há mais de um intervalo (desde que entrou ou desde o último item do painel), com 1 min de folga do post
    # anterior: o espelho não toma a vez para sempre.
    ult_painel = float(prio.get('ultimo_ts') or 0)
    espera = time.time() - max(float(prio['itens'][0].get('ts', 0)), ult_painel)
    if desde_ult < passo and not (espera >= passo and desde_ult >= 60):
        return
    prio['ultimo_ts'] = time.time()
    item = prio['itens'].pop(0)
    gravar(PRIORIDADE, prio)
    if time.time() - item.get('ts', 0) > VALIDADE_PEDIDO_H * 3600:
        marcar(estado, item['aid'], 'vencido', f'{item.get("nome", "")[:60]}: passou de {VALIDADE_PEDIDO_H} h na espera')
        return
    if item['tipo'] == 'garimpo':
        ok, det = postar_garimpo(item)
    elif item['tipo'] == 'fila':
        ok, det = postar_da_fila(item)
    else:
        ok, det = repostar(item)
    marcar(estado, item['aid'], 'feito' if ok else 'recusado', f'{item.get("nome", "")[:60]}: {det}')


# ------------------------------------------------------------------ interagir com o grupo (30/11)
# Julio: "uma aba pra interagir com o grupo, perguntando o que a galera quer comprar ... 2 vezes por dia, postar
# sozinho via servidor, marcar geral e esperar 30 min pra ler, depois ler e postar o que marcaram, tudo sozinho se
# eu deixar a opção interagir ligada". Config em interagir.json (dash), estado por funil em interagir-estado*.json.
INTERAGIR = f'{MEU}/interagir.json'
INTER_ESTADO = f'{MEU}/interagir-estado{SUF}.json'
TEXTO_PADRAO = {
    'casa': '📣 *Pessoal, o que vocês estão procurando pra casa?*\n\nVota na enquete aqui embaixo 👇 Daqui a {espera} '
            'minutos eu garimpo as melhores ofertas do que tiver mais voto e posto aqui no grupo! 🛒',
    # 30/11: o grupo do funil acai virou "Ofertas Fitness | Conferidos #1"
    'acai': '📣 *Pessoal, o que vocês estão procurando pro treino?*\n\nVota na enquete aqui embaixo 👇 Daqui a {espera} minutos eu '
            'garimpo as melhores ofertas do que tiver mais voto e posto aqui no grupo! 💪',
}
# 30/11 Julio: "cria a enquete e vê o que a galera votou ... lê depois de 30 min via servidor". Os grupos são só-admin,
# então a resposta é por enquete (membro vota mesmo com o grupo fechado). Cada opção tem o termo de busca do garimpo.
ENQUETE_PADRAO = {
    'casa': {'pergunta': 'O que você quer que eu procure em oferta agora? Pode marcar mais de uma 👇', 'opcoes': [
        {'nome': '❄️ Ar-condicionado', 'busca': 'ar condicionado split inverter'}, {'nome': '🌀 Ventilador', 'busca': 'ventilador'},
        {'nome': '🍟 Air fryer', 'busca': 'air fryer'}, {'nome': '🧊 Geladeira', 'busca': 'geladeira frost free'},
        {'nome': '🧺 Máquina de lavar', 'busca': 'lavadora de roupas'}, {'nome': '📺 Smart TV', 'busca': 'smart tv'},
        {'nome': '🍳 Panelas', 'busca': 'jogo de panelas'}, {'nome': '🤖 Robô aspirador', 'busca': 'robô aspirador'},
        {'nome': '☕ Cafeteira', 'busca': 'cafeteira'}, {'nome': '🔧 Ferramentas', 'busca': 'parafusadeira'},
        {'nome': '🛏️ Cama e banho', 'busca': 'jogo de lençol'}, {'nome': '📱 Celular', 'busca': 'smartphone'}]},
    'mercado': {'pergunta': 'O que você quer que eu procure em oferta pro treino? Pode marcar mais de uma 👇', 'opcoes': [  # fitness
        {'nome': '🥛 Whey protein', 'busca': 'whey protein'}, {'nome': '💪 Creatina', 'busca': 'creatina'},
        {'nome': '⚡ Pré-treino', 'busca': 'pré treino'}, {'nome': '🍫 Barra de proteína', 'busca': 'barra de proteína'},
        {'nome': '👟 Tênis de corrida', 'busca': 'tênis corrida'}, {'nome': '🩱 Legging e top', 'busca': 'legging fitness'},
        {'nome': '👕 Camiseta dry fit', 'busca': 'camiseta dry fit'}, {'nome': '⌚ Relógio esportivo', 'busca': 'smartwatch'},
        {'nome': '🏋️ Halteres', 'busca': 'halter'}, {'nome': '🥜 Pasta de amendoim', 'busca': 'pasta de amendoim'},
        {'nome': '🥤 Coqueteleira e garrafa', 'busca': 'coqueteleira'}, {'nome': '💊 Vitaminas', 'busca': 'multivitamínico'}]},
}
VOTOS = f'{MEU}/votos.jsonl'
LIXO_RESPOSTA = re.compile(r'https?://|^\W*$|^(ok|blz|vlw|obg|obrigad[oa]|kkk+|haha+|sim|nao|não|bom dia|boa tarde|boa noite|oi|ola|olá|amem|amém)\W*$', re.I)


def interagir_cfg():
    c = ler(INTERAGIR, {})
    return {'ativo': bool(c.get('ativo')), 'horarios': c.get('horarios') or ['11:00', '19:00'],
            'espera_min': int(c.get('espera_min') or 30), 'max_posts': int(c.get('max_posts') or 5),
            'desconto_min': float(c.get('desconto_min') or 20), 'marcar_todos': c.get('marcar_todos', True) is not False,
            'funis': c.get('funis') or {'casa': True, 'mercado': True}, 'textos': c.get('textos') or {},
            'enquetes': c.get('enquetes') or {}}


def _participantes(gid):
    try:
        ps = r.api('GET', f'/api/{r.SESSAO}/groups/{gid}/participants') or []
        # o WAHA (GOWS) devolve cada pessoa em 'JID' (às vezes 'id'); sem isso a menção ia vazia (30/11)
        ids = [(p.get('JID') or p.get('id') or p.get('PhoneNumber')) if isinstance(p, dict) else p for p in ps]
        return sorted({i for i in ids if i})
    except Exception:  # noqa: BLE001
        return []


def _perguntar(cfg, rid, agora_):
    texto = (cfg['textos'].get(NOME_FUNIL) or TEXTO_PADRAO.get(FUNIL, TEXTO_PADRAO['casa'])).replace('{espera}', str(cfg['espera_min']))
    enviados = {}
    minimo = int(r.config().get('MIN_MEMBROS_POSTAR') or 0)
    # grupo novo (abaixo do mínimo de membros) não recebe oferta, então também não recebe a pergunta
    for g in [g for g in r.grupos(todos=True) if not minimo or r.membros_do_grupo(g['id']) >= minimo]:
        corpo = {'session': r.SESSAO, 'chatId': g['id'], 'text': texto}
        if cfg['marcar_todos']:
            corpo['mentions'] = _participantes(g['id'])  # marca todo mundo sem escrever os números (menção oculta)
        enq = cfg['enquetes'].get(NOME_FUNIL) or ENQUETE_PADRAO.get(NOME_FUNIL, ENQUETE_PADRAO['casa'])
        try:
            r.api('POST', '/api/sendText', corpo, timeout=60)
            time.sleep(4)
            resp = r.api('POST', '/api/sendPoll', {'session': r.SESSAO, 'chatId': g['id'], 'poll': {
                'name': enq['pergunta'], 'options': [o['nome'] for o in enq['opcoes']][:12], 'multipleAnswers': True}}, timeout=60) or {}
            pid = (resp.get('id') if isinstance(resp, dict) else '') or ''
            enviados[g['id']] = {'nome': g.get('nome', ''), 'msg': pid, 'enquete_id': pid.split('_')[2] if pid.count('_') >= 2 else pid,
                                 'opcoes': enq['opcoes']}
        except Exception as e:  # noqa: BLE001
            enviados[g['id']] = {'nome': g.get('nome', ''), 'erro': str(e)[:150]}
        time.sleep(3)
    r.log(f'painel: interagir {NOME_FUNIL}: pergunta enviada em {sum(1 for x in enviados.values() if "erro" not in x)} grupo(s)')
    return {'id': rid, 'ts': time.time(), 'quando': agora_.strftime('%Y-%m-%d %H:%M'), 'status': 'aguardando',
            'grupos': enviados, 'texto': texto}


def _ler_votos(x):
    """Votos da enquete desta rodada (webhook poll.vote -> votos.jsonl). Vale o último voto de cada pessoa."""
    import collections
    ids = {g.get('enquete_id') for g in x['grupos'].values() if g.get('enquete_id')}
    busca = {}
    for g in x['grupos'].values():
        for o in g.get('opcoes') or []:
            busca[o['nome']] = o['busca']
    ultimo = {}
    try:
        with open(VOTOS, encoding='utf-8') as f:
            for l in f:
                try:
                    v = json.loads(l)
                except Exception:
                    continue
                eid = str(v.get('enquete') or '')
                if v.get('t', 0) < x['ts']:
                    continue
                nucleo = next((i for i in ids if i and i in eid), None)
                if not nucleo:
                    continue
                # 30/11: o mesmo voto chega pelos dois números (31 e 41 estão nos grupos) com ids diferentes
                # (true_/false_); conta pela enquete (núcleo do id) + pessoa, valendo o último voto dela
                ultimo[(nucleo, v.get('quem'))] = v.get('opcoes') or []
    except FileNotFoundError:
        pass
    votos = collections.Counter()
    for ops in ultimo.values():
        for o in ops:
            nome = o.get('name') if isinstance(o, dict) else o
            if nome in busca:
                votos[busca[nome]] += 1
    nomes = {b: n for n, b in busca.items()}
    return votos, [{'opcao': nomes.get(b, b), 'votos': n} for b, n in votos.most_common()], len(ultimo)


def _ler_respostas(x):
    import collections
    import garimpo_painel as gp
    pedidos, quem = collections.Counter(), {}
    respostas = []
    for gid in x['grupos']:
        try:
            msgs = r.api('GET', f'/api/{r.SESSAO}/chats/{gid}/messages?limit=300&downloadMedia=false') or []
        except Exception:  # noqa: BLE001
            continue
        for m in msgs:
            if m.get('fromMe') or float(m.get('timestamp') or 0) < x['ts'] - 5:
                continue
            corpo = (m.get('body') or '').strip()
            if not corpo or len(corpo) > 120 or LIXO_RESPOSTA.search(corpo):
                continue
            termos, _ = gp.entender([corpo[:80]])
            termos = [t for t in termos if 3 <= len(t) <= 40 and not t.isdigit()][:3]
            pessoa = m.get('participant') or m.get('author') or m.get('from')
            for t in termos:
                if (pessoa, t) in quem:
                    continue  # cada pessoa conta 1 vez por produto
                quem[(pessoa, t)] = 1
                pedidos[t] += 1
            if termos:
                respostas.append({'grupo': x['grupos'][gid].get('nome', ''), 'texto': corpo[:80], 'termos': termos})
    return pedidos, respostas


def _responder_e_postar(cfg, x, pedidos):
    import garimpo_painel as gp
    top = [t for t, _ in pedidos.most_common(cfg['max_posts'])]
    x['pedidos'] = pedidos.most_common(15)
    if not top:
        x['status'], x['resultado'] = 'sem votos', 'ninguém votou na enquete'
        return
    # 30/11 Julio: "se votarem no ar pode postar repetido, não tem problema quando é o pessoal votando": vale o melhor
    # desconto mesmo que já tenha saído hoje (só não repete o que saiu nos últimos 10 min)
    # 01/12 Julio: "teve uma que teve mais ar-condicionado e você mandou só 1 ar; pode mandar mais quando tiver mais
    # voto daquele". As vagas (max_posts) se dividem pelos votos: cada item votado leva pelo menos 1, o mais votado
    # leva a parte dele (7 de 11 votos com 5 vagas = 3 ares), até 5 por item. Produtos diferentes, o maior desconto antes.
    total = sum(n for t, n in pedidos.most_common(cfg['max_posts'])) or 1
    vagas = {t: max(1, min(5, int(cfg['max_posts'] * n / total + 0.5))) for t, n in pedidos.most_common(cfg['max_posts'])}
    res = gp.garimpar(top, desconto_min=cfg['desconto_min'], por_termo=max(vagas.values()) + 2, ignorar_min=10)
    escolhidos, vistos = [], set()
    for t in top:
        for it in [i for i in res.get('itens', []) if i.get('termo') == t and i['chave'] not in vistos][:vagas[t]]:
            vistos.add(it['chave'])
            escolhidos.append(it)
    # o que não completou as vagas no desconto da enquete: tenta de novo a partir de 10% (o ar quase nunca passa de 20%
    # no ML) e na Amazon pela API. Ar-condicionado só aparelho de verdade (>= R$ 900, sem peça nem suporte).
    faltam = {t: vagas[t] - sum(1 for i in escolhidos if i['termo'] == t) for t in top}
    faltam = {t: n for t, n in faltam.items() if n > 0}
    if faltam:
        extra = gp.garimpar(list(faltam), desconto_min=10, por_termo=max(faltam.values()) + 3, ignorar_min=10).get('itens', [])
        try:
            extra += garimpo_amazon(list(faltam), 10, por_termo=max(faltam.values()))
        except Exception:  # noqa: BLE001
            pass
        extra.sort(key=lambda i: i.get('desconto') or 0, reverse=True)
        for t, n in faltam.items():
            ar = 'ar condicionado' in gp._sem_acento(t)
            for it in [i for i in extra if i.get('termo') == t and i['chave'] not in vistos and (not ar or i['por'] >= 900)][:n]:
                vistos.add(it['chave'])
                escolhidos.append(it)
    # intercala (ar, parafusadeira, ar, air fryer, ar...) para não sair 3 ares em seguida
    filas = [[i for i in escolhidos if i['termo'] == t] for t in top]
    escolhidos = [f[k] for k in range(max((len(f) for f in filas), default=0)) for f in filas if k < len(f)]
    achou = [i['termo'] for i in escolhidos]
    faltou = [t for t in top if t not in achou]
    aviso = '🗳️ *Resultado da enquete:* ' + ', '.join(f'{p["opcao"]} ({p["votos"]})' for p in x.get('placar', [])[:len(top)]) + '.'
    aviso += ('\n\nAs ofertas saem aqui nos próximos minutos 👇' if escolhidos else '')
    if faltou:
        aviso += f'\n\nAgora não achei desconto bom para: {", ".join(faltou)}. Fico de olho!'
    for gid in x['grupos']:
        try:
            r.api('POST', '/api/sendText', {'session': r.SESSAO, 'chatId': gid, 'text': aviso})
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2)
    prio = ler(PRIORIDADE, {'itens': []})
    for k, i in enumerate(escolhidos):
        prio['itens'].insert(k, {'chave': i['chave'], 'mlb': i.get('mlb'), 'asin': i.get('asin'), 'nome': i['nome'], 'url': i['url'],
                                 'por': i['por'], 'de': i['de'], 'foto': i['foto'], 'funil': NOME_FUNIL, 'origem': 'garimpo',
                                 'pix': bool(i.get('pix')), 'preco_pix': i.get('preco_pix'),
                                 'loja': i.get('loja') or 'Mercado Livre', 'tipo': 'garimpo', 'aid': f'interagir-{x["id"]}', 'ts': time.time()})
    gravar(PRIORIDADE, prio)
    x['status'] = 'feito'
    x['postar'] = [{'termo': i['termo'], 'nome': i['nome'], 'por': i['por'], 'desconto': i['desconto']} for i in escolhidos]
    x['faltou'] = faltou
    r.log(f'painel: interagir {NOME_FUNIL}: pediram {", ".join(top)}; {len(escolhidos)} na frente da fila do painel')


def rodar_interagir():
    cfg = interagir_cfg()
    if not cfg['ativo'] or not cfg['funis'].get(NOME_FUNIL, False):
        return
    est = ler(INTER_ESTADO, {'rodadas': []})
    agora_ = agora()
    c = r.config()
    hoje, hm = agora_.strftime('%Y-%m-%d'), agora_.strftime('%H:%M')
    mudou = False
    for h in cfg['horarios']:
        rid = f'{hoje} {h}'
        fim = (datetime.strptime(h, '%H:%M') + timedelta(minutes=20)).strftime('%H:%M')
        if h <= hm < fim and not any(x['id'] == rid for x in est['rodadas']):
            if not r.na_janela(c, agora_) or r.status_sessao() != 'WORKING':
                continue
            est['rodadas'].append(_perguntar(cfg, rid, agora_))
            mudou = True
    for x in est['rodadas']:
        if x['status'] == 'aguardando' and time.time() - x['ts'] >= cfg['espera_min'] * 60:
            pedidos, placar, pessoas = _ler_votos(x)
            x['placar'], x['votantes'] = placar, pessoas
            _responder_e_postar(cfg, x, pedidos)
            mudou = True
    if mudou:
        est['rodadas'] = est['rodadas'][-30:]
        gravar(INTER_ESTADO, est)


def processar():
    estado = ler(ESTADO, {})
    pedidos = []
    try:
        with open(ACOES, encoding='utf-8') as f:
            for l in f:
                try:
                    pedidos.append(json.loads(l))
                except Exception:
                    pass
    except FileNotFoundError:
        pass
    canc = cancelados()
    for p in pedidos:
        aid = p['id']
        if aid in estado and estado[aid]['status'] not in ('pendente',):
            continue
        if aid in canc:
            if FUNIL == 'casa':
                marcar(estado, aid, 'cancelado', 'apagado na dash antes de rodar')
            continue
        acao = p['acao']
        itens = p.get('itens') or []
        idade_h = (time.time() * 1000 - int(aid)) / 3_600_000
        if idade_h > VALIDADE_PEDIDO_H:
            if FUNIL == 'casa':
                marcar(estado, aid, 'vencido', 'pedido com mais de 6 h')
            continue
        # ações sem item: só o processo do casa
        if acao in ('turbo', 'desacelerar', 'status_grupos', 'intervalo', 'espelho_grupo'):
            if FUNIL != 'casa':
                continue
            if acao == 'intervalo':
                ok, det = ajustar_intervalo(p.get('params') or {})
            elif acao == 'espelho_grupo':
                ok, det = ajustar_espelho_grupo(p.get('params') or {})
            else:
                ok, det = ajustar_ritmo(acao) if acao != 'status_grupos' else status_grupos()
            marcar(estado, aid, 'feito' if ok else 'recusado', det)
            gravar(ESTADO, estado)
            continue
        meus = [i for i in itens if funil_do_item(i) == FUNIL and not item_cancelado(canc, aid, i.get('chave'))]
        if not meus:
            # o pedido é de outro funil (ou de nenhum): o processo do casa marca o que não for de ninguém
            if FUNIL == 'casa' and not any(funil_do_item(i) in ('acai', 'perfume') for i in itens):
                marcar(estado, aid, 'recusado', 'nenhum item selecionado')
            continue
        res = []
        prio = ler(PRIORIDADE, {'itens': []})
        for i in meus:
            origem = i.get('origem') or 'postadas'
            nome = (i.get('nome') or '')[:50]
            try:
                if acao == 'excluir':
                    ok, det = excluir_da_fila(i) if origem == 'fila' else (False, 'só dá para excluir da fila (post enviado fica)')
                elif acao in ('clonar', 'mudar_grupo'):
                    if origem != 'postadas':
                        ok, det = False, 'clonar vale para oferta já postada (a da fila ainda não tem card)'
                    else:
                        ok, det = repostar(i, destinos=p.get('grupos') or [])
                elif acao == 'postar_agora' and origem == 'garimpo':
                    ok, det = postar_garimpo(i)
                elif acao == 'postar_agora':
                    if origem == 'fila':
                        ok, det = postar_da_fila(i)
                    elif origem == 'sugestao':
                        ok, url = colocar_na_fila(i)
                        ok, det = postar_da_fila({**i, 'url': url}) if ok else (False, url)
                    else:
                        ok, det = repostar(i)
                elif acao in ('enviar_fila', 'inicio_fila'):
                    if origem == 'garimpo':
                        ok, url = True, i.get('url')
                    elif origem == 'sugestao':
                        ok, url = colocar_na_fila(i)
                        if ok:
                            i = {**i, 'url': url}
                            origem = 'fila'
                        det = url
                    else:
                        ok = True
                    ja = next((y for y in prio['itens'] if y.get('chave') and y.get('chave') == i.get('chave')), None)
                    saiu = ja_postado(i.get('url'), 60) if ok and origem != 'postadas' else None
                    if ok and saiu:
                        ok, det = False, f'já saiu nos grupos às {saiu[11:16]} (menos de 1 h)'
                    elif ok and ja and acao == 'enviar_fila':
                        ok, det = False, 'repetido: já estava na fila do painel'
                    elif ok:
                        tipo = 'garimpo' if i.get('origem') == 'garimpo' else ('fila' if origem == 'fila' else 'repost')
                        novo = {**i, 'tipo': tipo, 'aid': ja['aid'] if ja else aid, 'ts': ja['ts'] if ja else time.time()}
                        prio['itens'] = [y for y in prio['itens'] if y is not ja]
                        prio['itens'] = [novo] + prio['itens'] if acao == 'inicio_fila' else prio['itens'] + [novo]
                        det = 'na frente da fila' if acao == 'inicio_fila' else 'na fila do painel'
                else:
                    ok, det = False, 'ação não suportada'
            except TimeoutError:
                ok, det = False, 'fila ocupada pelo espelho; tento na próxima rodada'
                res.append((None, nome, det))
                continue
            except Exception as e:  # noqa: BLE001
                ok, det = False, f'erro: {type(e).__name__}: {str(e)[:120]}'
            res.append((ok, nome, det))
        gravar(PRIORIDADE, prio)
        if any(o is None for o, _, _ in res):
            gravar(ESTADO, estado)
            continue  # tenta de novo no próximo minuto
        espera = acao in ('enviar_fila', 'inicio_fila') and any(o for o, _, _ in res)
        status = 'na fila' if espera else ('feito' if all(o for o, _, _ in res) else 'parcial' if any(o for o, _, _ in res) else 'recusado')
        marcar(estado, aid, status, ' · '.join(f'{n}: {d}' for _, n, d in res))
        gravar(ESTADO, estado)
    try:
        rodar_interagir()  # antes da prioridade: os pedidos do grupo entram na frente
    except Exception as e:  # noqa: BLE001
        r.log(f'painel: interagir falhou: {type(e).__name__}: {str(e)[:150]}')
    rodar_prioridade(estado)
    gravar(ESTADO, estado)
    try:
        rodar_piloto()
    except Exception as e:  # noqa: BLE001
        r.log(f'painel: piloto falhou: {type(e).__name__}: {str(e)[:120]}')
    try:
        rodar_tapa_buraco()
    except Exception as e:  # noqa: BLE001
        r.log(f'painel: tapa-buraco falhou: {type(e).__name__}: {str(e)[:120]}')
    try:
        rodar_foco_ar()
    except Exception as e:  # noqa: BLE001
        r.log(f'painel: foco-ar falhou: {type(e).__name__}: {str(e)[:120]}')


# ------------------------------------------------------------------ foco em ar pelo servidor (30/11)
# Antes a tarefa do PC "conferidos-ar-condicionado" garimpava ar no Chrome e chamava posta_ar.py. Julio: "quero que
# funcione tudo a partir do server". Agora o executor do Casa faz o mesmo: a cada 10 min, se o último ar saiu há 10+
# min, garimpa ar no ML pela Central de Afiliados (preço de agora, Pix quando houver) e posta 1, sem repetir aparelho
# em 6 h (regra do posta_ar.py de 26/11). Busca guardada 20 min.
FOCO_AR = f'{MEU}/foco-ar.json'
TERMOS_AR = ['ar condicionado split inverter', 'ar condicionado split 12000 btus', 'ar condicionado split 9000 btus',
             'ar condicionado split 18000 btus']


def rodar_foco_ar():
    """02/12 Julio: "por que não está mandando ar de 5 em 5 min, e quando não der manda ao menos 1 a cada 15?".
    Antes: só ML com 10%+, sem repetir em 6 h, a cada 10 min -> faltava ar e passava horas sem nenhum.
    Agora: a cada `a_cada_min` (5) posta o melhor ar novo (ML ou Amazon, 10%+, não saiu nas últimas 2 h).
    Sem ar novo bom e já `minimo_min` (15) sem nenhum ar: posta o melhor ar com 5%+ que não saiu na última 1 h
    (pode repetir). Conta qualquer ar postado (espelho, robô, enquete), não só os deste foco."""
    if FUNIL != 'casa' or ler(FOCO_AR, {}).get('desligado'):
        return
    c = r.config()
    agora_ = agora()
    if not r.na_janela(c, agora_) or r.status_sessao() != 'WORKING':
        return
    cfg = ler(FOCO_AR, {})
    a_cada = float(cfg.get('a_cada_min') or 5)
    minimo = float(cfg.get('minimo_min') or 15)
    corte2 = (agora_ - timedelta(hours=2)).strftime('%Y-%m-%d %H:%M:%S')
    corte1 = (agora_ - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
    ult_ar, ja2, ja1 = None, set(), set()
    for x in r.postadas()[-600:]:
        if re.search(r"(^|[^a-z])ar[- ]?condicionado|(^|[^a-z])ar cond", (x.get("nome") or ""), re.I):
            d = x.get('data_brt') or ''
            ult_ar = d or ult_ar
            for alvo, corte in ((ja2, corte2), (ja1, corte1)):
                if d >= corte:
                    alvo.update(k for k in (x.get('url_produto'), x.get('pid'), x.get('asin')) if k)
    parado = (agora_ - datetime.strptime(ult_ar, '%Y-%m-%d %H:%M:%S').replace(tzinfo=agora_.tzinfo)).total_seconds() / 60 if ult_ar else 999
    if parado < a_cada:
        return
    est = cfg
    itens = est.get('itens') or []
    if not itens or time.time() - float(est.get('busca_ts') or 0) > 15 * 60:
        import garimpo_painel as gp
        res = gp.garimpar(TERMOS_AR, desconto_min=5, por_termo=8, ignorar_min=30)
        itens = [i for i in res.get('itens', []) if i.get('por', 0) >= 900]  # aparelho de verdade (sem peça/suporte)
        try:
            itens += [i for i in garimpo_amazon(TERMOS_AR[:2], 5, por_termo=5) if i.get('por', 0) >= 900]
        except Exception:  # noqa: BLE001
            pass
        vistos, unicos = set(), []
        for i in sorted(itens, key=lambda i: i.get('desconto') or 0, reverse=True):
            if i['url'] not in vistos:
                vistos.add(i['url'])
                unicos.append(i)
        est = {**est, 'busca_ts': time.time(), 'itens': unicos[:40]}
        itens = est['itens']
    falhou = {k: t for k, t in (est.get('falhou') or {}).items() if time.time() - t < 2 * 3600}

    def _ja(i, conj):
        return i['url'] in conj or i.get('mlb') in conj or i.get('chave') in conj or i.get('asin') in conj

    # 1º: ar novo bom (10%+, fora das últimas 2 h); 2º, só se já passou do mínimo: 5%+, fora da última 1 h
    candidatos = [i for i in itens if (i.get('desconto') or 0) >= 10 and not _ja(i, ja2) and i['url'] not in falhou]
    if not candidatos and parado >= minimo:
        candidatos = [i for i in itens if not _ja(i, ja1) and i['url'] not in falhou]
    for i in candidatos[:3]:
        ok, det = postar_garimpo({**i, 'funil': 'casa'}, janela_min=60)
        if not ok:
            falhou[i['url']] = time.time()  # sem foto boa etc.: não insiste por 2 h
        r.log(f'painel: foco-ar (servidor, {parado:.0f} min sem ar): {i["nome"][:50]} R$ {i["por"]:.2f} ({i.get("desconto")}%) -> {det}')
        if ok:
            est['postados'] = int(est.get('postados') or 0) + 1
            break
    est['falhou'] = falhou
    est['a_cada_min'], est['minimo_min'] = a_cada, minimo
    gravar(FOCO_AR, est)


# ------------------------------------------------------------------ tapa-buraco (30/11)
# Julio: "por que às vezes tem delay entre as ofertas de mais tempo, sendo que coloquei de 3 em 3?". O Mercado fica
# 10-20 min sem post quando o espelho e o robô não acham oferta (e a Amazon está em pausa). Quando o funil passa do
# dobro do intervalo sem postar e a fila do painel está vazia, garimpa no ML (preço de agora, Central de Afiliados) os
# produtos do nicho com bom desconto que não saíram nas últimas 24 h e posta um. Resultado da busca guardado 20 min.
TAPA = f'{MEU}/tapa-buraco{SUF}.json'
TERMOS_TAPA = {
    # 30/11 Julio: o Mercado #1 virou Ofertas Fitness (antes: café, sabão, amaciante, papel higiênico... backup em /root/waha/bak-fitness-3011/)
    'acai': ['whey protein', 'creatina', 'pré treino', 'tênis corrida', 'legging fitness', 'top fitness',
             'coqueteleira', 'smartwatch', 'barra de proteína', 'pasta de amendoim', 'halter', 'camiseta dry fit'],
    'casa': ['ar condicionado split inverter', 'air fryer', 'ventilador', 'jogo de panelas', 'aspirador de pó',
             'cafeteira', 'liquidificador', 'smart tv', 'geladeira frost free', 'lavadora de alta pressão', 'parafusadeira'],
}


def garimpo_amazon(termos, desconto_min, por_termo=3):
    """01/12 Julio: "no grupo de fitness só tá enviando Mercado Livre, vê se tem Amazon pra enviar também". Os
    concorrentes de fitness postam pouca Amazon com ASIN; aqui o tapa-buraco garimpa a Amazon pela Creators API
    (busca por palavra + preço/"de"/estoque do get_items). Só em estoque, com "de" e desconto >= desconto_min."""
    import amazon_api
    import garimpo_painel as gp
    sys.path.insert(0, WAHA)
    out = []
    for t in termos:
        try:
            achados = [x for x in amazon_api.search_items(t, n=10) if x.get('asin') and gp.relevante(t, x.get('nome', ''))]
            info, _ = amazon_api.get_items([x['asin'] for x in achados][:10]) if achados else ({}, None)
        except Exception as e:  # noqa: BLE001
            r.log(f'painel: tapa-buraco Amazon falhou em "{t}" ({str(e)[:60]})')
            continue
        bons = []
        for a, y in (info or {}).items():
            por, de = float(y.get('por') or 0), float(y.get('de') or 0)
            if y.get('estoque') != 'IN_STOCK' or not por or de <= por:
                continue
            desc = 100 * (de - por) / de
            if desc < desconto_min:
                continue
            foto = re.sub(r'\._[A-Z]{2}\d+_\.', '._SL1500_.', y.get('foto') or '')
            bons.append({'url': f'https://www.amazon.com.br/dp/{a}', 'asin': a, 'chave': a, 'nome': y.get('nome', ''),
                         'por': round(por, 2), 'de': round(de, 2), 'desconto': round(desc, 1), 'foto': foto,
                         'loja': 'Amazon', 'termo': t})
        bons.sort(key=lambda x: x['desconto'], reverse=True)
        out += bons[:por_termo]
    return out


def rodar_tapa_buraco():
    if FUNIL not in TERMOS_TAPA or ler(TAPA, {}).get('desligado'):
        return
    c = r.config()
    agora_ = agora()
    if not r.na_janela(c, agora_) or r.status_sessao() != 'WORKING':
        return
    if (ler(PRIORIDADE, {'itens': []}).get('itens')):
        return  # a fila do painel já vai preencher
    passo = float(c.get('ESPELHO_INTERVALO_MIN') or 3)
    ult = ultima_post()
    parado = (agora_ - ult).total_seconds() / 60 if ult else 999
    if parado < max(2 * passo, 5):
        return
    est = ler(TAPA, {})
    itens = est.get('itens') or []
    if not itens or time.time() - float(est.get('busca_ts') or 0) > 20 * 60:
        import random
        import garimpo_painel as gp
        termos = random.sample(TERMOS_TAPA[FUNIL], min(5, len(TERMOS_TAPA[FUNIL])))
        res = gp.garimpar(termos, desconto_min=max(25.0, float(c.get('DESCONTO_MIN') or 25)), por_termo=3, ignorar_min=24 * 60)
        itens = [i for i in res.get('itens', []) if not i.get('postado_em')]
        itens.sort(key=lambda i: (i.get('desconto') or 0), reverse=True)
        if FUNIL == 'acai':  # 01/12: Fitness também com Amazon, intercalada com o ML (ML, Amazon, ML, Amazon...)
            amz = [i for i in garimpo_amazon(termos, max(25.0, float(c.get('DESCONTO_MIN') or 25))) if not ja_postado(i['url'], 24 * 60)]
            mistura = []
            for k in range(max(len(itens), len(amz))):
                mistura += ([amz[k]] if k < len(amz) else []) + ([itens[k]] if k < len(itens) else [])
            itens = mistura
        est = {'busca_ts': time.time(), 'termos': termos, 'itens': itens[:15]}
    while itens:
        i = itens.pop(0)
        if ja_postado(i['url'], 24 * 60):
            continue
        ok, det = postar_garimpo({**i, 'funil': NOME_FUNIL}, janela_min=24 * 60)
        r.log(f'painel: tapa-buraco {NOME_FUNIL} ({parado:.0f} min sem post): {i["nome"][:50]} -> {det}')
        if ok:
            est['postados'] = int(est.get('postados') or 0) + 1
            break
    est['itens'] = itens
    gravar(TAPA, est)


if __name__ == '__main__':
    with open(f'/tmp/painel-executor{SUF}.lock', 'a') as _t:
        try:
            fcntl.flock(_t, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            sys.exit(0)
        processar()
