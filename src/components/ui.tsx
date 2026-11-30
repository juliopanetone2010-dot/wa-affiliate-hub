import Icone from './Icone'
import { COR_FUNIL, NOME_FUNIL } from '@/lib/formato'

export function Cabecalho({ titulo, sub, children, ajuda }: { titulo: string; sub?: string; children?: React.ReactNode; ajuda?: string }) {
  return (
    <header className="mb-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="numero text-[30px]">{titulo}</h1>
          {sub && <p className="mt-1 text-sm text-apagado">{sub}</p>}
        </div>
        {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
      </div>
      {ajuda && (
        <details className="group mt-4 rounded-2xl border border-borda bg-white/70 px-4 py-3 text-[13px] leading-relaxed text-apagado">
          <summary className="flex cursor-pointer list-none items-center gap-2 font-semibold text-tinta">
            <span className="grid h-5 w-5 place-items-center rounded-full bg-esmeralda-fundo text-[11px] font-bold text-esmeralda-escuro">?</span>
            O que tem nesta tela
            <span className="ml-auto text-xs font-normal text-apagado group-open:hidden">abrir</span>
          </summary>
          <p className="mt-2">{ajuda}</p>
        </details>
      )}
    </header>
  )
}

export type Alerta = { tom: 'perigo' | 'atencao' | 'ok'; titulo: string; texto: string; link?: string }

export function Alertas({ itens }: { itens: Alerta[] }) {
  const cor = { perigo: 'bg-rose-50', atencao: 'bg-amber-50', ok: 'bg-esmeralda-fundo' }
  const ponto = { perigo: 'bg-rose-600', atencao: 'bg-amber-500', ok: 'bg-esmeralda' }
  return (
    <ul className="space-y-2">
      {itens.map((a, i) => (
        <li key={i} className={`flex gap-3 rounded-xl p-3 text-[13px] ${cor[a.tom]}`}>
          <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${ponto[a.tom]}`} />
          <div><b>{a.titulo}</b> {a.texto} {a.link && <a href={a.link} className="font-semibold text-esmeralda-escuro hover:underline">Resolver</a>}</div>
        </li>
      ))}
    </ul>
  )
}

function Sparkline({ valores, cor }: { valores: number[]; cor: string }) {
  if (valores.length < 2) return null
  const max = Math.max(...valores, 1), min = Math.min(...valores, 0)
  const pts = valores.map((v, i) => `${(i / (valores.length - 1)) * 120},${26 - ((v - min) / Math.max(1, max - min)) * 24}`).join(' ')
  return (
    <svg aria-hidden="true" viewBox="0 0 120 28" preserveAspectRatio="none" className="mt-3 h-7 w-full">
      <polyline fill="none" stroke={cor} strokeWidth={2} vectorEffect="non-scaling-stroke" strokeLinejoin="round" points={pts} />
    </svg>
  )
}

export function StatEscuro({ rotulo, valor, detalhe }: { rotulo: string; valor: React.ReactNode; detalhe: React.ReactNode }) {
  return (
    <div className="rounded-[26px] bg-noite p-5 text-white shadow-cartao">
      <div className="flex items-center justify-between"><span className="text-[13px] font-medium text-slate-400">{rotulo}</span><span className="h-2 w-2 rounded-full bg-lima" /></div>
      <div className="num numero mt-3 whitespace-nowrap text-[clamp(24px,2.3vw,34px)] leading-none text-white">{valor}</div>
      <div className="mt-3 text-xs text-slate-400">{detalhe}</div>
    </div>
  )
}

export function Stat({ rotulo, valor, icone, detalhe, tom = 'esmeralda', delta, serie }: {
  rotulo: string; valor: React.ReactNode; icone: string; detalhe?: React.ReactNode
  tom?: 'esmeralda' | 'indigo' | 'ambar' | 'rosa'; delta?: { texto: string; bom: boolean | null }; serie?: number[]
}) {
  const cores = {
    esmeralda: 'bg-esmeralda-fundo text-esmeralda-escuro',
    indigo: 'bg-indigo-50 text-indigo-600',
    ambar: 'bg-amber-50 text-amber-700',
    rosa: 'bg-rose-50 text-rose-600',
  }[tom]
  return (
    <div className="cartao p-5">
      <div className="flex items-center justify-between">
        <span className="text-[13px] font-medium text-apagado">{rotulo}</span>
        <span className={`grid h-9 w-9 place-items-center rounded-xl ${cores}`}><Icone nome={icone} className="h-[18px] w-[18px]" /></span>
      </div>
      <div className="num numero mt-3 whitespace-nowrap text-[clamp(24px,2.3vw,34px)] leading-none">{valor}</div>
      {serie && <Sparkline valores={serie} cor={{ esmeralda: '#0f9f73', indigo: '#4f5bd5', ambar: '#d4891c', rosa: '#be4b8f' }[tom]} />}
      <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-apagado">
        {delta && (
          <span className={`pilula ${delta.bom === null ? 'bg-slate-100 text-slate-600' : delta.bom ? 'bg-esmeralda-fundo text-esmeralda-escuro' : 'bg-rose-50 text-rose-600'}`}>{delta.texto}</span>
        )}
        {detalhe}
      </div>
    </div>
  )
}

export function Funil({ f }: { f: string }) {
  const cor = COR_FUNIL[f] || '#64748b'
  return (
    <span className="pilula bg-slate-100 text-slate-700">
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: cor }} />
      {NOME_FUNIL[f] || f}
    </span>
  )
}

export function Aviso({ erro }: { erro: string | null }) {
  if (!erro) return null
  return (
    <div className="mb-6 flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
      <Icone nome="alerta" className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        <b>Não consegui ler o VPS.</b> {erro}. Confira <code>PAINEL_API_URL</code> e <code>PAINEL_API_TOKEN</code> na Vercel e se o serviço
        <code> painel-api</code> está ativo no servidor.
      </div>
    </div>
  )
}

export function Vazio({ texto }: { texto: string }) {
  return <div className="px-5 py-10 text-center text-sm text-apagado">{texto}</div>
}

export function Secao({ titulo, sub, acao, children, className = '', id }: {
  titulo: string; sub?: string; acao?: React.ReactNode; children: React.ReactNode; className?: string; id?: string
}) {
  return (
    <section id={id} className={`cartao ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 pt-5">
        <div className="min-w-0">
          <h2 className="titulo-sec">{titulo}</h2>
          {sub && <p className="mt-0.5 text-xs text-apagado">{sub}</p>}
        </div>
        {acao}
      </div>
      <div className="p-5 pt-4">{children}</div>
    </section>
  )
}

export function Foto({ src, alt, className = 'h-14 w-14' }: { src?: string; alt: string; className?: string }) {
  return src ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={src} alt={alt} loading="lazy" className={`${className} shrink-0 rounded-xl border border-borda bg-white object-contain p-1`} />
  ) : (
    <div className={`${className} grid shrink-0 place-items-center rounded-xl bg-fundo text-apagado`}><Icone nome="oferta" /></div>
  )
}
