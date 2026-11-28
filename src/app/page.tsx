import Link from 'next/link'
import prisma from '@/lib/db'

export default async function Home() {
  const [accounts, numbers, groups, offers, events] = await Promise.all([
    prisma.account.findMany(),
    prisma.whatsAppNumber.findMany(),
    prisma.group.findMany({ take: 10, orderBy: { createdAt: 'desc' } }),
    prisma.offer.findMany({ take: 5, orderBy: { createdAt: 'desc' } }),
    prisma.groupEvent.findMany({ take: 10, orderBy: { occurredAt: 'desc' } }),
  ])

  const byKind = groups.reduce<Record<string, number>>((acc, g) => {
    acc[g.kind] = (acc[g.kind] || 0) + 1
    return acc
  }, {})

  const joined = events.filter((e) => e.type === 'JOIN').length
  const left = events.filter((e) => e.type === 'LEAVE').length

  return (
    <main className="max-w-6xl mx-auto p-6 space-y-8">
      <header>
        <h1 className="text-3xl font-bold">WA Affiliate Hub</h1>
        <p className="text-muted-foreground">Sistema de monitoramento de grupos WhatsApp + afiliados ML/Amazon</p>
      </header>

      <section className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card title="Contas" value={accounts.length} subtitle="ativas" />
        <Card title="Números WhatsApp" value={numbers.length} subtitle="conectados" />
        <Card title="Grupos monitorados" value={groups.length} subtitle={JSON.stringify(byKind)} />
        <Card title="Eventos (hoje)" value={events.length} subtitle={`${joined} entradas · ${left} saídas`} />
      </section>

      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="panel p-4">
          <h2 className="text-lg font-semibold mb-3">Ofertas recentes</h2>
          <ul className="space-y-2">
            {offers.length ? offers.map(o => (
              <li key={o.id} className="text-sm">
                <strong>{o.title}</strong> <span className="text-xs text-gray-500">({o.store})</span>
                <div className="text-xs text-gray-400">{o.description?.slice(0, 80)}</div>
              </li>
            )) : <p className="text-sm text-gray-400">Nenhuma oferta ainda.</p>}
          </ul>
        </section>

        <section className="panel p-4">
          <h2 className="text-lg font-semibold mb-3">Últimos eventos</h2>
          <ul className="space-y-2">
            {events.length ? events.map(e => (
              <li key={e.id} className="text-sm flex justify-between">
                <span>{e.type}</span>
                <span className="text-xs text-gray-400">{e.jid}</span>
              </li>
            )) : <p className="text-sm text-gray-400">Nenhum evento ainda.</p>}
          </ul>
        </section>
      </section>

      <section className="panel p-6">
        <h2 className="text-lg font-semibold mb-4">Próximos passos</h2>
        <ul className="space-y-2 text-sm">
          <li>• Conecte o número no dashboard e configure o webhook na Evolution API</li>
          <li>• Cadastre seus IDs de afiliado Mercado Livre e Amazon</li>
          <li>• Crie regras de espelhamento (ler grupo → postar com link de afiliado)</li>
          <li>• Conecte o Meta Ads para acompanhar ROI</li>
        </ul>
      </section>
    </main>
  )
}

function Card({ title, value, subtitle }: { title: string; value: number | string; subtitle: string }) {
  return (
    <div className="panel p-4">
      <p className="text-sm text-gray-500">{title}</p>
      <div className="text-2xl font-bold">{value}</div>
      <p className="text-xs text-gray-400 mt-1">{subtitle}</p>
    </div>
  )
}
