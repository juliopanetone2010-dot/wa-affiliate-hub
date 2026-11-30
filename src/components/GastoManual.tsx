'use client'
import { useState } from 'react'

export default function GastoManual({ hoje }: { hoje: string }) {
  const [dia, setDia] = useState(hoje)
  const [valor, setValor] = useState('')
  const [msg, setMsg] = useState('')
  async function salvar(e: React.FormEvent) {
    e.preventDefault()
    const r = await fetch('/api/painel/gasto', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ dia, valor: Number(valor.replace(',', '.')) }) })
    setMsg(r.ok ? 'Salvo. Recarregue para ver.' : 'Erro ao salvar')
  }
  return (
    <form onSubmit={salvar} className="space-y-2 text-sm">
      <div className="flex gap-2">
        <input type="date" value={dia} onChange={(e) => setDia(e.target.value)} className="campo flex-1" />
        <input inputMode="decimal" placeholder="R$" value={valor} onChange={(e) => setValor(e.target.value)} className="campo w-24" />
      </div>
      <button className="botao-sec w-full">Salvar gasto do dia</button>
      {msg && <div className="text-xs text-esmeralda-escuro">{msg}</div>}
    </form>
  )
}
