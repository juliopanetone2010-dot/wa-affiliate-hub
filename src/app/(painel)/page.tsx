import Link from 'next/link'
import { painelSeguro } from '@/lib/painel'
import { Alertas, Aviso, Cabecalho, Funil, Secao, Stat, StatEscuro, Vazio, type Alerta } from '@/components/ui'
import { Barras } from '@/components/graficos'
import Icone from '@/components/Icone'
import { brl, num, pct } from '@/lib/formato'

const PERIODOS: [string, string][] = [['hoje', 'Hoje'], ['ontem', 'Ontem'], ['7d', '7 dias'], ['30d', '30 dias']]
const COMPARA: Record<string, string> = { hoje: 'vs ontem a esta hora', ontem: 'vs anteontem', '7d': 'vs 7 dias antes', '30d': 'vs 30 dias antes' }

export default async function VisaoGeral({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams
  const periodo = sp.periodo || 'hoje'
  const grupo = sp.grupo || ''
  const url = (o: Record<string, string>) => { const q = new URLSearchParams({ ...(periodo !== 'hoje' ? { periodo } : {}), ...(grupo ? { grupo } : {}), ...o }); [...q.entries()].forEach(([k, v]) => { if (!v || (k === 'periodo' && v === 'hoje')) q.delete(k) }); const t = q.toString(); return t ? `/?${t}` : '/' }
  const delta = (agora: number, antes: number | undefined, maiorMelhor = true) => {
    if (!antes) return undefined
    const v = Math.round(((agora - antes) / antes) * 100)
    return { texto: `${v > 0 ? '+' : ''}${v}% ${COMPARA[periodo] || ''}`, bom: v === 0 ? null : (v > 0) === maiorMelhor }
  }
  const [r, s, rk, cx, ro] = await Promise.all([painelSeguro(`resumo?periodo=${periodo}${grupo ? `&grupo=${encodeURIComponent(grupo)}` : ''}`), painelSeguro('saude'), painelSeguro('ranking?dias=7&horas=6'), painelSeguro('conexoes'), painelSeguro('roi?dias=8')])
  const d = r.dados
  // custo por entrada dos últimos 7 dias fechados (sem hoje, que ainda não fechou)
  const dias7 = (ro.dados?.serie || []).slice(0, -1)
  const gasto7 = dias7.reduce((a: number, x: any) => a + (x.gasto || 0), 0)
  const ent7 = dias7.reduce((a: number, x: any) => a + (x.entradas || 0), 0)
  const custoEntrada = gasto7 && ent7 ? gasto7 / ent7 : null
  const sugestoes = (rk.dados?.sugestoes || []).slice(0, 5)
  const evasaoHoje = d && d.entradas_hoje ? Math.round((100 * d.saidas_hoje) / d.entradas_hoje) : null

  // Central de alertas: só o que pede ação
  const alertas: Alerta[] = []
  for (const x of s.dados?.sessoes || [])
    if (x.status !== 'WORKING') alertas.push({ tom: 'perigo', titulo: `Número ${x.nome} fora do ar (${x.status}).`, texto: 'Reconecte pelo QR.', link: '/numeros' })
  for (const g of d?.grupos || [])
    if (g.evasao_7d_pct != null && g.evasao_7d_pct >= 80) alertas.push({ tom: 'perigo', titulo: `${g.nome}: evasão de ${pct(g.evasao_7d_pct)} em 7 dias.`, texto: 'Sai quase tanta gente quanto entra; olhe o ritmo e o anúncio.', link: '/anuncios' })
  const c = cx.dados
  if (c) {
    const pc = c.posts_hoje ? Math.round((100 * c.curtos_hoje) / c.posts_hoje) : 100
    if (!c.ml.conectado) alertas.push({ tom: 'atencao', titulo: `Só ${pc}% dos posts de hoje com link curto.`, texto: 'Conecte o Mercado Livre para o servidor gerar o meli.la.', link: '/conexoes' })
    else if (c.ml.ok === false) alertas.push({ tom: 'perigo', titulo: 'Sessão do Mercado Livre recusada.', texto: c.so_curto ? 'Ofertas do ML estão paradas até reconectar.' : 'Ofertas saindo com link longo.', link: '/conexoes' })
    if (!c.meta.conectado) alertas.push({ tom: 'atencao', titulo: 'Meta Ads não conectado.', texto: 'O ROI usa gasto lançado à mão.', link: '/conexoes' })
  }
  const pausas: Record<string, string> = { '.amazon-recusou': 'Amazon recusou a última conferência (pausa de 45 min).', '.ml-429': 'API do ML limitando o Casa.', '.ml-429-acai': 'API do ML limitando o Mercado.' }
  for (const [k, v] of Object.entries(s.dados?.pausas || {})) if (v && pausas[k]) alertas.push({ tom: 'atencao', titulo: 'Pausa:', texto: pausas[k] })
  if (!alertas.length) alertas.push({ tom: 'ok', titulo: 'Tudo certo.', texto: 'Números conectados e robôs postando.' })
  const nAlertas = alertas.filter((a) => a.tom !== 'ok').length
  const P = d?.periodo_nome || 'hoje'

  return (
    <>
      <Cabecalho ajuda="Resumo do dia. Cartões: membros somados dos grupos, ofertas postadas hoje (comparando com ontem até a mesma hora), entradas e saídas (pela contagem de membros) e evasão (saídas ÷ entradas). Alertas: o que precisa de você agora. Gráfico: ofertas por hora; buraco longo = robô parado ou fora do horário. Tabela: cada grupo nosso com membros, posts e evasão de 7 dias." titulo="Visão geral" sub={d ? `Atualizado ${d.agora} (Brasília) direto do VPS` : 'Grupos, posts e entradas'}>
        <nav aria-label="Período" className="flex rounded-full bg-white p-1 shadow-cartao">
          {PERIODOS.map(([v, n]) => <Link key={v} href={url({ periodo: v })} className={`aba ${periodo === v ? 'aba-ativa' : ''}`}>{n}</Link>)}
        </nav>
        <a href="#alertas" aria-label={`Alertas: ${nAlertas}`} className="relative grid h-11 w-11 place-items-center rounded-xl border border-borda bg-white">
          <svg aria-hidden="true" viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.94 1.94 0 0 0 3.4 0" /></svg>
          {nAlertas > 0 && <span className="absolute right-1.5 top-1.5 grid h-4 min-w-4 place-items-center rounded-full bg-perigo px-1 text-[10px] font-bold text-white">{nAlertas}</span>}
        </a>
        <Link href="/inteligencia" className="botao-pri h-11"><Icone nome="ia" />O que postar agora</Link>
      </Cabecalho>
      <Aviso erro={r.erro} />
      {d?.todos_grupos?.length > 1 && (
        <nav aria-label="Grupo" className="-mt-2 mb-5 flex gap-1.5 overflow-x-auto pb-1">
          <Link href={url({ grupo: '' })} className={`whitespace-nowrap rounded-full border px-3.5 py-1.5 text-sm font-medium ${!grupo ? 'border-noite bg-noite text-white' : 'border-borda bg-white text-apagado hover:text-tinta'}`}>Todos os grupos</Link>
          {d.todos_grupos.map((g: any) => (
            <Link key={g.id} href={url({ grupo: g.id })} className={`whitespace-nowrap rounded-full border px-3.5 py-1.5 text-sm font-medium ${grupo === g.id ? 'border-noite bg-noite text-white' : 'border-borda bg-white text-apagado hover:text-tinta'}`}>
              {g.nome.replace('Conferidos ', '').replace('Ofertas da ', '').replace(' | Conferidos', '')}
            </Link>
          ))}
        </nav>
      )}
      {d && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <Stat rotulo={grupo ? 'Membros do grupo' : 'Pessoas nos grupos'} valor={num(d.membros_unicos ?? d.membros_total)} icone="pessoas"
              detalhe={<span>{grupo ? (d.grupos[0]?.nome || '') : d.membros_unicos != null ? `sem contar admins e quem está em 2 grupos · ${num(d.membros_total)} somando` : `${d.grupos.length} grupos ativos`}</span>} />
            <Stat rotulo={`Ofertas postadas ${P}`} valor={num(d.posts_hoje)} icone="envio" tom="indigo"
              serie={d.posts_por_dia.map((x: any) => x.posts)}
              delta={delta(d.posts_hoje, d.ontem_ate_agora?.posts)} detalhe={<span>{d.posts_ultima_hora} na última hora</span>} />
            <Stat rotulo={`Entradas ${P}`} valor={num(d.entradas_hoje)} icone="entrada"
              delta={delta(d.entradas_hoje, d.ontem_ate_agora?.entradas)} detalhe={<span>{d.entradas_anuncio_hoje} vieram de anúncio</span>} />
            <Stat rotulo={`Saídas ${P}`} valor={num(d.saidas_hoje)} icone="saida" tom="rosa"
              delta={delta(d.saidas_hoje, d.ontem_ate_agora?.saidas, false)}
              detalhe={<span>evasão {evasaoHoje == null ? '—' : `${evasaoHoje}%`} das entradas</span>} />
            <StatEscuro rotulo="Custo por entrada (7 dias)" valor={custoEntrada == null ? '—' : brl(custoEntrada)}
              detalhe={<span>{brl(gasto7)} em anúncio ÷ {ent7} entradas · meta abaixo de R$ 1,00{grupo ? ' · todos os grupos' : ''}</span>} />
          </div>

          <Secao className="mt-6 scroll-mt-6" id="alertas" titulo={`Alertas (${nAlertas})`} sub="O que precisa de você agora">
            <Alertas itens={alertas} />
          </Secao>

          <div className="mt-6 grid gap-6 xl:grid-cols-[1.6fr_1fr]">
            <Secao titulo="Posts por hora" sub="Últimas 24 horas, por funil. Buraco longo = robô parado ou fora do horário">
              <Barras dados={d.posts_por_hora} x="hora" series={[
                { chave: 'casa', nome: 'Casa', cor: '#0f9f73' },
                { chave: 'mercado', nome: 'Mercado', cor: '#4f5bd5' },
                { chave: 'perfume', nome: 'Perfume', cor: '#d4891c' },
              ]} />
            </Secao>
            <Secao titulo="Postar agora" sub="Em alta nos concorrentes e fora dos nossos grupos há 48 h"
              acao={<Link href="/inteligencia" className="text-xs font-semibold text-esmeralda-escuro hover:underline">ver tudo</Link>}>
              {sugestoes.length ? (
                <ul className="space-y-3">
                  {sugestoes.map((x: any) => (
                    <li key={x.chave} className="flex items-start gap-3">
                      <span className="num grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-esmeralda-fundo text-xs font-bold text-esmeralda-escuro">{x.n_grupos}</span>
                      <div className="min-w-0">
                        <div className="truncate text-[13px] font-semibold">{x.nome}</div>
                        <div className="text-[11px] text-apagado">{brl(x.menor)} · {x.nicho} · {x.loja || 'loja?'}</div>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : <Vazio texto={rk.erro || 'Nada em alta agora.'} />}
            </Secao>
          </div>

          <Secao className="mt-6" titulo="Grupos" sub="Entradas e saídas vêm da contagem de membros (membros.jsonl)">
            <div className="-mx-5 overflow-x-auto">
              <table className="tabela">
                <thead>
                  <tr><th>Grupo</th><th>Funil</th><th className="text-right">Membros</th><th className="text-right">Posts {P}</th><th className="text-right">Entradas {P}</th><th className="text-right">Saídas {P}</th><th className="text-right">Entradas 7d</th><th className="text-right">Saídas 7d</th><th className="text-right">Evasão 7d</th></tr>
                </thead>
                <tbody>
                  {d.grupos.map((g: any) => {
                    const ev = g.evasao_7d_pct
                    return (
                      <tr key={g.id}>
                        <td className="font-medium">{g.nome}</td>
                        <td><Funil f={g.funil} /></td>
                        <td className="num text-right font-semibold">{num(g.membros)}</td>
                        <td className="num text-right">{g.posts_hoje}</td>
                        <td className="num text-right text-esmeralda-escuro">+{g.entradas_hoje}</td>
                        <td className="num text-right text-rose-600">−{g.saidas_hoje}</td>
                        <td className="num text-right">{g.entradas_7d}</td>
                        <td className="num text-right">{g.saidas_7d}</td>
                        <td className="text-right">
                          {ev == null ? (g.saidas_7d > 0 ? <span className="pilula bg-rose-50 text-rose-700">só saídas</span> : <span className="text-apagado">—</span>) : (
                            <span className={`pilula ${ev >= 80 ? 'bg-rose-50 text-rose-700' : ev >= 50 ? 'bg-amber-50 text-amber-800' : 'bg-esmeralda-fundo text-esmeralda-escuro'}`}>
                              {ev >= 80 && <Icone nome="alerta" className="h-3 w-3" />}{pct(ev)}
                            </span>
                          )}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </Secao>

          <div className="mt-6 grid gap-6 lg:grid-cols-3">
            <Secao titulo="Ofertas por dia" sub="Últimos 14 dias, todos os grupos" className="lg:col-span-2">
              <Barras destaque dados={d.posts_por_dia} x="dia" series={[{ chave: 'posts', nome: 'Posts', cor: '#0f9f73' }]} altura={160} />
            </Secao>
            <Secao titulo="Números e robôs" sub="Sessões do WAHA e pausas ativas">
              {s.dados ? (
                <ul className="space-y-2.5 text-sm">
                  {s.dados.sessoes.map((x: any) => (
                    <li key={x.nome} className="flex items-center justify-between">
                      <span>{x.nome}{x.numero ? <span className="text-apagado"> · final {x.numero}</span> : null}</span>
                      <span className={`pilula ${x.status === 'WORKING' ? 'bg-esmeralda-fundo text-esmeralda-escuro' : 'bg-rose-50 text-rose-700'}`}>
                        {x.status === 'WORKING' ? <Icone nome="ok" className="h-3 w-3" /> : <Icone nome="alerta" className="h-3 w-3" />}{x.status}
                      </span>
                    </li>
                  ))}
                  {Object.entries(s.dados.pausas).filter(([, v]) => v).map(([k]) => (
                    <li key={k} className="flex items-center justify-between text-xs">
                      <span className="text-apagado">{{ '.amazon-recusou': 'Amazon recusou (pausa)', '.ml-429': 'API do ML limitando (casa)', '.ml-429-acai': 'API do ML limitando (mercado)', '.ml-busca-pausa': 'Busca do ML em pausa' }[k] || k}</span>
                      <span className="pilula bg-amber-50 text-amber-800">pausa</span>
                    </li>
                  ))}
                  <li className="pt-1 text-xs text-apagado">Último post: {Object.entries(d.ultimo_post).map(([f, t]) => `${f} ${String(t).slice(11)}`).join(' · ')}</li>
                </ul>
              ) : <Vazio texto={s.erro || 'Sem dados'} />}
            </Secao>
          </div>
        </>
      )}
    </>
  )
}
