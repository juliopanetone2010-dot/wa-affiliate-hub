import Link from 'next/link'
import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Funil, Secao, Vazio } from '@/components/ui'
import BarraH from '@/components/BarraH'
import { brl, num } from '@/lib/formato'
import ChavesEspelho from '@/components/ChavesEspelho'

const SIT: Record<string, string> = {
  espelho: 'bg-esmeralda-fundo text-esmeralda-escuro', ignorado: 'bg-slate-100 text-slate-600', so_leitura: 'bg-slate-100 text-slate-600',
  descartado: 'bg-rose-50 text-rose-700', erro: 'bg-rose-50 text-rose-700', amazon: 'bg-amber-50 text-amber-800',
}

export default async function Concorrentes({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams
  const horas = sp.horas || '24'
  const funil = sp.funil || ''
  const ordem = sp.ordem || 'ofertas'
  const minimo = Number(sp.min || 0)
  const url = (m: Record<string, string>) => {
    const q = new URLSearchParams({ horas, funil, ordem, min: String(minimo), ...m })
    return `/concorrentes?${q.toString()}`
  }
  const { dados, erro } = await painelSeguro(`concorrentes?horas=${horas}${funil ? `&funil=${funil}` : ''}`)
  // 30/11 Julio: "coloca opção filtrar por membros" (ordenar e mínimo de membros); canal não tem contagem
  const grupos = (dados?.grupos || [])
    .filter((g: any) => !minimo || (g.membros || 0) >= minimo)
    .sort((a: any, b: any) => ordem === 'membros' ? (b.membros || 0) - (a.membros || 0)
      : ordem === 'aproveitadas' ? (b.aproveitamento_pct || 0) - (a.aproveitamento_pct || 0) : 0)
  const nichos = (dados?.nichos || []).filter(([n]: [string]) => n !== 'outros').slice(0, 10)

  return (
    <>
      <Cabecalho ajuda="Os grupos de concorrentes que o espelho lê. Para cada um: quantas ofertas postou no período, por hora, quanto aproveitamos (entrou na nossa fila), os nichos e as lojas. Clique no grupo para ver as últimas ofertas e o que o espelho fez com cada uma." titulo="Grupos concorrentes" sub={`O que os grupos espelhados postaram nas últimas ${horas} h e o que o nosso espelho fez com cada oferta`}>
        <div className="flex rounded-full bg-white p-1 shadow-cartao">
          {['6', '24', '72'].map((h) => <Link key={h} href={url({ horas: h })} className={`aba ${horas === h ? 'aba-ativa' : ''}`}>{h} h</Link>)}
        </div>
        <div className="flex rounded-full bg-white p-1 shadow-cartao">
          {[['', 'Todos'], ['casa', 'Casa'], ['mercado', 'Mercado'], ['perfume', 'Perfume']].map(([v, n]) => <Link key={v} href={url({ funil: v })} className={`aba ${funil === v ? 'aba-ativa' : ''}`}>{n}</Link>)}
        </div>
      </Cabecalho>
      <div className="mb-5 flex flex-wrap items-center gap-2 text-[13px]">
        <span className="text-apagado">Ordenar</span>
        <div className="flex rounded-full bg-white p-1 shadow-cartao">
          {[['ofertas', 'Mais ofertas'], ['membros', 'Mais membros'], ['aproveitadas', 'Mais aproveitadas']].map(([v, n]) => <Link key={v} href={url({ ordem: v })} className={`aba ${ordem === v ? 'aba-ativa' : ''}`}>{n}</Link>)}
        </div>
        <span className="ml-2 text-apagado">Membros</span>
        <div className="flex rounded-full bg-white p-1 shadow-cartao">
          {[0, 300, 500, 700, 800].map((m) => <Link key={m} href={url({ min: String(m) })} className={`aba ${minimo === m ? 'aba-ativa' : ''}`}>{m ? `${m}+` : 'Todos'}</Link>)}
        </div>
        {minimo > 0 && <span className="text-xs text-apagado">{grupos.length} grupos · canais ficam de fora (o WhatsApp não mostra membros)</span>}
      </div>
      <Aviso erro={erro} />
      {dados && (
        <div className="grid gap-6 xl:grid-cols-[1fr_340px]">
          <div className="space-y-4">
            {grupos.length ? grupos.map((g: any) => (
              <details key={g.grupo} className="cartao group">
                <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-6 gap-y-2 p-5">
                  <div className="min-w-[220px] flex-1">
                    <div className="font-semibold">{g.grupo}</div>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {(g.funis || [g.funil]).map((f: string) => <Funil key={f} f={f} />)}
                      {g.nichos.slice(0, 3).map(([n, q]: [string, number]) => <span key={n} className="pilula bg-fundo text-apagado">{n} · {q}</span>)}
                    </div>
                  </div>
                  <div className="num text-right"><div className="text-lg font-bold">{g.canal ? 'canal' : g.membros ? num(g.membros) : '—'}</div><div className="text-[11px] text-apagado">membros</div></div>
                  <div className="num text-right"><div className="text-lg font-bold">{g.msgs}</div><div className="text-[11px] text-apagado">ofertas · {g.por_hora}/h</div></div>
                  <div className="num text-right"><div className="text-lg font-bold text-esmeralda-escuro">{g.aproveitamento_pct}%</div><div className="text-[11px] text-apagado">aproveitadas</div></div>
                  <div className="text-right text-[11px] text-apagado">última<br />{g.ultima.slice(11)}</div>
                </summary>
                <div className="border-t border-borda px-5 py-3">
                  <div className="mb-3 rounded-xl bg-fundo p-3"><ChavesEspelho grupo={g.grupo} config={g.config || {}} /></div>
                  <div className="mb-2 flex flex-wrap gap-1.5 text-[11px]">
                    {g.lojas.map(([l, q]: [string, number]) => <span key={l} className="pilula bg-fundo text-apagado">{l} {q}</span>)}
                  </div>
                  <ul className="divide-y divide-borda text-[13px]">
                    {g.ultimas.map((o: any, i: number) => (
                      <li key={i} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
                        <span className="w-11 shrink-0 text-[11px] text-apagado">{o.data.slice(11)}</span>
                        <span className="min-w-0 flex-1 basis-40 truncate">{o.nome || <i className="text-apagado">sem nome</i>}</span>
                        <span className="num shrink-0 font-semibold">{o.por ? brl(o.por) : ''}</span>
                        <span className="flex min-w-0 shrink flex-col items-end gap-0.5 max-sm:w-full max-sm:items-start">
                          <span className={`pilula ${SIT[o.situacao] || 'bg-fundo text-apagado'}`}>{o.situacao === 'so_leitura' ? 'só leitura' : o.situacao}</span>
                          {o.motivo && <span className="max-w-full truncate text-[10px] text-apagado sm:max-w-[260px]" title={o.motivo}>{o.motivo}</span>}
                          {o.situacao === 'ignorado' && o.nome && /afiliado/.test(o.motivo || '') && (
                            <a href={`/garimpo?q=${encodeURIComponent(o.nome.split(' ').slice(0, 5).join(' ').toLowerCase())}`} className="text-[10px] font-semibold text-esmeralda-escuro hover:underline">procurar no ML</a>
                          )}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              </details>
            )) : <Secao titulo="Sem leitura"><Vazio texto="Nenhuma mensagem de concorrente no período." /></Secao>}
          </div>
          <div className="space-y-6 xl:sticky xl:top-6 xl:self-start">
            <Secao titulo="Nichos mais postados" sub={`${dados.total.toLocaleString('pt-BR')} ofertas lidas`}>
              <BarraH itens={nichos.map(([n, q]: [string, number]) => ({ rotulo: n, valor: q }))} cor="#4f5bd5" />
            </Secao>
            <Secao titulo="Como ler" sub="Situação de cada oferta no espelho">
              <ul className="space-y-1.5 text-xs text-apagado">
                <li><b className="text-tinta">espelho</b>: entrou na nossa fila ou foi postada</li>
                <li><b className="text-tinta">ignorado</b>: loja fora (Shopee etc.) ou sem link útil</li>
                <li><b className="text-tinta">so_leitura</b>: grupo só observado (não espelha)</li>
                <li><b className="text-tinta">amazon</b>: aguardando conferência de preço no Chrome</li>
                <li><b className="text-tinta">descartado</b>: preço pior na loja ou desconto fraco</li>
              </ul>
            </Secao>
          </div>
        </div>
      )}
    </>
  )
}
