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


def ja_postado(url):
    """Hora em que o mesmo produto saiu nos grupos nas últimas 24 h (o espelho não repete nesse prazo), ou None."""
    if not url:
        return None
    corte = (agora() - timedelta(hours=24)).strftime('%Y-%m-%d %H:%M:%S')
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
    if not prio['itens']:
        return
    c = r.config()
    if not r.na_janela(c, agora()):
        return
    ult = ultima_post()
    if ult and (agora() - ult).total_seconds() < float(c.get('ESPELHO_INTERVALO_MIN', 3)) * 60:
        return
    item = prio['itens'].pop(0)
    gravar(PRIORIDADE, prio)
    if time.time() - item.get('ts', 0) > VALIDADE_PEDIDO_H * 3600:
        marcar(estado, item['aid'], 'vencido', f'{item.get("nome", "")[:60]}: passou de {VALIDADE_PEDIDO_H} h na espera')
        return
    if item['tipo'] == 'fila':
        ok, det = postar_da_fila(item)
    else:
        ok, det = repostar(item)
    marcar(estado, item['aid'], 'feito' if ok else 'recusado', f'{item.get("nome", "")[:60]}: {det}')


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
    for p in pedidos:
        aid = p['id']
        if aid in estado and estado[aid]['status'] not in ('pendente',):
            continue
        acao = p['acao']
        itens = p.get('itens') or []
        idade_h = (time.time() * 1000 - int(aid)) / 3_600_000
        if idade_h > VALIDADE_PEDIDO_H:
            if FUNIL == 'casa':
                marcar(estado, aid, 'vencido', 'pedido com mais de 6 h')
            continue
        # ações sem item: só o processo do casa
        if acao in ('turbo', 'desacelerar', 'status_grupos'):
            if FUNIL != 'casa':
                continue
            ok, det = ajustar_ritmo(acao) if acao != 'status_grupos' else status_grupos()
            marcar(estado, aid, 'feito' if ok else 'recusado', det)
            gravar(ESTADO, estado)
            continue
        meus = [i for i in itens if funil_do_item(i) == FUNIL]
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
                    ok, url = colocar_garimpo(i)
                    ok, det = postar_da_fila({**i, 'url': url}) if ok else (False, url)
                elif acao == 'postar_agora':
                    if origem == 'fila':
                        ok, det = postar_da_fila(i)
                    elif origem == 'sugestao':
                        ok, url = colocar_na_fila(i)
                        ok, det = postar_da_fila({**i, 'url': url}) if ok else (False, url)
                    else:
                        ok, det = repostar(i)
                elif acao in ('enviar_fila', 'inicio_fila'):
                    if origem in ('sugestao', 'garimpo'):
                        ok, url = colocar_garimpo(i) if origem == 'garimpo' else colocar_na_fila(i)
                        if ok:
                            i = {**i, 'url': url}
                            origem = 'fila'
                        det = url
                    else:
                        ok = True
                    if ok:
                        tipo = 'fila' if origem == 'fila' else 'repost'
                        novo = {**i, 'tipo': tipo, 'aid': aid, 'ts': time.time()}
                        prio['itens'] = [y for y in prio['itens'] if y.get('chave') != i.get('chave')]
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
    rodar_prioridade(estado)
    gravar(ESTADO, estado)


if __name__ == '__main__':
    with open(f'/tmp/painel-executor{SUF}.lock', 'a') as _t:
        try:
            fcntl.flock(_t, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            sys.exit(0)
        processar()
