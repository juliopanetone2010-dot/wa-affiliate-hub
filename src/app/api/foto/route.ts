import { NextResponse } from 'next/server'
import { painel } from '@/lib/painel'

// Foto que o concorrente postou junto da oferta (sugestões), lida pelo WhatsApp do servidor. Só para ver na dash.
export async function GET(req: Request) {
  const m = new URL(req.url).searchParams.get('m') || ''
  if (!/^(true|false)_[\w.@-]+$/.test(m)) return new NextResponse('mensagem inválida', { status: 400 })
  try {
    const d = await painel(`foto-msg?m=${encodeURIComponent(m)}`)
    if (!d?.b64) return new NextResponse('sem foto', { status: 404 })
    return new NextResponse(Buffer.from(d.b64, 'base64'), {
      headers: { 'Content-Type': d.mime || 'image/jpeg', 'Cache-Control': 'private, max-age=604800, immutable' },
    })
  } catch {
    return new NextResponse('sem foto', { status: 404 })
  }
}
