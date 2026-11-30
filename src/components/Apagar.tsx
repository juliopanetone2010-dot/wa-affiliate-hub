'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'

// 30/11 Julio: "coloca opção de apagar". Apaga o pedido (ou um item da fila do painel) antes de o servidor rodar.
export default function Apagar({ id, chave, nome }: { id: string; chave?: string; nome?: string }) {
  const router = useRouter()
  const [estado, setEstado] = useState<'' | 'ocupado' | 'ok' | string>('')
  if (estado === 'ok') return <span className="text-[11px] text-apagado">apagado</span>
  return (
    <span className="inline-flex flex-col items-end">
      <button disabled={estado === 'ocupado'} title="Apagar este pedido"
        onClick={async () => {
          if (!confirm(chave ? `Tirar da fila do painel?\n\n${nome || chave}` : 'Apagar este pedido? Ele não vai rodar.')) return
          setEstado('ocupado')
          const r = await fetch('/api/painel/cancelar', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, chave }) })
          const j = await r.json().catch(() => ({}))
          setEstado(r.ok && j.ok ? 'ok' : j.erro || 'não deu')
          if (r.ok) router.refresh()
        }}
        className="rounded-full border border-borda bg-white px-2.5 py-1 text-[11px] font-medium text-perigo hover:bg-rose-50 disabled:opacity-50">
        {estado === 'ocupado' ? '…' : 'Apagar'}
      </button>
      {estado && estado !== 'ocupado' && <span className="mt-1 max-w-[160px] text-right text-[10px] text-perigo">{estado}</span>}
    </span>
  )
}
