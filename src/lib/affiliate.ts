/**
 * Gera links de afiliado para Mercado Livre e Amazon.
 * Cada conta tem seu próprio ID/tag salvo no banco (Account.mlAffiliateId, Account.amazonTag).
 */

export function buildMercadoLivreAffiliateUrl(
  originalUrl: string,
  affiliateId: string
): string {
  const u = new URL(originalUrl)
  // Mercado Livre usa sub_id ou campaing_id em query para rastreamento de afiliados
  u.searchParams.set('mlcampaign', affiliateId)
  u.searchParams.set('mlsource', 'wa-affiliate-hub')
  return u.toString()
}

export function buildAmazonAffiliateUrl(
  originalUrl: string,
  tag: string,
  storeId?: string
): string {
  const u = new URL(originalUrl)
  const params = u.searchParams
  if (tag) params.set('tag', tag)
  if (storeId) params.set('store', storeId)
  params.set('linkCode', 'as2')
  params.set('creative', '12345')
  return u.toString()
}

export function buildAffiliateLink(
  store: 'mercado_livre' | 'amazon' | 'outro',
  originalUrl: string,
  account: { mlAffiliateId?: string | null; amazonTag?: string | null; amazonStoreId?: string | null }
): string {
  if (store === 'mercado_livre') {
    if (!account.mlAffiliateId) return originalUrl
    return buildMercadoLivreAffiliateUrl(originalUrl, account.mlAffiliateId)
  }
  if (store === 'amazon') {
    if (!account.amazonTag) return originalUrl
    return buildAmazonAffiliateUrl(originalUrl, account.amazonTag, account.amazonStoreId ?? undefined)
  }
  return originalUrl
}
