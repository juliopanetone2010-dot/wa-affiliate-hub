import Link from 'next/link'

const OPCOES: [string, string][] = [['hoje', 'Hoje'], ['ontem', 'Ontem'], ['7d', '7 dias'], ['30d', '30 dias'], ['mes', 'Este mês'], ['mes_passado', 'Mês passado']]

/** Seletor de período + escolher um dia ou um mês exato (formulário GET, funciona sem JS). */
export default function Periodo({ base, periodo, dia, mes, grupo }: { base: string; periodo: string; dia?: string; mes?: string; grupo?: string }) {
  const g = grupo ? `&grupo=${encodeURIComponent(grupo)}` : ''
  return (
    <div className="flex flex-wrap items-center gap-2">
      <nav aria-label="Período" className="flex flex-wrap rounded-full bg-white p-1 shadow-cartao">
        {OPCOES.map(([v, n]) => (
          <Link key={v} href={`${base}?periodo=${v}${g}`} className={`aba ${!dia && !mes && periodo === v ? 'aba-ativa' : ''}`}>{n}</Link>
        ))}
      </nav>
      <form action={base} className="flex items-center gap-2">
        <label htmlFor={`dia-${base}`} className="sr-only">Escolher dia</label>
        <input id={`dia-${base}`} type="date" name="dia" defaultValue={dia} className={`campo ${dia ? 'border-esmeralda' : ''}`} />
        {grupo && <input type="hidden" name="grupo" value={grupo} />}
        <button className="botao-sec">Ver dia</button>
      </form>
      <form action={base} className="flex items-center gap-2">
        <label htmlFor={`mes-${base}`} className="sr-only">Escolher mês</label>
        <input id={`mes-${base}`} type="month" name="mes" defaultValue={mes} className={`campo ${mes ? 'border-esmeralda' : ''}`} />
        {grupo && <input type="hidden" name="grupo" value={grupo} />}
        <button className="botao-sec">Ver mês</button>
      </form>
    </div>
  )
}
