import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Stat, StatEscuro, Vazio } from '@/components/ui'
import { Linhas } from '@/components/graficos'
import Periodo from '@/components/Periodo'
import FiltroGrupo from '@/components/FiltroGrupo'
import BarraH from '@/components/BarraH'
import { brl, num, pct } from '@/lib/formato'

const CORES = ['#18181b', '#a3d317', '#6b7280', '#c084fc']
const NOME_POS: Record<string, string> = {
  'instagram · feed': 'Instagram · Feed', 'instagram · instagram_reels': 'Instagram · Reels', 'instagram · instagram_stories': 'Instagram · Stories',
  'facebook · feed': 'Facebook · Feed', 'facebook · facebook_stories': 'Facebook · Stories', 'facebook · facebook_reels': 'Facebook · Reels',
  'instagram · instagram_explore': 'Instagram · Explorar', 'facebook · marketplace': 'Facebook · Marketplace', 'audience_network · an_classic': 'Audience Network',
  'facebook · video_feeds': 'Facebook · Vídeos', 'facebook · search': 'Facebook · Busca', 'messenger · messenger_inbox': 'Messenger',
}

function Evasao({ v }: { v: number | null }) {
  if (v == null) return <span className="text-apagado">—</span>
  return <span className={`pilula ${v >= 60 ? 'bg-rose-50 text-rose-700' : v >= 45 ? 'bg-amber-50 text-amber-800' : 'bg-esmeralda-fundo text-esmeralda-escuro'}`}>{pct(v)}</span>
}

export default async function Anuncios({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams
  const periodo = sp.periodo || '7d'
  const qs = (sp.dia ? `dia=${sp.dia}` : sp.mes ? `mes=${sp.mes}` : `periodo=${periodo}`) + (sp.grupo ? `&grupo=${encodeURIComponent(sp.grupo)}` : '')
  const [mt, m, rg] = await Promise.all([painelSeguro(`anuncios-meta?${qs}`), painelSeguro('membros?dias=7'), painelSeguro('roi-dia?periodo=hoje')])
  const d = mt.dados
  const grupos = m.dados?.grupos || []
  const series = Object.entries(m.dados?.series || {})
    .filter(([, pts]: [string, any]) => pts.length > 1)
    .map(([gid, pts]: [string, any], i) => ({ nome: grupos.find((g: any) => g.id === gid)?.nome || gid, cor: CORES[i % CORES.length], pontos: pts }))
  const t = d?.total
  const janela = d?.de ? (d.de === d.ate ? d.de.split('-').reverse().join('/') : `${d.de.slice(8)}/${d.de.slice(5, 7)} a ${d.ate.slice(8)}/${d.ate.slice(5, 7)}`) : ''

  return (
    <>
      <Cabecalho titulo="Anúncios e entradas" sub={`Meta Ads cruzado com quem entrou nos grupos · ${janela}`}
        ajuda="Gasto, cliques e miniatura vêm do Meta Ads pela API. Entradas são as pessoas que entraram no grupo vindas daquele anúncio (pelo link com utm). Custo por entrada = gasto ÷ entradas (meta: abaixo de R$ 1,00). Evasão 1d = quem saiu do grupo em até 1 dia. Posicionamento e idade mostram onde e para quem o Meta gastou; o WhatsApp não informa a idade de quem entra, então a evasão por idade sai das campanhas, que são separadas por faixa (21-49, 21-58…).">
        <Periodo base="/anuncios" periodo={periodo} dia={sp.dia} mes={sp.mes} grupo={sp.grupo} />
      </Cabecalho>
      <Aviso erro={mt.erro || d?.erro || null} />
      <FiltroGrupo base="/anuncios" grupos={rg.dados?.grupos || []} atual={sp.grupo} params={sp} />
      {d && !d.erro && (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Stat rotulo="Gasto no Meta" valor={brl(t.gasto)} icone="dinheiro" tom="rosa" detalhe={<span>{d.anuncios.length} anúncios com entrega</span>} />
            <Stat rotulo="Entradas por anúncio" valor={num(t.entradas)} icone="entrada" detalhe={<span>{num(t.cliques)} cliques no anúncio</span>} />
            <StatEscuro rotulo="Custo por entrada" valor={t.entradas ? brl(t.gasto / t.entradas) : '—'} detalhe={<span>meta abaixo de R$ 1,00</span>} />
            <Stat rotulo="Cliques que viraram entrada" valor={t.cliques ? pct((100 * t.entradas) / t.cliques) : '—'} icone="seta" tom="indigo" detalhe={<span>entradas ÷ cliques do Meta</span>} />
          </div>

          <Secao className="mt-6" titulo="Desempenho por anúncio" sub="Ordenado por gasto. Evasão 1d é da última medição diária do anúncio">
            {d.anuncios.length ? (
              <div className="-mx-5 overflow-x-auto">
                <table className="tabela">
                  <thead><tr><th>Criativo</th><th>Anúncio</th><th className="text-right">Gasto</th><th className="text-right">Cliques</th><th className="text-right">CTR</th><th className="text-right">Entradas</th><th className="text-right">Custo/entrada</th><th className="text-right">Evasão 1d</th></tr></thead>
                  <tbody>
                    {d.anuncios.map((x: any) => (
                      <tr key={x.id}>
                        <td className="w-[76px]">
                          {x.thumb
                            ? <a href={x.thumb} target="_blank" rel="noreferrer">{/* eslint-disable-next-line @next/next/no-img-element */}<img src={x.thumb} alt={`Criativo ${x.nome}`} loading="lazy" className="h-14 w-14 rounded-xl border border-borda object-cover" /></a>
                            : <div className="h-14 w-14 rounded-xl bg-fundo" />}
                        </td>
                        <td><div className="font-mono text-xs font-semibold">{x.nome}</div><div className="max-w-[340px] truncate text-[11px] text-apagado">{x.campanha}</div></td>
                        <td className="num text-right font-semibold">{brl(x.gasto)}</td>
                        <td className="num text-right">{num(x.cliques)}</td>
                        <td className="num text-right">{pct(x.ctr)}</td>
                        <td className="num text-right font-semibold">{num(x.entradas)}</td>
                        <td className="text-right">{x.custo_entrada == null ? '—' : <span className={`pilula ${x.custo_entrada <= 1 ? 'bg-esmeralda-fundo text-esmeralda-escuro' : x.custo_entrada <= 1.5 ? 'bg-amber-50 text-amber-800' : 'bg-rose-50 text-rose-700'}`}>{brl(x.custo_entrada)}</span>}</td>
                        <td className="text-right"><Evasao v={x.evasao_1d} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Vazio texto="Nenhum anúncio com entrega nesse período." />}
          </Secao>

          <div className="mt-6 grid gap-6 xl:grid-cols-2">
            <Secao titulo="Por posicionamento" sub="Onde o Meta mostrou o anúncio · gasto (CPC entre parênteses)">
              {d.posicionamentos.length
                ? <BarraH cor="#4f5bd5" moeda itens={d.posicionamentos.slice(0, 8).map((x: any) => ({ rotulo: `${NOME_POS[x.chave] || x.chave} · ${num(x.cliques)} cliques`, valor: x.gasto, extra: <span className="ml-1 font-normal text-apagado">({brl(x.cpc)})</span> }))} />
                : <Vazio texto="Sem dados." />}
            </Secao>
            <Secao titulo="Por idade" sub="Para quem o Meta entregou · gasto (CPC entre parênteses)">
              {d.idades.length
                ? <BarraH cor="#d4891c" moeda itens={d.idades.map((x: any) => ({ rotulo: `${x.chave} anos · ${num(x.cliques)} cliques · CTR ${pct(x.ctr)}`, valor: x.gasto, extra: <span className="ml-1 font-normal text-apagado">({brl(x.cpc)})</span> }))} />
                : <Vazio texto="Sem dados." />}
            </Secao>
          </div>

          <Secao className="mt-6" titulo="Evasão por campanha (faixa de idade)" sub="Cada campanha mira uma faixa de idade; a evasão é a média ponderada dos anúncios dela">
            <div className="-mx-5 overflow-x-auto">
              <table className="tabela">
                <thead><tr><th>Campanha</th><th>Faixa</th><th className="text-right">Gasto</th><th className="text-right">Entradas</th><th className="text-right">Custo/entrada</th><th className="text-right">Evasão 1d</th></tr></thead>
                <tbody>
                  {d.campanhas.map((x: any) => (
                    <tr key={x.campanha}>
                      <td className="max-w-[460px] truncate text-xs">{x.campanha}</td>
                      <td>{x.faixa ? <span className="pilula bg-fundo text-tinta">{x.faixa}</span> : '—'}</td>
                      <td className="num text-right">{brl(x.gasto)}</td>
                      <td className="num text-right">{num(x.entradas)}</td>
                      <td className="num text-right">{x.custo_entrada == null ? '—' : brl(x.custo_entrada)}</td>
                      <td className="text-right"><Evasao v={x.evasao_1d} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Secao>
        </>
      )}
      <Secao className="mt-6" titulo="Membros por grupo" sub="Últimos 7 dias, leitura a cada poucos minutos">
        <Linhas series={series} />
      </Secao>
    </>
  )
}
