'use client'
import { useEffect, useState } from 'react'
import { ativarAvisos, diagnostico, jaAtivado, linkChrome, suporteAvisos, type Suporte } from '@/lib/avisos'
import Icone from './Icone'

// Faixa no celular (e sino no topo) para ligar os avisos com um toque. Some quando o aparelho já recebe.
// No Android também oferece instalar a dash como app (o navegador mostra o pedido de instalação).
export default function AtivarAvisos({ modo = 'faixa' }: { modo?: 'faixa' | 'sino' }) {
  const [estado, setEstado] = useState<'carregando' | 'ativo' | 'inativo'>('carregando')
  const [suporte, setSuporte] = useState<Suporte>('ok')
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null)
  const [ocupado, setOcupado] = useState(false)
  const [fechado, setFechado] = useState(false)
  const [instalar, setInstalar] = useState<any>(null)
  const [aberto, setAberto] = useState(false)

  useEffect(() => {
    setSuporte(suporteAvisos())
    jaAtivado().then((x) => setEstado(x ? 'ativo' : 'inativo'))
    try { setFechado(sessionStorage.getItem('faixa-avisos') === 'fechada') } catch { /* nada */ }
    const h = (e: Event) => { e.preventDefault(); setInstalar(e) }
    window.addEventListener('beforeinstallprompt', h)
    return () => window.removeEventListener('beforeinstallprompt', h)
  }, [])

  async function ligar() {
    setOcupado(true); setMsg(null)
    try {
      if (instalar) { instalar.prompt(); await instalar.userChoice.catch(() => null); setInstalar(null) }
      const r = await ativarAvisos()
      setMsg({ ok: r.ok, t: r.msg })
      if (r.ok) setEstado('ativo')
    } catch (e) {
      setMsg({ ok: false, t: `Não deu: ${e instanceof Error ? e.message : e}` })
    } finally { setOcupado(false) }
  }

  const iosPassos = (
    <ol className="mt-2 list-decimal space-y-1 pl-4 text-[12.5px]">
      <li>Toque em <b>Compartilhar</b> (o quadrado com a seta, embaixo no Safari).</li>
      <li>Escolha <b>Adicionar à Tela de Início</b> › <b>Adicionar</b>.</li>
      <li>Abra a dash pelo ícone novo e toque em <b>Ativar avisos</b>.</li>
    </ol>
  )

  if (modo === 'sino') {
    return (
      <div className="relative">
        <button onClick={() => (estado === 'ativo' ? setAberto((x) => !x) : suporte === 'ios-instalar' ? setAberto((x) => !x) : ligar())}
          aria-label={estado === 'ativo' ? 'Avisos ligados' : 'Ativar avisos no celular'} disabled={ocupado}
          className={`relative grid h-9 w-9 shrink-0 place-items-center rounded-full ${estado === 'ativo' ? 'bg-white text-esmeralda-escuro' : 'bg-lima text-noite'}`}>
          <Icone nome="sino" className="h-4 w-4" />
          {estado === 'inativo' && <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-perigo ring-2 ring-fundo" />}
        </button>
        {(aberto || msg) && (
          <div className="absolute right-0 top-11 z-40 w-[280px] rounded-2xl bg-white p-3 text-xs shadow-cartao">
            {estado === 'ativo' && !msg ? <p>Avisos ligados neste aparelho. Ajuste em Avisos.</p> : suporte === 'ios-instalar' && !msg ? <><b>Avisos no iPhone</b>{iosPassos}</> : null}
            {msg && <p className={msg.ok ? 'text-esmeralda-escuro' : 'text-perigo'}>{msg.t}</p>}
            <button className="mt-2 text-apagado underline" onClick={() => { setAberto(false); setMsg(null) }}>fechar</button>
          </div>
        )}
      </div>
    )
  }

  if (estado !== 'inativo' || fechado) return msg?.ok ? <div className="mb-4 rounded-2xl bg-esmeralda-fundo p-3 text-sm text-esmeralda-escuro lg:hidden">{msg.t}</div> : null
  return (
    <div className="mb-4 rounded-[22px] bg-noite p-4 text-white shadow-cartao lg:hidden">
      <div className="flex items-start gap-3">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-lima text-noite"><Icone nome="sino" className="h-5 w-5" /></span>
        <div className="min-w-0 flex-1">
          <div className="text-[15px] font-semibold">Avisos neste celular</div>
          <div className="text-[12.5px] text-slate-300">Venda nova, número do WhatsApp caído e conexão do ML/Amazon. Um toque e pronto.</div>
          {suporte === 'android-chrome' ? (
            <div className="mt-2 text-[12.5px] text-slate-200">
              Você abriu a dash por dentro de outro app (WhatsApp, Instagram…), que não aceita avisos.
              <a href={linkChrome()} className="mt-2 flex h-11 w-full items-center justify-center rounded-full bg-lima text-[15px] font-semibold text-noite">Abrir no Chrome</a>
            </div>
          ) : suporte === 'nao' ? (
            <p className="mt-2 text-[12.5px] text-slate-200">Este navegador não aceita avisos. No Android, abra <b>dash.conferidos.com</b> no Chrome. No iPhone, no Safari, e adicione à Tela de Início (iOS 16.4 ou mais novo).<span className="mt-1 block font-mono text-[10.5px] text-slate-400">{diagnostico()}</span></p>
          ) : suporte === 'ios-instalar' ? <div className="text-slate-200">{iosPassos}</div> : (
            <button onClick={ligar} disabled={ocupado} className="mt-3 h-11 w-full rounded-full bg-lima text-[15px] font-semibold text-noite disabled:opacity-60">
              {ocupado ? 'Ativando…' : instalar ? 'Instalar o app e ativar avisos' : 'Ativar avisos'}
            </button>
          )}
          {msg && <p className={`mt-2 text-[12.5px] ${msg.ok ? 'text-lima' : 'text-rose-300'}`}>{msg.t}</p>}
        </div>
        <button aria-label="Fechar" className="text-slate-400" onClick={() => { setFechado(true); try { sessionStorage.setItem('faixa-avisos', 'fechada') } catch { /* nada */ } }}>✕</button>
      </div>
    </div>
  )
}
