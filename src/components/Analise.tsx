import { brl, num } from '@/lib/formato'

/** Rosca de duas partes (ex.: vendas diretas x indiretas), com rótulos sempre visíveis. */
export function Rosca({ a, b, rotuloA, rotuloB }: { a: number; b: number; rotuloA: string; rotuloB: string }) {
  const total = a + b
  const pa = total ? a / total : 0
  const C = 2 * Math.PI * 46
  return (
    <div className="flex flex-wrap items-center gap-6">
      <svg role="img" aria-label={`${Math.round(pa * 100)}% ${rotuloA}`} viewBox="0 0 120 120" className="h-36 w-36 shrink-0">
        <circle cx="60" cy="60" r="46" fill="none" stroke="#dfe3ec" strokeWidth="16" />
        {total > 0 && <circle cx="60" cy="60" r="46" fill="none" stroke="#0f172a" strokeWidth="16" strokeDasharray={`${Math.max(0.001, pa * C - 3)} ${C}`} strokeLinecap="round" transform="rotate(-90 60 60)" />}
        {total > 0 && b > 0 && <circle cx="60" cy="60" r="46" fill="none" stroke="#c6f432" strokeWidth="16" strokeDasharray={`${Math.max(0.001, (1 - pa) * C - 3)} ${C}`} strokeDashoffset={-pa * C} strokeLinecap="round" transform="rotate(-90 60 60)" />}
        <text x="60" y="58" textAnchor="middle" className="font-display" fontWeight="700" fontSize="20" fill="#0f172a">{total ? `${Math.round(pa * 100)}%` : '—'}</text>
        <text x="60" y="74" textAnchor="middle" fontSize="9" fill="#5a6a82">{rotuloA}</text>
      </svg>
      <div className="space-y-3 text-sm">
        <div><div className="flex items-center gap-1.5 text-apagado"><span className="h-2.5 w-2.5 rounded-full bg-noite" />{rotuloA}</div><div className="numero text-xl">{brl(a)}</div></div>
        <div><div className="flex items-center gap-1.5 text-apagado"><span className="h-2.5 w-2.5 rounded-full bg-lima" />{rotuloB}</div><div className="numero text-xl">{brl(b)}</div></div>
      </div>
    </div>
  )
}

/** Barras horizontais grossas: a primeira escura, as outras em lima. */
export function Ranking({ itens }: { itens: { nome: string; valor: number; extra?: string }[] }) {
  const max = Math.max(1, ...itens.map((i) => i.valor))
  return (
    <ul className="space-y-3.5">
      {itens.map((i, k) => (
        <li key={i.nome}>
          <div className="flex items-baseline justify-between gap-3 text-[13px]">
            <span className="truncate font-semibold">{i.nome}</span>
            <span className="num shrink-0 font-bold">{brl(i.valor)}{i.extra ? <span className="ml-1 font-normal text-apagado">· {i.extra}</span> : null}</span>
          </div>
          <div className="mt-1.5 h-2.5 rounded-full bg-fundo">
            <div className={`h-2.5 rounded-full ${k === 0 ? 'bg-noite' : 'bg-lima'}`} style={{ width: `${Math.max(3, (i.valor / max) * 100)}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

/** Funil em degraus, do mais largo ao mais estreito, com a taxa entre um passo e outro. */
export function Funil({ passos }: { passos: { nome: string; valor: number | null }[] }) {
  const cores = ['bg-noite text-white', 'bg-slate-700 text-white', 'bg-slate-500 text-white', 'bg-lima text-noite']
  return (
    <div className="space-y-2">
      {passos.map((p, k) => {
        const ant = k ? passos[k - 1].valor : null
        const taxa = ant && p.valor != null ? `${((100 * p.valor) / ant).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%` : null
        return (
          <div key={p.nome} className={`flex items-center justify-between rounded-2xl px-4 py-3 text-sm ${cores[k] || cores[3]}`} style={{ marginInline: `${k * 5}%` }}>
            <span className="font-medium">{p.nome}</span>
            <span className="num font-bold">{p.valor == null ? '—' : num(p.valor)}{taxa ? <span className="ml-2 text-[11px] font-medium opacity-70">{taxa}</span> : null}</span>
          </div>
        )
      })}
    </div>
  )
}
