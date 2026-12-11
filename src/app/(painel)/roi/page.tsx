import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Stat, StatEscuro, Vazio } from '@/components/ui'
import { Barras } from '@/components/graficos'
import ImportarComissoes from '@/components/ImportarComissoes'
import GastoManual from '@/components/GastoManual'
import Periodo from '@/components/Periodo'
import FiltroGrupo from '@/components/FiltroGrupo'
import { brl, diaHoje, num, pct } from '@/lib/formato'
import { Funil, Ranking, Rosca } from '@/components/Analise'

const STATUS: Record<string, string> = { IN_REVIEW: 'em análise', APPROVED: 'aprovada', PAID: 'paga', PENDING: 'pendente' }

export default async function Roi({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams
  const periodo = sp.periodo || '7d'
  const qs = (sp.dia ? `dia=${sp.dia}` : sp.mes ? `mes=${sp.mes}` : `periodo=${periodo}`) + (sp.grupo ? `&grupo=${encodeURIComponent(sp.grupo)}` : '')
  const [s, dd, am] = await Promise.all([painelSeguro('roi?dias=30'), painelSeguro(`roi-dia?${qs}`), painelSeguro(`anuncios-meta?${qs}`)])
  const dados = s.dados
  const d = dd.dados
  const temMeta = dados?.fonte_gasto === 'meta'
  const linhas = (dados?.serie || []).map((x: any) => ({ ...x, dia: x.dia.slice(5), gasto: x.gasto ?? x.gasto_manual }))
  const imp = dados?.importado || {}
  // comissão por categoria do ML no período escolhido
  const porCat = new Map<string, { valor: number; n: number }>()
  for (const v of d?.vendas || []) {
    const c = v.categoria || 'Outros'
    const x = porCat.get(c) || { valor: 0, n: 0 }
    porCat.set(c, { valor: x.valor + (v.comissao || 0), n: x.n + 1 })
  }
  const categorias = [...porCat.entries()].sort((a, b) => b[1].valor - a[1].valor).slice(0, 6)
    .map(([nome, x]) => ({ nome, valor: x.valor, extra: `${x.n} ${x.n === 1 ? 'venda' : 'vendas'}` }))
  const cliquesMeta = am.dados?.total?.cliques ?? null
  const janela = d ? (d.de === d.ate ? d.de.split('-').reverse().join('/') : `${d.de.slice(8)}/${d.de.slice(5, 7)} a ${d.ate.slice(8)}/${d.ate.slice(5, 7)}`) : ''

  return (
    <>
      <Cabecalho titulo="ROI e comissões" sub={`Comissão do Mercado Livre e da Amazon contra o gasto do Meta Ads · ${janela}`}
        ajuda="Comissão: vem sozinha do painel de afiliados do Mercado Livre (vendas diretas = compraram o produto do link; indiretas = compraram outra coisa depois do clique). Gasto: Meta Ads pela API. ROI = (comissão − gasto) ÷ gasto. EPC = comissão por clique no link do ML. Escolha um dia para ver cada venda daquele dia. Amazon: o servidor gera e baixa o relatório Tracking-Id da Central de Associados e soma todas as tags da conta, separando a dos grupos (conferidosgrupo-20) do resto (site conferidos-20, Other e outras; a Amazon troca a venda entre esses baldes conforme o período, por isso vão juntos); a comissão entra quando a Amazon envia o pedido (pedido feito e ainda não enviado aparece à parte).">
        <Periodo base="/roi" periodo={periodo} dia={sp.dia} mes={sp.mes} grupo={sp.grupo} />
      </Cabecalho>
      <Aviso erro={dd.erro || s.erro} />
      <FiltroGrupo base="/roi" grupos={d?.grupos || []} atual={sp.grupo} params={sp} />
      {sp.grupo && <p className="-mt-2 mb-4 text-xs text-apagado">Com um grupo escolhido: investimento = anúncios que levaram gente para ele; entradas e posts são dele. A comissão do ML é do total, porque todos os grupos usam o mesmo link de afiliado.</p>}
      {d && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <Stat rotulo="Comissão (ML + Amazon)" valor={brl(d.comissao)} icone="dinheiro"
              detalhe={<span>ML {brl(d.por_loja?.ml?.comissao || 0)} · Amazon {brl(d.por_loja?.amazon?.comissao || 0)}</span>} />
            <Stat rotulo="Investimento em anúncios" valor={brl(d.gasto)} icone="anuncio" tom="rosa" detalhe={<span>{temMeta ? 'Meta Ads (API)' : 'lançado à mão'}</span>} />
            <StatEscuro rotulo="Lucro · ROI" valor={brl(d.lucro)} detalhe={<span>ROI {d.roi_pct == null ? '—' : `${Math.round(d.roi_pct)}%`} · (comissão − gasto) ÷ gasto{d.comissao_da_conta ? ' · comissão é da conta toda, gasto só deste grupo' : ''}</span>} />
            <Stat rotulo="EPC (comissão por clique)" valor={d.epc == null ? '—' : brl(d.epc)} icone="seta" tom="indigo" detalhe={<span>{num(d.cliques_ml)} cliques nos links do ML</span>} />
            <Stat rotulo="Comissão por post" valor={d.comissao_por_post == null ? '—' : brl(d.comissao_por_post)} icone="envio" tom="ambar"
              detalhe={<span>{num(d.posts)} posts · {num(d.entradas)} entradas · {d.entradas ? `${brl(d.comissao / d.entradas)}/entrada` : ''}</span>} />
          </div>

          {/* 30/11 Julio: "coloca pra eu ver a receita da amazon e ml" */}
          <div className="mt-6 grid gap-4 md:grid-cols-2">
            <div className="cartao p-5">
              <div className="flex items-center justify-between"><span className="rotulo">Mercado Livre</span><span className="pilula bg-lima text-noite">API do painel</span></div>
              <div className="numero mt-2 text-3xl">{brl(d.por_loja?.ml?.comissao || 0)}</div>
              <div className="mt-1 text-xs text-apagado">comissão de {num(d.por_loja?.ml?.vendas || 0)} vendas · valor vendido {brl(d.por_loja?.ml?.receita || 0)} · diretas {brl(d.por_tipo?.DIRECT || 0)} · indiretas {brl(d.por_tipo?.INDIRECT || 0)}</div>
            </div>
            <div className="cartao p-5">
              <div className="flex items-center justify-between"><span className="rotulo">Amazon · grupos + Other</span><span className="pilula bg-amber-50 text-amber-800">relatório Tracking-Id</span></div>
              <div className="numero mt-2 text-3xl">{brl(d.por_loja?.amazon?.comissao || 0)}</div>
              <div className="mt-1 text-xs text-apagado">tag conferidosgrupo-20 {brl(d.por_loja?.amazon?.comissao_grupo || 0)} · site conferidos-20, Other e outras tags {brl(d.por_loja?.amazon?.comissao_other || 0)} · comissão de {num(d.por_loja?.amazon?.vendas || 0)} produtos enviados ({brl(d.por_loja?.amazon?.receita || 0)}){d.por_loja?.amazon?.pedidos ? ` · ${d.por_loja.amazon.pedidos} pedidos feitos no período (${brl(d.por_loja.amazon.receita_pedida || 0)}), a comissão entra quando a Amazon envia` : ''}{d.por_loja?.amazon?.atualizado ? ` · lido ${d.por_loja.amazon.atualizado}` : ''}</div>
            </div>
          </div>

          <div className="mt-6 grid gap-6 xl:grid-cols-3">
            <Secao titulo="De onde vem a comissão do ML" sub="Direta = comprou o produto do link; indireta = comprou outra coisa depois do clique">
              <Rosca a={d.por_tipo?.DIRECT || 0} b={d.por_tipo?.INDIRECT || 0} rotuloA="diretas" rotuloB="indiretas" />
            </Secao>
            <Secao titulo="Categorias que mais rendem" sub="Comissão do período por categoria do ML">
              {categorias.length ? <Ranking itens={categorias} /> : <p className="text-sm text-apagado">Sem vendas no período.</p>}
            </Secao>
            <Secao titulo="Do clique à venda" sub="Funil do período (taxa sobre o passo anterior)">
              <Funil passos={[
                { nome: 'Cliques no anúncio', valor: cliquesMeta },
                { nome: 'Entraram no grupo', valor: d.entradas },
                { nome: 'Cliques nos links do ML', valor: d.cliques_ml },
                { nome: 'Vendas', valor: d.vendas.length },
              ]} />
            </Secao>
          </div>

          <Secao className="mt-6" titulo={`Vendas ${d.de === d.ate ? 'do dia' : 'do período'} (${d.vendas.length})`} sub={`Mercado Livre · atualizado ${d.atualizado_ml || '—'} · as mais recentes podem estar "em análise" · 📍 em qual grupo o produto foi postado (Casa #20 e #29 recebem os mesmos posts)`}>
            {d.vendas.length ? (
              <div className="-mx-5 overflow-x-auto">
                <table className="tabela">
                  <thead><tr><th></th><th>Produto</th><th>Dia</th><th>Tipo</th><th>Status</th><th className="text-right">Venda</th><th className="text-right">Comissão</th></tr></thead>
                  <tbody>
                    {d.vendas.map((v: any, i: number) => (
                      <tr key={i}>
                        <td className="w-14">{v.foto ? /* eslint-disable-next-line @next/next/no-img-element */ <img src={v.foto} alt="" loading="lazy" className="h-10 w-10 rounded-lg border border-borda bg-white object-contain" /> : null}</td>
                        <td><div className="max-w-[420px] truncate font-medium">{v.produto}</div><div className="text-[11px] text-apagado">{v.categoria}{v.loja ? ` · ${v.loja}` : ''}</div>{v.origem ? <div className={`mt-0.5 max-w-[420px] text-[11px] ${v.origem_grupos?.length ? 'font-medium text-esmeralda-escuro' : 'text-apagado'}`}>📍 {v.origem}</div> : null}</td>
                        <td className="num whitespace-nowrap text-xs">{v.data?.split('-').reverse().join('/')}</td>
                        <td><span className={`pilula ${v.tipo === 'DIRECT' ? 'bg-esmeralda-fundo text-esmeralda-escuro' : 'bg-indigo-50 text-indigo-700'}`}>{v.tipo === 'DIRECT' ? 'direta' : v.tipo === 'INDIRECT' ? 'indireta' : v.tipo || '—'}</span></td>
                        <td className="text-xs text-apagado">{STATUS[v.status] || v.status || '—'}</td>
                        <td className="num text-right">{v.valor ? brl(v.valor) : '—'}</td>
                        <td className="num text-right font-semibold text-esmeralda-escuro">{brl(v.comissao)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Vazio texto="Nenhuma venda nesse período." />}
          </Secao>
          {d.canceladas?.length ? (
            <Secao className="mt-6" titulo={`Canceladas e devolvidas (${d.canceladas.length})`} sub={`Mercado Livre · não entram na comissão · ${brl(d.canceladas.reduce((t: number, x: any) => t + (x.comissao_perdida || 0), 0))} de comissão perdida no período`}>
              <div className="-mx-5 overflow-x-auto">
                <table className="tabela">
                  <thead><tr><th></th><th>Produto</th><th>Dia</th><th>Motivo</th><th className="text-right">Venda</th><th className="text-right">Comissão perdida</th></tr></thead>
                  <tbody>
                    {d.canceladas.map((v: any) => (
                      <tr key={v.id}>
                        <td className="w-14">{v.foto ? /* eslint-disable-next-line @next/next/no-img-element */ <img src={v.foto} alt="" loading="lazy" className="h-10 w-10 rounded-lg border border-borda bg-white object-contain opacity-60" /> : null}</td>
                        <td><div className="max-w-[420px] truncate font-medium text-apagado line-through">{v.produto}</div><div className="text-[11px] text-apagado">compra {v.compra}</div></td>
                        <td className="num whitespace-nowrap text-xs">{v.data?.split('-').reverse().join('/')}</td>
                        <td><span className="pilula bg-rose-50 text-rose-700">{v.motivo}</span></td>
                        <td className="num text-right text-apagado">{v.valor ? brl(v.valor) : '—'}</td>
                        <td className="num text-right font-semibold text-perigo">−{brl(v.comissao_perdida || 0)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Secao>
          ) : null}
        </>
      )}

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Secao titulo="Comissão por dia (30 dias)" sub="Passe o mouse para ver o valor do dia">
          <Barras moeda destaque dados={linhas} x="dia" series={[
            { chave: 'comissao_ml', nome: 'Mercado Livre', cor: '#18181b' },
            { chave: 'comissao_amazon', nome: 'Amazon', cor: '#a3d317' },
          ]} />
        </Secao>
        <Secao titulo="Gasto em anúncios por dia (30 dias)" sub={temMeta ? 'Meta Ads, conta inteira' : 'Meta não conectado: gasto lançado à mão'}>
          <Barras moeda dados={linhas} x="dia" series={[{ chave: 'gasto', nome: 'Gasto', cor: '#be4b8f' }]} />
        </Secao>
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-2">
        <Secao titulo="De onde vem a comissão" href="/conexoes" sub={Object.entries(imp).map(([f, x]: [string, any]) => `${f === 'ml' ? 'Mercado Livre' : 'Amazon'}: ${x.de} a ${x.ate}, ${x.via || 'arquivo'}, lido ${x.quando}`).join(' · ') + (imp.amazon ? '' : ' · Amazon: conecte o relatório de Ganhos em Conexões para puxar sozinho')}>
          <ImportarComissoes />
        </Secao>
        {!temMeta && (
          <Secao titulo="Lançar gasto" sub="Enquanto o Meta não estiver conectado em Conexões">
            <GastoManual hoje={diaHoje()} />
          </Secao>
        )}
      </div>
      <p className="mt-3 text-xs text-apagado">Taxa de conversão do período: {d?.cliques_ml ? pct((100 * d.vendas.length) / d.cliques_ml) : '—'} dos cliques no ML viraram venda.</p>
    </>
  )
}
