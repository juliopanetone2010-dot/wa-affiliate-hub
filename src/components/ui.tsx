import Icone from './Icone'
import { COR_FUNIL, NOME_FUNIL } from '@/lib/formato'

export function Cabecalho({ titulo, sub, children, ajuda }: { titulo: string; sub?: string; children?: React.ReactNode; ajuda?: string }) {
  return (
    <header className="mb-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="numero text-[clamp(30px,3.6vw,46px)] leading-tight">{titulo}</h1>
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

function Sparkline({ valores }: { valores: number[]; cor?: string }) {
  if (valores.length < 2) return null
  const max = Math.max(...valores, 1), min = Math.min(...valores, 0)
  const pts = valores.map((v, i) => [(i / (valores.length - 1)) * 120, 30 - ((v - min) / Math.max(1, max - min)) * 26] as const)
  const linha = pts.map((p) => p.join(',')).join(' ')
  const ult = pts[pts.length - 1]
  return (
    <svg aria-hidden="true" viewBox="0 0 120 34" preserveAspectRatio="none" className="mt-3 h-9 w-full overflow-visible">
      <defs><pattern id="hach-sp" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" stroke="#18181b" strokeWidth="1.2" opacity=".55" /></pattern></defs>
      <polygon points={`0,34 ${linha} 120,34`} fill="url(#hach-sp)" />
      <polyline fill="none" stroke="#18181b" strokeWidth={1.6} vectorEffect="non-scaling-stroke" strokeLinejoin="round" points={linha} />
      <circle cx={ult[0]} cy={ult[1]} r="2.6" fill="#c6f432" stroke="#18181b" strokeWidth="1" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

export function StatEscuro({ rotulo, valor, detalhe }: { rotulo: string; valor: React.ReactNode; detalhe: React.ReactNode }) {
  return (
    <div className="rounded-[30px] bg-noite p-6 text-white shadow-cartao">
      <div className="flex items-center justify-between"><span className="text-[13px] font-medium text-slate-400">{rotulo}</span><span className="h-2 w-2 rounded-full bg-lima" /></div>
      <div className="num numero mt-3 whitespace-nowrap text-[clamp(24px,2.3vw,34px)] leading-none text-white">{valor}</div>
      <div className="mt-3 text-xs text-slate-400">{detalhe}</div>
    </div>
  )
}

export function StatLima({ rotulo, valor, detalhe }: { rotulo: string; valor: React.ReactNode; detalhe: React.ReactNode }) {
  return (
    <div className="rounded-[30px] bg-lima p-6 text-noite shadow-cartao">
      <div className="flex items-center justify-between"><span className="text-[13px] font-semibold text-lima-escuro">{rotulo}</span><span className="h-2 w-2 rounded-full bg-noite" /></div>
      <div className="num numero mt-3 whitespace-nowrap text-[clamp(24px,2.3vw,34px)] leading-none">{valor}</div>
      <div className="mt-3 text-xs text-lima-escuro">{detalhe}</div>
    </div>
  )
}

export function Stat({ rotulo, valor, icone, detalhe, tom = 'esmeralda', delta, serie }: {
  rotulo: string; valor: React.ReactNode; icone: string; detalhe?: React.ReactNode
  tom?: 'esmeralda' | 'indigo' | 'ambar' | 'rosa'; delta?: { texto: string; bom: boolean | null }; serie?: number[]
}) {
  void tom
  return (
    <div className="cartao p-5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[14px] font-medium text-tinta">{rotulo}</span>
        <span className="botao-redondo" aria-hidden="true"><Icone nome={icone} className="h-4 w-4" /></span>
      </div>
      <div className="num numero mt-4 whitespace-nowrap text-[clamp(28px,2.8vw,42px)] leading-none">{valor}</div>
      {serie && <Sparkline valores={serie} />}
      <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-apagado">
        {delta && (
          <span className={`pilula ${delta.bom === null ? 'bg-white text-slate-600' : delta.bom ? 'bg-lima text-noite' : 'bg-rose-100 text-rose-700'}`}>{delta.texto}</span>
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

export function Secao({ titulo, sub, acao, children, className = '', id, href }: {
  titulo: string; sub?: string; acao?: React.ReactNode; children: React.ReactNode; className?: string; id?: string; href?: string
}) {
  return (
    <section id={id} className={`cartao ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 px-6 pt-6">
        <div className="min-w-0">
          <h2 className="titulo-sec">{titulo}</h2>
          {sub && <p className="mt-1 text-xs text-apagado">{sub}</p>}
        </div>
        <div className="flex items-center gap-2">
          {acao}
          {href && <a href={href} aria-label={`Abrir ${titulo}`} className="botao-redondo"><Icone nome="seta" className="h-4 w-4" /></a>}
        </div>
      </div>
      <div className="p-6 pt-4">{children}</div>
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
