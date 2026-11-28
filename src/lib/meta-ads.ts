/**
 * Cliente Meta Marketing API — gastos, leads, ROAS por dia.
 * Usa META_ACCESS_TOKEN (System User Token) e META_AD_ACCOUNT_ID.
 */

const VERSION = process.env.META_API_VERSION || 'v23.0'
const TOKEN = process.env.META_ACCESS_TOKEN
const ACCOUNT = process.env.META_AD_ACCOUNT_ID

export async function fetchMetaInsights(params: {
  since: string // YYYY-MM-DD
  until: string
  level?: 'account' | 'campaign' | 'adset' | 'ad'
}): Promise<Array<{
  date: string
  spend: number
  impressions: number
  clicks: number
  leads: number
  purchases: number
  revenue: number
}>> {
  if (!TOKEN || !ACCOUNT) throw new Error('META_ACCESS_TOKEN / META_AD_ACCOUNT_ID não configurados')

  const fields = 'spend,impressions,clicks,actions,action_values'
  const qs = new URLSearchParams({
    fields,
    time_range: JSON.stringify({ since: params.since, until: params.until }),
    time_increment: '1',
    level: params.level ?? 'account',
    access_token: TOKEN,
  })

  const res = await fetch(`https://graph.facebook.com/${VERSION}/${ACCOUNT}/insights?${qs}`)
  if (!res.ok) {
    const txt = await res.text()
    throw new Error(`Meta API error: ${res.status} ${txt}`)
  }
  const json = await res.json()

  const rows = json.data ?? []
  return rows.map((r: any) => {
    const actions = r.actions ?? []
    const actionValues = r.action_values ?? []
    const take = (arr: any[], type: string) =>
      Number(arr.find((a: any) => a.action_type === type)?.value ?? 0)

    return {
      date: r.date_start,
      spend: Number(r.spend ?? 0),
      impressions: Number(r.impressions ?? 0),
      clicks: Number(r.clicks ?? 0),
      leads: take(actions, 'lead') + take(actions, 'offsite_conversion.fb_pixel_lead'),
      purchases: take(actions, 'purchase') + take(actions, 'offsite_conversion.fb_pixel_purchase'),
      revenue: take(actionValues, 'purchase') + take(actionValues, 'offsite_conversion.fb_pixel_purchase'),
    }
  })
}
