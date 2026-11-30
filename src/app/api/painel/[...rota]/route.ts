import { NextResponse } from 'next/server'
import { painel } from '@/lib/painel'

// Escritas permitidas a partir do navegador (o middleware já exige login).
const PERMITIDAS = new Set(['acao', 'favorito', 'comissoes', 'gasto'])

export async function POST(req: Request, { params }: { params: Promise<{ rota: string[] }> }) {
  const { rota } = await params
  const r = rota.join('/')
  if (!PERMITIDAS.has(r)) return NextResponse.json({ erro: 'rota' }, { status: 404 })
  try {
    return NextResponse.json(await painel(r, { method: 'POST', body: await req.json() }))
  } catch (e) {
    return NextResponse.json({ erro: e instanceof Error ? e.message : 'falha' }, { status: 502 })
  }
}
