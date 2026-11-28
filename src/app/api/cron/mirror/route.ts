import { NextRequest, NextResponse } from 'next/server'
import prisma from '@/lib/db'
import { runMirrorOnce } from '@/lib/mirror'
import { isCronAuthorized } from '@/lib/auth'

export const runtime = 'nodejs'
export const maxDuration = 60

/** Vercel Cron: a cada 10 min -> roda motor de espelhamento. */
export async function GET(req: NextRequest) {
  if (!isCronAuthorized(req)) {
    return NextResponse.json({ error: 'unauthorized' }, { status: 401 })
  }
  const accounts = await prisma.account.findMany()
  const out: any[] = []
  for (const acc of accounts) {
    try {
      out.push({ account: acc.slug, result: await runMirrorOnce(acc.id) })
    } catch (e: any) {
      out.push({ account: acc.slug, error: e.message })
    }
  }
  return NextResponse.json({ ok: true, runs: out })
}
