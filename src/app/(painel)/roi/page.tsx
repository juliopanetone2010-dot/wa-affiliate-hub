import { painelSeguro } from '@/lib/painel'
import { fetchMetaInsights } from '@/lib/meta-ads'
import { Aviso, Cabecalho, Secao, Stat } from '@/components/ui'
import { Barras } from '@/components/graficos'
import ImportarComissoes from '@/components/ImportarComissoes'
import GastoManual from '@/components/GastoManual'
import { brl, diaHoje } from '@/lib/formato'

export default async function Roi() {
  const { dados, erro } = await painelSeguro('roi?dias=30')
  const serie: any[] = dados?.serie || []
  let meta: Record<string, number> = {}
  let erroMeta: string | null = null
  if (process.env.META_ACCESS_TOKEN && process.env.META_AD_ACCOUNT_ID && serie.length) {
    try {
      const ins = await fetchMetaInsights({ since: serie[0].dia, until: serie[serie.length - 1].dia })
      meta = Object.fromEntries(ins.map((x) => [x.date, x.spend]))
    } catch (e) {
      erroMeta = e instanceof Error ? e.message.slice(0, 160) : 'falha no Meta'
    }
  }
  const temMeta = Object.keys(meta).length > 0
  const linhas = serie.map((s) => ({
    ...s, dia: s.dia.slice(5), gasto: temMeta ? meta[s.dia] || 0 : s.gasto_manual,
  }))
  const tot = linhas.reduce((a, l) => ({
    gasto: a.gasto + l.gasto, ml: a.ml + l.comissao_ml, amz: a.amz + l.comissao_amazon, ent: a.ent + l.entradas,
  }), { gasto: 0, ml: 0, amz: 0, ent: 0 })
  const receita = tot.ml + tot.amz
  const roi = tot.gasto ? ((receita - tot.gasto) / tot.gasto) * 100 : null
  const imp = dados?.importado || {}

  return (
    <>
      <Cabecalho titulo="ROI e comissões" sub="Últimos 30 dias: gasto no Meta Ads contra comissão do Mercado Livre e da Amazon" />
      <Aviso erro={erro} />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat rotulo="Gasto em anúncios" valor={brl(tot.gasto)} icone="anuncio" tom="rosa"
          detalhe={<span>{temMeta ? 'Meta Ads (API)' : 'lançado à mão'}</span>} />
        <Stat rotulo="Comissão" valor={brl(receita)} icone="dinheiro"
          detalhe={<span>ML {brl(tot.ml)} · Amazon {brl(tot.amz)}</span>} />
        <Stat rotulo="ROI" valor={roi == null ? '—' : `${Math.round(roi)}%`} icone="seta" tom={roi != null && roi < 0 ? 'rosa' : 'esmeralda'}
          detalhe={<span>(comissão − gasto) ÷ gasto</span>} />
        <Stat rotulo="Custo por entrada" valor={tot.ent && tot.gasto ? brl(tot.gasto / tot.ent) : '—'} icone="entrada" tom="indigo"
          detalhe={<span>{tot.ent} entradas por anúncio · comissão/entrada {tot.ent ? brl(receita / tot.ent) : '—'}</span>} />
      </div>
      {erroMeta && <p className="mt-3 text-xs text-perigo">Meta Ads: {erroMeta}</p>}

      <div className="mt-6 grid gap-6 xl:grid-cols-[1fr_340px]">
        <div className="space-y-6">
          <Secao titulo="Comissão por dia" sub="Pela data da venda no relatório importado">
            <Barras moeda dados={linhas} x="dia" series={[
              { chave: 'comissao_ml', nome: 'Mercado Livre', cor: '#0f9f73' },
              { chave: 'comissao_amazon', nome: 'Amazon', cor: '#4f5bd5' },
            ]} />
          </Secao>
          <Secao titulo="Gasto em anúncios por dia" sub={temMeta ? 'Meta Ads, conta inteira' : 'Sem META_ACCESS_TOKEN: usando o gasto lançado à mão'}>
            <Barras moeda dados={linhas} x="dia" altura={150} series={[{ chave: 'gasto', nome: 'Gasto', cor: '#be4b8f' }]} />
          </Secao>
        </div>
        <div className="space-y-6">
          <Secao titulo="Importar comissões" sub={Object.entries(imp).map(([f, x]: [string, any]) => `${f}: ${x.de}→${x.ate} (${x.quando})`).join(' · ') || 'Nada importado ainda'}>
            <ImportarComissoes />
          </Secao>
          {!temMeta && (
            <Secao titulo="Lançar gasto" sub="Enquanto o token do Meta não estiver na Vercel">
              <GastoManual hoje={diaHoje()} />
            </Secao>
          )}
        </div>
      </div>
    </>
  )
}
