'use client'
import { useEffect, useState } from 'react'
import { usePathname, useSearchParams } from 'next/navigation'

/** 01/12 Julio: "quando clico nos grupos continua muito lento". Trocar grupo ou período fica na mesma tela (só muda
 * o ?grupo=), e aí o esqueleto de carregamento não aparece: a tela ficava parada até a página nova chegar. Este
 * componente percebe qualquer clique em link interno e mostra na hora a barra no topo e a tela esmaecida. */
export default function Navegando() {
  const caminho = usePathname()
  const busca = useSearchParams()
  const [ativo, setAtivo] = useState(false)

  useEffect(() => {
    setAtivo(false)
    document.body.removeAttribute('data-navegando')
  }, [caminho, busca])

  useEffect(() => {
    function clique(e: MouseEvent) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
      const a = (e.target as HTMLElement)?.closest?.('a') as HTMLAnchorElement | null
      if (!a || a.target === '_blank' || a.hasAttribute('download')) return
      const u = new URL(a.href, location.href)
      if (u.origin !== location.origin || u.pathname.startsWith('/api/')) return
      if (u.pathname + u.search === location.pathname + location.search) return
      setAtivo(true)
      document.body.setAttribute('data-navegando', '1')
    }
    document.addEventListener('click', clique, true)
    return () => document.removeEventListener('click', clique, true)
  }, [])

  if (!ativo) return null
  return (
    <div className="pointer-events-none fixed inset-x-0 top-0 z-[100] h-1 overflow-hidden bg-lima/30" role="progressbar" aria-label="Carregando">
      <div className="h-full w-1/3 animate-[navega_0.9s_ease-in-out_infinite] bg-esmeralda" />
    </div>
  )
}
