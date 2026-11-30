import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Funil, Secao, Vazio } from '@/components/ui'
import { Barras, Linhas } from '@/components/graficos'
import { pct } from '@/lib/formato'

const CORES = ['#0f9f73', '#4f5bd5', '#d4891c', '#be4b8f']

export default async function Anuncios() {
  const [a, m] = await Promise.all([painelSeguro('anuncios'), painelSeguro('membros?dias=7')])
  const grupos = m.dados?.grupos || []
  const series = Object.entries(m.dados?.series || {})
    .filter(([, pts]: [string, any]) => pts.length > 1)
    .map(([gid, pts]: [string, any], i) => ({ nome: grupos.find((g: any) => g.id === gid)?.nome || gid, cor: CORES[i % CORES.length], pontos: pts }))

  return (
    <>
      <Cabecalho ajuda="De onde vem a gente que entra: cada entrada ligada a um clique de anúncio (utm_content). Retenção = quantos ainda estão no grupo depois de 1 e 7 dias. Anúncio com muita entrada e retenção baixa traz gente que sai rápido." titulo="Anúncios e entradas" sub="Quem entrou por qual anúncio (utm_content) e quanto ficou no grupo" />
      <Aviso erro={a.erro} />
      <div className="grid gap-6 xl:grid-cols-2">
        <Secao titulo="Membros por grupo" sub="Últimos 7 dias, leitura a cada poucos minutos">
          <Linhas series={series} />
        </Secao>
        <Secao titulo="Entradas por anúncio, por dia" sub="Últimos 14 dias">
          <Barras dados={(a.dados?.entradas_por_dia || []).map((x: any) => ({ ...x, dia: x.dia.slice(5) }))} x="dia"
            series={[{ chave: 'entradas', nome: 'Entradas', cor: '#0f9f73' }]} />
        </Secao>
      </div>
      <Secao className="mt-6" titulo="Desempenho por anúncio" sub={`Retenção = quem ainda está no grupo depois de 1 e 7 dias. Atualizada ${a.dados?.retencao_atualizada || '—'}`}>
        {a.dados?.anuncios?.length ? (
          <div className="-mx-5 overflow-x-auto">
            <table className="tabela">
              <thead><tr><th>Anúncio</th><th>Campanha</th><th>Grupo</th><th className="text-right">Hoje</th><th className="text-right">Ontem</th><th className="text-right">7 dias</th><th className="text-right" title="medição diária das 12h">Total medido</th><th className="text-right">Ficou 1d</th><th className="text-right">Ficou 7d</th></tr></thead>
              <tbody>
                {a.dados.anuncios.map((x: any) => {
                  const r1 = x.retencao_1d_pct
                  return (
                    <tr key={x.anuncio}>
                      <td className="font-mono text-xs font-semibold">{x.anuncio}</td>
                      <td className="text-xs text-apagado">{x.campanha}</td>
                      <td className="text-xs"><div className="flex items-center gap-2"><Funil f={x.funil} /><span className="truncate">{x.grupo}</span></div></td>
                      <td className="num text-right font-semibold">{x.hoje}</td>
                      <td className="num text-right">{x.ontem}</td>
                      <td className="num text-right">{x['7d']}</td>
                      <td className="num text-right">{x.entradas_total ?? '—'}</td>
                      <td className="text-right">{r1 == null ? '—' : <span className={`pilula ${r1 < 30 ? 'bg-rose-50 text-rose-700' : r1 < 50 ? 'bg-amber-50 text-amber-800' : 'bg-esmeralda-fundo text-esmeralda-escuro'}`}>{pct(r1)}</span>}</td>
                      <td className="num text-right">{pct(x.retencao_7d_pct)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : <Vazio texto="Sem entradas ligadas a anúncio." />}
      </Secao>
    </>
  )
}
