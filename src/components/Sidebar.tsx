'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useEffect, useState } from 'react'
import Icone from './Icone'

// Navegação no topo, em pílulas (estilo do "Product Sales Performance" do Behance): item ativo escuro.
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
    { href: '/concorrentes', nome: 'Concorrentes', icone: 'radar' },
  ] },
  { titulo: 'Crescimento', itens: [
    { href: '/anuncios', nome: 'Anúncios', icone: 'anuncio' },
    { href: '/roi', nome: 'ROI', icone: 'dinheiro' },
  ] },
  { titulo: 'Sistema', itens: [
    { href: '/numeros', nome: 'Números', icone: 'pessoas' },
    { href: '/conexoes', nome: 'Conexões', icone: 'link' },
    { href: '/notificacoes', nome: 'Avisos', icone: 'alerta' },
    { href: '/sistema', nome: 'Saúde', icone: 'sistema' },
  ] },
]

const ativo = (p: string, href: string) => (href === '/' ? p === '/' : p.startsWith(href))

export default function Sidebar() {
  const p = usePathname()
  const [numerosOk, setNumerosOk] = useState<boolean | null>(null)
  useEffect(() => {
    fetch('/api/painel/whatsapp').then((r) => r.json())
      .then((d) => setNumerosOk(Array.isArray(d.sessoes) ? d.sessoes.every((s: { status: string }) => s.status === 'WORKING') : null))
      .catch(() => setNumerosOk(null))
  }, [p])
  const grupoAtivo = MENU.find((g) => g.itens.some((i) => ativo(p, i.href)))?.titulo

  return (
    <header className="sticky top-0 z-30 bg-fundo/85 backdrop-blur">
      <div className="mx-auto flex max-w-[1500px] items-center gap-3 px-4 py-3 sm:px-8">
        <Link href="/" className="flex shrink-0 items-center gap-2.5 pr-2">
          <span className="grid h-10 w-10 place-items-center rounded-full bg-noite text-lima"><Icone nome="ok" className="h-4 w-4" /></span>
          <span className="hidden leading-tight md:block">
            <span className="block text-[15px] font-semibold tracking-tight">Conferidos</span>
            <span className="block text-[11px] text-apagado">central dos grupos</span>
          </span>
        </Link>
        <nav aria-label="Seções" className="flex min-w-0 flex-1 gap-1.5 overflow-x-auto py-1 [scrollbar-width:none]">
          {MENU.map((g) => (
            <div key={g.titulo} className={`flex shrink-0 items-center gap-1 rounded-full p-1 ${grupoAtivo === g.titulo ? 'bg-white shadow-cartao' : ''}`}>
              {g.itens.map((i) => {
                const a = ativo(p, i.href)
                return (
                  <Link key={i.href} href={i.href} aria-current={a ? 'page' : undefined}
                    className={`flex items-center gap-1.5 whitespace-nowrap rounded-full px-3.5 py-2 text-[13px] font-medium transition ${a ? 'bg-noite text-white' : 'text-apagado hover:bg-white hover:text-tinta'}`}>
                    <Icone nome={i.icone} className={`h-4 w-4 ${a ? 'text-lima' : ''}`} />
                    {i.nome}
                    {i.href === '/numeros' && numerosOk !== null && <span className={`h-1.5 w-1.5 rounded-full ${numerosOk ? 'bg-esmeralda' : 'bg-perigo'}`} />}
                  </Link>
                )
              })}
            </div>
          ))}
        </nav>
        <span className="hidden shrink-0 rounded-full bg-lima px-3 py-2 font-mono text-[11px] font-bold text-noite xl:block" title="tag Amazon dos grupos">conferidosgrupo-20</span>
      </div>
    </header>
  )
}
