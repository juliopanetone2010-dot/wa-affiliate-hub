import Link from 'next/link'
import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Vazio } from '@/components/ui'
import { Barras } from '@/components/graficos'
import ListaOfertas, { type ItemOferta } from '@/components/ListaOfertas'
import Icone from '@/components/Icone'
import { brl, pct } from '@/lib/formato'

/** Leitura automática: frases curtas a partir dos números (sem inventar nada além do que está nos dados). */
function leitura(rk: any): { tom: 'bom' | 'alerta' | 'info'; texto: string }[] {
  const out: { tom: 'bom' | 'alerta' | 'info'; texto: string }[] = []
  const n = (rk.nichos || []).filter((x: any) => x.nicho !== 'outros')
  const falta = n.filter((x: any) => x.share_concorrentes_pct - x.share_nosso_pct >= 4).slice(0, 3)
  for (const x of falta)
    out.push({ tom: 'alerta', texto: `${x.nicho}: ${pct(x.share_concorrentes_pct)} do que os concorrentes postam e só ${pct(x.share_nosso_pct)} do nosso. Vale subir a cota desse nicho.` })
  const sobra = n.filter((x: any) => x.share_nosso_pct - x.share_concorrentes_pct >= 6).slice(0, 2)
  for (const x of sobra)
    out.push({ tom: 'info', texto: `${x.nicho}: ${pct(x.share_nosso_pct)} dos nossos posts contra ${pct(x.share_concorrentes_pct)} nos concorrentes. Se não estiver vendendo, dá para reduzir.` })
  const comVenda = n.filter((x: any) => x.comissao > 0).sort((a: any, b: any) => b.comissao_por_post - a.comissao_por_post)
  if (comVenda[0]) out.push({ tom: 'bom', texto: `${comVenda[0].nicho} é o que mais rende por post: ${brl(comVenda[0].comissao_por_post)} de comissão por oferta postada.` })
  const h = [...(rk.horas || [])].sort((a: any, b: any) => b.entradas - a.entradas)
  if (h[0]?.entradas) out.push({ tom: 'info', texto: `Mais gente entra nos grupos às ${h[0].hora} e ${h[1]?.hora}. Guarde as melhores ofertas (ar, geladeira, TV) para esses horários.` })
  if (!Object.keys(rk.comissoes_importadas || {}).length)
    out.push({ tom: 'alerta', texto: 'Sem comissões importadas ainda: o ranking usa só o que os concorrentes postam. Importe o relatório do ML e da Amazon em ROI.' })
  return out
}

export default async function Inteligencia({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams
  const dias = sp.dias || '7'
  const [rk, r] = await Promise.all([painelSeguro(`ranking?dias=${dias}&horas=6`), painelSeguro('resumo')])
  const d = rk.dados
  const grupos = (r.dados?.grupos || []).map((g: any) => ({ id: g.id, nome: g.nome }))
  const sugestoes: ItemOferta[] = (d?.sugestoes || []).slice(0, 18).map((x: any) => ({
    chave: x.chave, nome: x.nome, loja: x.loja, por: x.menor, funil: x.funil, data: x.ultima, nicho: x.nicho,
    mlb: x.mlb || undefined, asin: x.asin || undefined,
    // foto do post do concorrente só para mostrar aqui; o card do nosso post usa a foto da loja (não vai no pedido)
    foto: x.msg_foto ? `/api/foto?m=${encodeURIComponent(x.msg_foto)}` : undefined,
    url: x.mlb ? `https://www.mercadolivre.com.br/p/${x.mlb}` : x.asin ? `https://www.amazon.com.br/dp/${x.asin}` : undefined,
    extra: `${x.motivo}${x.nosso_ultimo ? ` · nosso último: ${x.nosso_ultimo.slice(5)}` : ' · nunca postamos'}`,
  }))
  const frases = d ? leitura(d) : []

  return (
    <>
      <Cabecalho ajuda="A “IA” da dash. Leitura automática: frases tiradas dos números (nicho em que estamos abaixo dos concorrentes, o que rende mais por post, horário com mais entradas). Sugestões: produtos que 2 ou mais concorrentes postaram nas últimas 6 h e que não saíram nos nossos grupos em 48 h. Ranking: peso de cada nicho nos concorrentes e no nosso, com a comissão importada." titulo="O que postar" sub="Cruza o que os concorrentes postam agora, o que já postamos e as comissões importadas">
        <div className="flex rounded-full bg-white p-1 shadow-cartao">
          {['1', '7', '30'].map((v) => <Link key={v} href={`/inteligencia?dias=${v}`} className={`aba ${dias === v ? 'aba-ativa' : ''}`}>{v === '1' ? 'Hoje' : `${v} dias`}</Link>)}
        </div>
      </Cabecalho>
      <Aviso erro={rk.erro} />
      {d && (
        <>
          <section className="mb-6 rounded-2xl bg-tinta p-6 text-white">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold"><Icone nome="ia" className="h-4 w-4 text-emerald-300" />Leitura automática</div>
            <ul className="grid gap-3 md:grid-cols-2">
              {frases.map((f, i) => (
                <li key={i} className="flex gap-3 rounded-xl bg-white/5 p-3 text-[13px] leading-relaxed text-slate-200">
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${f.tom === 'bom' ? 'bg-emerald-400' : f.tom === 'alerta' ? 'bg-amber-400' : 'bg-indigo-300'}`} />
                  {f.texto}
                </li>
              ))}
            </ul>
          </section>

          <h2 className="mb-3 text-lg font-bold">Sugestões para postar agora</h2>
          <p className="-mt-2 mb-4 text-sm text-apagado">Produtos que 2 ou mais concorrentes postaram nas últimas 6 h e que não saíram nos nossos grupos nas últimas 48 h. Preço é o menor visto nos concorrentes: o robô reconfere na loja antes de postar.</p>
          {sugestoes.length ? <ListaOfertas itens={sugestoes} grupos={grupos} modo="sugestao" /> : <Secao titulo="Nada novo"><Vazio texto="Tudo o que está em alta já foi postado por nós." /></Secao>}

          <div className="mt-8 grid gap-6 xl:grid-cols-[1.4fr_1fr]">
            <Secao titulo="Ranking de nichos" sub="Peso nos concorrentes x peso nos nossos posts x comissão">
              <div className="-mx-5 overflow-x-auto">
                <table className="tabela">
                  <thead><tr><th>Nicho</th><th className="text-right">Concorrentes</th><th className="text-right">Nosso</th><th className="text-right">Diferença</th><th className="text-right">Vendas</th><th className="text-right">Comissão</th><th className="text-right">Por post</th></tr></thead>
                  <tbody>
                    {d.nichos.filter((x: any) => x.nicho !== 'outros').map((x: any) => {
                      const gap = x.share_concorrentes_pct - x.share_nosso_pct
                      return (
                        <tr key={x.nicho}>
                          <td className="font-medium">{x.nicho}</td>
                          <td className="num text-right">{pct(x.share_concorrentes_pct)}</td>
                          <td className="num text-right">{pct(x.share_nosso_pct)}</td>
                          <td className="text-right"><span className={`pilula ${gap >= 3 ? 'bg-amber-50 text-amber-800' : gap <= -3 ? 'bg-slate-100 text-slate-600' : 'bg-esmeralda-fundo text-esmeralda-escuro'}`}>{gap >= 3 ? 'postar mais' : gap <= -3 ? 'acima' : 'ok'}</span></td>
                          <td className="num text-right">{x.vendas || '—'}</td>
                          <td className="num text-right">{x.comissao ? brl(x.comissao) : '—'}</td>
                          <td className="num text-right">{x.comissao_por_post ? brl(x.comissao_por_post) : '—'}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </Secao>
            <Secao titulo="Produtos que mais renderam" sub="Das comissões importadas (ML e Amazon)">
              {d.produtos_comissao.length ? (
                <ul className="divide-y divide-borda text-[13px]">
                  {d.produtos_comissao.slice(0, 12).map((p: any) => (
                    <li key={p.chave + p.nome} className="flex items-center gap-3 py-2">
                      <span className="min-w-0 flex-1 truncate">{p.nome}</span>
                      <span className="text-[11px] text-apagado">{p.vendas} vendas · {p.posts} posts</span>
                      <span className="num font-semibold text-esmeralda-escuro">{brl(p.comissao)}</span>
                    </li>
                  ))}
                </ul>
              ) : <Vazio texto="Importe o relatório de comissões em ROI para ver o ranking por produto." />}
            </Secao>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <Secao titulo="Entradas nos grupos por hora do dia" sub={`Soma dos últimos ${dias} dia(s)`}>
              <Barras dados={d.horas} x="hora" series={[{ chave: 'entradas', nome: 'Entradas', cor: '#0f9f73' }]} altura={160} />
            </Secao>
            <Secao titulo="Ofertas dos concorrentes por hora do dia" sub="Quando o mercado está postando">
              <Barras dados={d.horas} x="hora" series={[{ chave: 'concorrentes', nome: 'Concorrentes', cor: '#4f5bd5' }]} altura={160} />
            </Secao>
          </div>
        </>
      )}
    </>
  )
}
