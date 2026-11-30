import Icone from './Icone'
import { COR_FUNIL, NOME_FUNIL } from '@/lib/formato'

export function Cabecalho({ titulo, sub, children }: { titulo: string; sub?: string; children?: React.ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-[26px] font-bold tracking-tight">{titulo}</h1>
        {sub && <p className="mt-1 text-sm text-apagado">{sub}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </header>
  )
}

export function Stat({ rotulo, valor, icone, detalhe, tom = 'esmeralda', delta }: {
  rotulo: string; valor: React.ReactNode; icone: string; detalhe?: React.ReactNode
  tom?: 'esmeralda' | 'indigo' | 'ambar' | 'rosa'; delta?: { texto: string; bom: boolean | null }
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
      <div className="num mt-3 text-[28px] font-bold leading-none tracking-tight">{valor}</div>
      <div className="mt-2.5 flex items-center gap-2 text-xs text-apagado">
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

export function Secao({ titulo, sub, acao, children, className = '' }: {
  titulo: string; sub?: string; acao?: React.ReactNode; children: React.ReactNode; className?: string
}) {
  return (
    <section className={`cartao ${className}`}>
      <div className="flex items-start justify-between gap-3 px-5 pt-5">
        <div>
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
