'use client'
// 30/11 Julio: "cria uma opção que eu clico e já habilita e configura as notificações no celular".
// Um toque: pede permissão, registra o service worker, assina o push com todos os tipos e manda um teste.

export const TODOS_TIPOS = ['vendas', 'numeros', 'conexoes']

function b64(s: string) {
  const p = '='.repeat((4 - (s.length % 4)) % 4)
  const raw = atob((s + p).replace(/-/g, '+').replace(/_/g, '/'))
  return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)))
}

const post = (corpo: unknown) =>
  fetch('/api/painel/push', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo) })

export type Suporte = 'ok' | 'ios-instalar' | 'android-chrome' | 'nao'

/** Link que abre esta página no Chrome do Android (sai do navegador de dentro do WhatsApp/Instagram) */
export function linkChrome(caminho = '/notificacoes') {
  return `intent://${location.host}${caminho}#Intent;scheme=https;package=com.android.chrome;end`
}

export function suporteAvisos(): Suporte {
  if (typeof window === 'undefined') return 'nao'
  const ios = /iphone|ipad|ipod/i.test(navigator.userAgent)
  const instalado = window.matchMedia('(display-mode: standalone)').matches || (navigator as any).standalone
  if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) {
    if (ios) return instalado ? 'nao' : 'ios-instalar'
    return /android/i.test(navigator.userAgent) ? 'android-chrome' : 'nao'
  }
  return 'ok'
}

/** Diagnóstico curto: o que este navegador não tem (para o Julio mandar no print) */
export function diagnostico() {
  if (typeof window === 'undefined') return ''
  const falta = [!('serviceWorker' in navigator) && 'service worker', !('PushManager' in window) && 'push', !('Notification' in window) && 'notificação',
    !window.isSecureContext && 'https'].filter(Boolean)
  const ua = navigator.userAgent
  const sis = (ua.match(/(iPhone OS [\d_]+|Android [\d.]+)/) || [''])[0].replace(/_/g, '.')
  const nav = (ua.match(/(CriOS|Chrome|SamsungBrowser|MiuiBrowser|FBAN|Instagram|WhatsApp|Version\/[\d.]+ Mobile.*Safari)[^ ]*/) || [''])[0]
  const app = window.matchMedia('(display-mode: standalone)').matches || (navigator as any).standalone ? 'app instalado' : 'navegador'
  return `falta: ${falta.join(', ') || 'nada'} · ${sis || 'sistema ?'} · ${nav.slice(0, 30) || 'navegador ?'} · ${app}`
}

export function nomeAparelho() {
  const ua = navigator.userAgent
  if (/iphone/i.test(ua)) return 'iPhone'
  if (/ipad/i.test(ua)) return 'iPad'
  const m = ua.match(/Android[^;]*;\s*([^;)]+?)(?:\sBuild|\))/i)
  if (m) return m[1].trim().slice(0, 30)
  return /android/i.test(ua) ? 'Android' : 'Computador'
}

/** Este aparelho já recebe? (tem assinatura no navegador e permissão dada) */
export async function jaAtivado() {
  try {
    if (suporteAvisos() !== 'ok' || Notification.permission !== 'granted') return false
    const reg = await navigator.serviceWorker.getRegistration('/sw.js')
    return !!(await reg?.pushManager.getSubscription())
  } catch {
    return false
  }
}

export async function ativarAvisos(): Promise<{ ok: boolean; msg: string }> {
  const s = suporteAvisos()
  if (s === 'ios-instalar') return { ok: false, msg: 'No iPhone, primeiro adicione a dash à Tela de Início (Safari › Compartilhar › Adicionar à Tela de Início) e abra pelo ícone.' }
  if (s === 'android-chrome') return { ok: false, msg: 'Este navegador (provavelmente o de dentro do WhatsApp ou Instagram) não aceita avisos. Toque em "Abrir no Chrome".' }
  if (s === 'nao') return { ok: false, msg: 'Este navegador não aceita notificações. No Android use o Chrome; no iPhone, o Safari com a dash na Tela de Início (iOS 16.4 ou mais novo).' }
  const perm = await Notification.requestPermission()
  if (perm !== 'granted') return { ok: false, msg: 'Você não liberou as notificações. Libere nas configurações do site (cadeado ao lado do endereço) e toque de novo.' }
  const info = await fetch('/api/painel/push').then((r) => r.json())
  if (!info?.chave) return { ok: false, msg: 'O servidor de avisos não respondeu. Tente de novo em 1 minuto.' }
  const reg = await navigator.serviceWorker.register('/sw.js')
  await navigator.serviceWorker.ready
  const sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64(info.chave) }))
  const r = await post({ acao: 'assinar', assinatura: sub.toJSON(), tipos: TODOS_TIPOS, nome: nomeAparelho() })
  if (!r.ok) return { ok: false, msg: 'O servidor não aceitou o aparelho. Tente de novo.' }
  await post({ acao: 'testar' })
  try { localStorage.setItem('avisos-ativados', '1') } catch { /* sem localStorage */ }
  return { ok: true, msg: 'Pronto: avisos ligados neste aparelho (vendas, número do WhatsApp e conexões). Mandei um teste agora.' }
}
