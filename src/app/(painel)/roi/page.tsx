import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Stat } from '@/components/ui'
import { Barras } from '@/components/graficos'
import ImportarComissoes from '@/components/ImportarComissoes'
import GastoManual from '@/components/GastoManual'
import { brl, diaHoje } from '@/lib/formato'

export default async function Roi() {
  const { dados, erro } = await painelSeguro('roi?dias=30')
  const serie: any[] = dados?.serie || []
  const temMeta = dados?.fonte_gasto === 'meta'
  const erroMeta: string | null = dados?.erro_meta && !String(dados.erro_meta).includes('NoneType') ? dados.erro_meta : null
  const linhas = serie.map((s) => ({ ...s, dia: s.dia.slice(5), gasto: s.gasto ?? s.gasto_manual }))
  const tot = linhas.reduce((a, l) => ({
    gasto: a.gasto + l.gasto, ml: a.ml + l.comissao_ml, amz: a.amz + l.comissao_amazon, ent: a.ent + l.entradas,
  }), { gasto: 0, ml: 0, amz: 0, ent: 0 })
  const receita = tot.ml + tot.amz
  const roi = tot.gasto && receita ? ((receita - tot.gasto) / tot.gasto) * 100 : null
  const imp = dados?.importado || {}

  return (
    <>
      <Cabecalho ajuda="Quanto se gasta em anúncio contra quanto volta de comissão. Gasto: Meta Ads pela API (conecte em Conexões) ou lançado à mão. Comissão: ML e Amazon não têm API de ganhos, então importe o CSV dos painéis aqui. ROI = (comissão − gasto) ÷ gasto." titulo="ROI e comissões" sub="Últimos 30 dias: gasto no Meta Ads contra comissão do Mercado Livre e da Amazon" />
      <Aviso erro={erro} />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat rotulo="Gasto em anúncios" valor={brl(tot.gasto)} icone="anuncio" tom="rosa"
          detalhe={<span>{temMeta ? 'Meta Ads (API)' : 'lançado à mão'}</span>} />
        <Stat rotulo="Comissão" valor={brl(receita)} icone="dinheiro"
          detalhe={<span>ML {brl(tot.ml)} · Amazon {brl(tot.amz)}</span>} />
        <Stat rotulo="ROI" valor={roi == null ? (receita ? '—' : 'sem dados') : `${Math.round(roi)}%`} icone="seta" tom={roi != null && roi < 0 ? 'rosa' : 'esmeralda'}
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
          <Secao titulo="Gasto em anúncios por dia" sub={temMeta ? 'Meta Ads, conta inteira' : 'Meta não conectado: usando o gasto lançado à mão (conecte em Conexões)'}>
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
