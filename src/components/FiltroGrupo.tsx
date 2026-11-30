import Link from 'next/link'

const curto = (n: string) => n.replace('Conferidos ', '').replace('Ofertas da ', '').replace(' | Conferidos', '').replace('Ofertas de ', '')

/** Pílulas "Todos os grupos / grupo X" que mantêm os outros filtros da URL. */
export default function FiltroGrupo({ base, grupos, atual, params }: {
  base: string; grupos: { id: string; nome: string }[]; atual?: string; params: Record<string, string | undefined>
}) {
  if (!grupos?.length) return null
  const href = (g: string) => {
    const q = new URLSearchParams()
    for (const [k, v] of Object.entries(params)) if (v && k !== 'grupo') q.set(k, v)
    if (g) q.set('grupo', g)
    const t = q.toString()
    return t ? `${base}?${t}` : base
  }
  const pill = (on: boolean) => `whitespace-nowrap rounded-full border px-3.5 py-2 text-[13px] font-medium transition ${on ? 'border-noite bg-noite text-white' : 'border-white bg-white/70 text-apagado hover:bg-white hover:text-tinta'}`
  return (
    <nav aria-label="Grupo" className="-mt-2 mb-5 flex gap-1.5 overflow-x-auto pb-1 [scrollbar-width:none]">
      <Link href={href('')} className={pill(!atual)}>Todos os grupos</Link>
      {grupos.map((g) => <Link key={g.id} href={href(g.id)} className={pill(atual === g.id)}>{curto(g.nome)}</Link>)}
    </nav>
  )
}
