import { NextResponse } from 'next/server'
import { painel } from '@/lib/painel'

// Rotas que o navegador pode chamar (o middleware já exige login).
export const maxDuration = 60

const POST_OK = new Set(['acao', 'favorito', 'comissoes', 'gasto', 'conexao', 'whatsapp', 'garimpar', 'piloto', 'push', 'link', 'cancelar', 'interagir'])
const GET_OK = new Set(['whatsapp', 'whatsapp-qr', 'conexoes', 'piloto', 'push'])

async function repassar(r: string, init?: { method: string; body: unknown }) {
  try {
    return NextResponse.json(await painel(r, init))
  } catch (e) {
    return NextResponse.json({ erro: e instanceof Error ? e.message : 'falha' }, { status: 502 })
  }
}

export async function POST(req: Request, { params }: { params: Promise<{ rota: string[] }> }) {
  const r = (await params).rota.join('/')
  if (!POST_OK.has(r)) return NextResponse.json({ erro: 'rota' }, { status: 404 })
  return repassar(r, { method: 'POST', body: await req.json() })
}

export async function GET(req: Request, { params }: { params: Promise<{ rota: string[] }> }) {
  const r = (await params).rota.join('/')
  if (!GET_OK.has(r)) return NextResponse.json({ erro: 'rota' }, { status: 404 })
  const qs = new URL(req.url).searchParams.toString()
  return repassar(qs ? `${r}?${qs}` : r)
}
