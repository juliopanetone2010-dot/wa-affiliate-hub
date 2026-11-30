'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useEffect, useState } from 'react'
import Icone from './Icone'
import AtivarAvisos from './AtivarAvisos'

// Menu na lateral (30/11 Julio: "prefiro as opções do lado"), no estilo do desenho: painel branco, item ativo escuro
// com ícone lima. No celular vira uma faixa de pílulas no topo.
export const MENU = [
  { titulo: 'Operação', itens: [
    { href: '/', nome: 'Visão geral', icone: 'painel' },
    { href: '/ofertas', nome: 'Ofertas', icone: 'oferta' },
    { href: '/fila', nome: 'Fila', icone: 'fila' },
    { href: '/acoes', nome: 'Ações', icone: 'raio' },
  ] },
  { titulo: 'Inteligência', itens: [
    { href: '/inteligencia', nome: 'O que postar', icone: 'ia' },
    { href: '/garimpo', nome: 'Garimpar', icone: 'radar' },
    { href: '/link', nome: 'Postar link', icone: 'link' },
    { href: '/concorrentes', nome: 'Concorrentes', icone: 'radar' },
    { href: '/interagir', nome: 'Interagir', icone: 'pessoas' },
  ] },
  { titulo: 'Crescimento', itens: [
    { href: '/anuncios', nome: 'Anúncios', icone: 'anuncio' },
    { href: '/roi', nome: 'ROI', icone: 'dinheiro' },
  ] },
  { titulo: 'Sistema', itens: [
    { href: '/numeros', nome: 'Números', icone: 'pessoas' },
    { href: '/conexoes', nome: 'Conexões', icone: 'link' },
    { href: '/notificacoes', nome: 'Avisos', icone: 'sino' },
    { href: '/sistema', nome: 'Saúde', icone: 'sistema' },
  ] },
]

const ativo = (p: string, href: string) => (href === '/' ? p === '/' : p.startsWith(href))

function useNumerosOk(p: string) {
  const [ok, setOk] = useState<boolean | null>(null)
  useEffect(() => {
    fetch('/api/painel/whatsapp').then((r) => r.json())
      .then((d) => setOk(Array.isArray(d.sessoes) ? d.sessoes.every((s: { status: string }) => s.status === 'WORKING') : null))
      .catch(() => setOk(null))
  }, [p])
  return ok
}

function Ponto({ ok }: { ok: boolean | null }) {
  if (ok === null) return null
  return <span className={`ml-auto h-1.5 w-1.5 rounded-full ${ok ? 'bg-esmeralda' : 'bg-perigo'}`} title={ok ? 'números conectados' : 'número desconectado'} />
}

export default function Sidebar() {
  const p = usePathname()
  const numerosOk = useNumerosOk(p)

  return (
    <>
      {/* computador: coluna fixa à esquerda */}
      <aside className="sticky top-0 hidden h-screen w-[248px] shrink-0 p-4 pr-0 lg:block">
        <div className="flex h-full flex-col rounded-[28px] bg-white p-4 shadow-cartao">
          <Link href="/" className="mb-5 flex items-center gap-2.5 px-1">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-noite text-lima"><Icone nome="ok" className="h-4 w-4" /></span>
            <span className="leading-tight">
              <span className="block font-display text-[15px] font-semibold tracking-tight">Conferidos</span>
              <span className="block text-[11px] text-apagado">central dos grupos</span>
            </span>
          </Link>
          <nav aria-label="Seções" className="-mx-1 flex-1 space-y-4 overflow-y-auto px-1 [scrollbar-width:thin]">
            {MENU.map((g) => (
              <div key={g.titulo}>
                <p className="mb-1 px-3 text-[10.5px] font-semibold uppercase tracking-[0.08em] text-apagado/80">{g.titulo}</p>
                <div className="space-y-0.5">
                  {g.itens.map((i) => {
                    const a = ativo(p, i.href)
                    return (
                      <Link key={i.href} href={i.href} aria-current={a ? 'page' : undefined}
                        className={`flex items-center gap-2.5 rounded-full px-3 py-2 text-[13.5px] font-medium transition ${a ? 'bg-noite text-white' : 'text-apagado hover:bg-painel hover:text-tinta'}`}>
                        <Icone nome={i.icone} className={`h-4 w-4 ${a ? 'text-lima' : ''}`} />
                        {i.nome}
                        {i.href === '/numeros' && <Ponto ok={numerosOk} />}
                      </Link>
                    )
                  })}
                </div>
              </div>
            ))}
          </nav>
          <div className="mt-3 rounded-2xl bg-lima p-3 text-noite">
            <p className="text-[10.5px] font-semibold uppercase tracking-wide opacity-70">tag Amazon dos grupos</p>
            <p className="font-mono text-[12px] font-bold">conferidosgrupo-20</p>
          </div>
        </div>
      </aside>

      {/* celular e tablet: faixa no topo */}
      <header className="sticky top-0 z-30 bg-fundo/90 backdrop-blur lg:hidden">
        <div className="flex items-center gap-2 px-3 py-2.5">
          <Link href="/" aria-label="Conferidos" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-noite text-lima">
            <Icone nome="ok" className="h-4 w-4" />
          </Link>
          <nav aria-label="Seções" className="flex min-w-0 flex-1 gap-1 overflow-x-auto [scrollbar-width:none]">
            {MENU.flatMap((g) => g.itens).map((i) => {
              const a = ativo(p, i.href)
              return (
                <Link key={i.href} href={i.href} aria-current={a ? 'page' : undefined}
                  className={`flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-2 text-[13px] font-medium ${a ? 'bg-noite text-white' : 'bg-white text-apagado'}`}>
                  <Icone nome={i.icone} className={`h-4 w-4 ${a ? 'text-lima' : ''}`} />
                  {i.nome}
                </Link>
              )
            })}
          </nav>
          <AtivarAvisos modo="sino" />
        </div>
      </header>
    </>
  )
}
