'use client'
import { useState } from 'react'
import { useRouter } from 'next/navigation'

async function post(corpo: unknown) {
  const r = await fetch('/api/painel/conexao', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })
  const j = await r.json().catch(() => ({}))
  return { ok: r.ok && j.ok !== false, msg: j.msg || j.erro || (r.ok ? 'ok' : `erro ${r.status}`) }
}

export function FormCurl({ tipo }: { tipo: 'ml' | 'amazon' | 'amazon_ganhos' }) {
  const router = useRouter()
  const [curl, setCurl] = useState('')
  const [res, setRes] = useState<{ ok: boolean; msg: string } | null>(null)
  const [ocupado, setOcupado] = useState(false)
  return (
    <div className="space-y-2">
      <label className="rotulo" htmlFor={`curl-${tipo}`}>Cole aqui o “Copiar como cURL (bash)”</label>
      <textarea id={`curl-${tipo}`} value={curl} onChange={(e) => setCurl(e.target.value)} rows={4}
        placeholder={tipo === 'ml' ? "curl 'https://www.mercadolivre.com.br/affiliate-program/api/v2/affiliates/linkbuilder/createLink' -H ..." : tipo === 'amazon_ganhos' ? "curl 'https://associados.amazon.com.br/home/reports/table.json?query%5Btype%5D=earning...' -H ..." : "curl 'https://www.amazon.com.br/associates/sitestripe/getShortUrl?longUrl=...' -H ..."}
        className="w-full rounded-xl border border-borda bg-white p-3 font-mono text-[11px] outline-none focus:border-esmeralda" />
      <button disabled={!curl.trim() || ocupado} className="botao-pri w-full"
        onClick={async () => { setOcupado(true); setRes(await post({ tipo, curl })); setOcupado(false); setCurl(''); router.refresh() }}>
        {ocupado ? 'Testando…' : 'Conectar e testar'}
      </button>
      {res && <p className={`text-xs font-medium ${res.ok ? 'text-esmeralda-escuro' : 'text-perigo'}`}>{res.msg}</p>}
    </div>
  )
}

export function FormMeta() {
  const router = useRouter()
  const [token, setToken] = useState('')
  const [conta, setConta] = useState('act_2017615452975840')
  const [res, setRes] = useState<{ ok: boolean; msg: string } | null>(null)
  const [ocupado, setOcupado] = useState(false)
  return (
    <div className="space-y-2">
      <label className="rotulo" htmlFor="meta-conta">Conta de anúncio</label>
      <input id="meta-conta" value={conta} onChange={(e) => setConta(e.target.value)} className="campo w-full font-mono" />
      <label className="rotulo" htmlFor="meta-token">Token do usuário do sistema (ads_read, sem validade)</label>
      <input id="meta-token" type="password" value={token} onChange={(e) => setToken(e.target.value)} className="campo w-full font-mono" autoComplete="off" />
      <button disabled={!token.trim() || ocupado} className="botao-pri w-full"
        onClick={async () => { setOcupado(true); setRes(await post({ tipo: 'meta', token, conta })); setOcupado(false); setToken(''); router.refresh() }}>
        {ocupado ? 'Testando…' : 'Conectar e testar'}
      </button>
      {res && <p className={`text-xs font-medium ${res.ok ? 'text-esmeralda-escuro' : 'text-perigo'}`}>{res.msg}</p>}
    </div>
  )
}

export function ChaveSoCurto({ ligado }: { ligado: boolean }) {
  const [v, setV] = useState(ligado)
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4 text-sm">
      <span>
        <b>Só posta com link curto</b>
        <span className="block text-xs text-apagado">Ligado: se o ML ou a Amazon recusarem o link curto, a oferta não sai (fica o aviso). Desligado: sai com o link longo de afiliado.</span>
      </span>
      <input type="checkbox" checked={v} className="h-5 w-5 accent-emerald-600"
        onChange={async (e) => { setV(e.target.checked); await post({ tipo: 'so_curto', valor: e.target.checked }) }} />
    </label>
  )
}
