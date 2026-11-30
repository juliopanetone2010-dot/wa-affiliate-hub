'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useEffect, useState } from 'react'
import Icone from './Icone'

export const MENU = [
  { titulo: 'Operação', itens: [
    { href: '/', nome: 'Visão geral', curto: 'Geral', icone: 'painel' },
    { href: '/ofertas', nome: 'Ofertas postadas', curto: 'Ofertas', icone: 'oferta' },
    { href: '/fila', nome: 'Fila do espelho', curto: 'Fila', icone: 'fila' },
    { href: '/acoes', nome: 'Ações pedidas', curto: 'Ações', icone: 'raio' },
  ] },
  { titulo: 'Inteligência', itens: [
    { href: '/inteligencia', nome: 'O que postar', curto: 'Postar', icone: 'ia' },
    { href: '/garimpo', nome: 'Garimpar agora', curto: 'Garimpar', icone: 'radar' },
    { href: '/concorrentes', nome: 'Concorrentes', curto: 'Concorrentes', icone: 'radar' },
  ] },
  { titulo: 'Crescimento', itens: [
    { href: '/anuncios', nome: 'Anúncios e entradas', curto: 'Anúncios', icone: 'anuncio' },
    { href: '/roi', nome: 'ROI e comissões', curto: 'ROI', icone: 'dinheiro' },
  ] },
  { titulo: 'Sistema', itens: [
    { href: '/numeros', nome: 'Números WhatsApp', curto: 'Números', icone: 'pessoas' },
    { href: '/conexoes', nome: 'Conexões', curto: 'Conexões', icone: 'link' },
    { href: '/notificacoes', nome: 'Notificações', curto: 'Avisos', icone: 'alerta' },
    { href: '/sistema', nome: 'Saúde e log', curto: 'Sistema', icone: 'sistema' },
  ] },
]

function ativo(p: string, href: string) {
  return href === '/' ? p === '/' : p.startsWith(href)
}

export default function Sidebar() {
  const p = usePathname()
  // ponto verde/vermelho no menu: todos os números do servidor conectados?
  const [numerosOk, setNumerosOk] = useState<boolean | null>(null)
  useEffect(() => {
    fetch('/api/painel/whatsapp').then((r) => r.json())
      .then((d) => setNumerosOk(Array.isArray(d.sessoes) ? d.sessoes.every((s: { status: string }) => s.status === 'WORKING') : null))
      .catch(() => setNumerosOk(null))
  }, [p])
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[248px] flex-col border-r border-borda bg-white lg:flex">
        <div className="flex h-16 items-center gap-2.5 px-6">
          <div className="grid h-8 w-8 place-items-center rounded-xl bg-esmeralda text-white">
            <Icone nome="ok" className="h-4 w-4" />
          </div>
          <div className="leading-tight">
            <div className="text-[15px] font-bold tracking-tight">Conferidos</div>
            <div className="text-[11px] text-apagado">central dos grupos</div>
          </div>
        </div>
        <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
          {MENU.map((g) => (
            <div key={g.titulo}>
              <div className="rotulo px-3 pb-2">{g.titulo}</div>
              <ul className="space-y-0.5">
                {g.itens.map((i) => {
                  const a = ativo(p, i.href)
                  return (
                    <li key={i.href}>
                      <Link href={i.href} className={`flex items-center gap-3 rounded-xl px-3 py-2 text-[13.5px] font-medium ${a ? 'bg-esmeralda-fundo text-esmeralda-escuro' : 'text-apagado hover:bg-fundo hover:text-tinta'}`}>
                        <Icone nome={i.icone} className={`h-[18px] w-[18px] ${a ? 'text-esmeralda' : ''}`} />
                        {i.nome}
                        {i.href === '/numeros' && numerosOk !== null && (
                          <span title={numerosOk ? 'todos conectados' : 'número fora do ar'} className={`ml-auto h-2 w-2 rounded-full ${numerosOk ? 'bg-esmeralda' : 'bg-perigo'}`} />
                        )}
                      </Link>
                    </li>
                  )
                })}
              </ul>
            </div>
          ))}
        </nav>
        <div className="m-3 rounded-2xl bg-tinta p-4 text-white">
          <div className="text-[13px] font-semibold">Tag Amazon dos grupos</div>
          <div className="mt-1 font-mono text-xs text-emerald-300">conferidosgrupo-20</div>
          <div className="mt-2 text-[11px] leading-relaxed text-slate-400">Dados lidos do VPS a cada abertura. Os botões rodam no VPS em até 1 minuto.</div>
        </div>
      </aside>
      <nav className="sticky top-0 z-30 flex gap-1 overflow-x-auto border-b border-borda bg-white px-3 py-2 lg:hidden">
        {MENU.flatMap((g) => g.itens).map((i) => (
          <Link key={i.href} href={i.href} className={`aba whitespace-nowrap ${ativo(p, i.href) ? 'bg-esmeralda-fundo text-esmeralda-escuro' : ''}`}>{i.curto}</Link>
        ))}
      </nav>
    </>
  )
}
