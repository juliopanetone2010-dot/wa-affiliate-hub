/**
 * Motor de espelhamento: lê mensagens de grupos SOURCE, filtra por keywords,
 * reescreve links com tag de afiliado e publica nos grupos TARGET.
 */
import prisma from '@/lib/db'
import { sendText } from '@/lib/evolution'
import { buildAffiliateLink } from '@/lib/affiliate'

export async function runMirrorOnce(accountId: string) {
  const rules = await prisma.mirrorRule.findMany({
    where: { enabled: true, group: { accountId } },
    include: { group: { include: { number: true } } },
  })

  const results: Array<{ rule: string; published: number; skipped: number }> = []

  for (const rule of rules) {
    // ofertas READY desse nicho/source
    const offers = await prisma.offer.findMany({
      where: {
        accountId,
        status: 'READY',
        ...(rule.keywords.length
          ? { OR: rule.keywords.map((k) => ({ description: { contains: k, mode: 'insensitive' } })) }
          : {}),
      },
      orderBy: { createdAt: 'desc' },
      take: 5,
    })

    let published = 0
    let skipped = 0

    for (const offer of offers) {
      if (!offer.sourceUrl) { skipped++; continue }

      const link = await buildAffiliateLink(
        offer.store as any,
        offer.sourceUrl,
        await prisma.account.findUniqueOrThrow({ where: { id: accountId } })
      )

      const text = formatOffer(offer, link)

      for (const targetJid of rule.targetJids) {
        const group = await prisma.group.findUnique({
          where: { numberId_remoteJid: { numberId: rule.group.numberId, remoteJid: targetJid } },
        })
        if (!group) { skipped++; continue }

        try {
          const res = await sendText({
            instanceName: rule.group.number.instanceName,
            remoteJid: targetJid,
            text,
          })
          await prisma.sentMessage.create({
            data: {
              numberId: rule.group.numberId,
              groupId: group.id,
              offerId: offer.id,
              body: text,
              status: 'SENT',
              messageId: res?.key?.id ?? null,
              sentAt: new Date(),
            },
          })
          published++
        } catch (e: any) {
          await prisma.sentMessage.create({
            data: {
              numberId: rule.group.numberId,
              groupId: group.id,
              offerId: offer.id,
              body: text,
              status: 'FAILED',
              error: e.message,
            },
          })
          skipped++
        }
      }

      await prisma.offer.update({ where: { id: offer.id }, data: { status: 'PUBLISHED' } })
    }

    results.push({ rule: rule.name, published, skipped })
  }

  return results
}

function formatOffer(offer: any, affiliateUrl: string) {
  const price = offer.price ? `\n💰 R$ ${Number(offer.price).toFixed(2)}` : ''
  const old = offer.originalPrice ? ` (de R$ ${Number(offer.originalPrice).toFixed(2)})` : ''
  const coupon = offer.couponCode ? `\n🎟️ Cupom: *${offer.couponCode}*` : ''
  return `🔥 *${offer.title}*${price}${old}${coupon}\n\n👉 ${affiliateUrl}`
}
