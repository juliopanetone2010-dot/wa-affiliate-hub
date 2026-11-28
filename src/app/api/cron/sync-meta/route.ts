import { NextRequest, NextResponse } from 'next/server'
import prisma from '@/lib/db'
import { fetchMetaInsights } from '@/lib/meta-ads'
import { isCronAuthorized } from '@/lib/auth'

export const runtime = 'nodejs'
export const maxDuration = 60

/** Vercel Cron: diário 06:00 BRT -> sincroniza spend/leads/purchases do Meta Ads. */
export async function GET(req: NextRequest) {
  if (!isCronAuthorized(req)) {
    return NextResponse.json({ error: 'unauthorized' }, { status: 401 })
  }
  const accounts = await prisma.account.findMany()
  const out: any[] = []

  const until = new Date()
  const since = new Date(until.getTime() - 7 * 86400000)

  for (const acc of accounts) {
    try {
      const rows = await fetchMetaInsights({
        since: since.toISOString().slice(0, 10),
        until: until.toISOString().slice(0, 10),
      })
      for (const r of rows) {
        await prisma.adsSpend.upsert({
          where: { accountId_platform_date: { accountId: acc.id, platform: 'meta', date: new Date(r.date) } },
          create: {
            accountId: acc.id, platform: 'meta', date: new Date(r.date),
            spend: r.spend, impressions: r.impressions, clicks: r.clicks,
            leads: r.leads, purchases: r.purchases, revenue: r.revenue,
          },
          update: {
            spend: r.spend, impressions: r.impressions, clicks: r.clicks,
            leads: r.leads, purchases: r.purchases, revenue: r.revenue,
          },
        })
      }
      out.push({ account: acc.slug, rows: rows.length })
    } catch (e: any) {
      out.push({ account: acc.slug, error: e.message })
    }
  }

  return NextResponse.json({ ok: true, synced: out })
}
