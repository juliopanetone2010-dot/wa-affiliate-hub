'use client'
import { useState } from 'react'

type Linha = { data: string; produto: string; chave: string; vendas: number; comissao: number; cliques: number }

function separar(linha: string, sep: string) {
  const out: string[] = []
  let cur = '', q = false
  for (const ch of linha) {
    if (ch === '"') q = !q
    else if (ch === sep && !q) { out.push(cur); cur = '' }
    else cur += ch
  }
  out.push(cur)
  return out.map((s) => s.trim())
}
const norm = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
function numero(s: string) {
  if (!s) return 0
  let t = s.replace(/[^\d,.-]/g, '')
  if (t.includes(',') && t.lastIndexOf(',') > t.lastIndexOf('.')) t = t.replace(/\./g, '').replace(',', '.')
  else t = t.replace(/,/g, '')
  return Number(t) || 0
}
function data(s: string) {
  const m = s.match(/(\d{4})-(\d{2})-(\d{2})/) || null
  if (m) return `${m[1]}-${m[2]}-${m[3]}`
  const b = s.match(/(\d{1,2})\/(\d{1,2})\/(\d{2,4})/)
  if (b) return `${b[3].length === 2 ? '20' + b[3] : b[3]}-${b[2].padStart(2, '0')}-${b[1].padStart(2, '0')}`
  return ''
}

/** Lê CSV do painel de afiliados (ML ou Amazon). Detecta as colunas pelo nome do cabeçalho. */
function ler(texto: string): { linhas: Linha[]; colunas: Record<string, string> } {
  const brutas = texto.replace(/^﻿/, '').split(/\r?\n/).filter((l) => l.trim())
  if (brutas.length < 2) return { linhas: [], colunas: {} }
  const sep = [';', ',', '\t'].sort((a, b) => brutas[0].split(b).length - brutas[0].split(a).length)[0]
  const cab = separar(brutas[0], sep).map(norm)
  const achar = (...chaves: string[]) => cab.findIndex((c) => chaves.some((k) => c.includes(k)))
  const iData = achar('data', 'date', 'fecha', 'dia')
  const iProd = achar('produto', 'titulo', 'nome', 'item', 'product', 'name')
  const iId = achar('asin', 'mlb', 'id do item', 'item id', 'codigo')
  const iVend = achar('vendas', 'quantidade', 'itens enviados', 'qty', 'unidades', 'pedidos')
  const iCom = achar('comiss', 'ganho', 'receita de anuncio', 'taxa', 'earnings', 'ad fees', 'valor')
  const iClq = achar('clique', 'click')
  const colunas: Record<string, string> = {}
  for (const [n, i] of [['data', iData], ['produto', iProd], ['id', iId], ['vendas', iVend], ['comissão', iCom], ['cliques', iClq]] as const)
    colunas[n] = i >= 0 ? cab[i] : '(não achei)'
  const linhas: Linha[] = []
  for (const l of brutas.slice(1)) {
    const c = separar(l, sep)
    const prod = iProd >= 0 ? c[iProd] : ''
    let chave = iId >= 0 ? c[iId] : ''
    if (!chave) chave = (prod.match(/MLB-?\d{6,}/) || [''])[0].replace('-', '')
    linhas.push({
      data: iData >= 0 ? data(c[iData] || '') : '', produto: prod, chave: chave.toUpperCase(),
      vendas: iVend >= 0 ? Math.round(numero(c[iVend])) : 1, comissao: iCom >= 0 ? numero(c[iCom]) : 0,
      cliques: iClq >= 0 ? Math.round(numero(c[iClq])) : 0,
    })
  }
  return { linhas: linhas.filter((l) => l.data && (l.comissao || l.vendas)), colunas }
}

export default function ImportarComissoes() {
  const [fonte, setFonte] = useState<'ml' | 'amazon'>('ml')
  const [res, setRes] = useState<ReturnType<typeof ler> | null>(null)
  const [msg, setMsg] = useState('')
  const [enviando, setEnviando] = useState(false)

  async function arquivo(f: File) {
    setMsg('')
    setRes(ler(await f.text()))
  }
  async function enviar() {
    if (!res?.linhas.length) return
    setEnviando(true)
    const r = await fetch('/api/painel/comissoes', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ fonte, linhas: res.linhas }) })
    const j = await r.json().catch(() => ({}))
    setEnviando(false)
    setMsg(r.ok ? `${j.linhas} linhas importadas. Recarregue a página para ver.` : `Erro: ${j.erro || r.status}`)
  }
  const total = res?.linhas.reduce((s, l) => s + l.comissao, 0) || 0

  return (
    <div className="space-y-3 text-sm">
      <div className="flex rounded-full bg-white p-1 shadow-cartao">
        {(['ml', 'amazon'] as const).map((f) => (
          <button key={f} onClick={() => setFonte(f)} className={`aba flex-1 ${fonte === f ? 'aba-ativa' : ''}`}>{f === 'ml' ? 'Mercado Livre' : 'Amazon'}</button>
        ))}
      </div>
      <p className="text-xs leading-relaxed text-apagado">
        {fonte === 'ml'
          ? 'No painel de afiliados do ML, abra Relatórios, escolha o período e baixe o CSV de ganhos.'
          : 'No Associados Amazon, abra Relatórios > Ganhos, filtre a tag conferidosgrupo-20 e baixe o CSV.'}
      </p>
      <input type="file" accept=".csv,.txt,.tsv" onChange={(e) => e.target.files?.[0] && arquivo(e.target.files[0])}
        className="block w-full text-xs file:mr-3 file:rounded-lg file:border-0 file:bg-esmeralda-fundo file:px-3 file:py-2 file:font-semibold file:text-esmeralda-escuro" />
      {res && (
        <div className="rounded-xl border border-borda p-3 text-xs">
          <div className="mb-1 font-semibold">{res.linhas.length} linhas válidas · {total.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })}</div>
          <div className="text-apagado">{Object.entries(res.colunas).map(([k, v]) => `${k}: ${v}`).join(' · ')}</div>
          <button disabled={!res.linhas.length || enviando} onClick={enviar} className="botao-pri mt-3 w-full">{enviando ? 'Enviando…' : 'Importar'}</button>
        </div>
      )}
      {msg && <div className="text-xs font-medium text-esmeralda-escuro">{msg}</div>}
    </div>
  )
}
