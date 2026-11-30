// 30/11 Julio: "vê de quanto em quanto tempo cada um atualiza". O servidor anota quando os números de cada loja mudam.
const FONTES: [string, string, string][] = [
  ['ml', 'Mercado Livre · comissão', 'painel de afiliados do ML'],
  ['amazon', 'Amazon · comissão', 'relatório Tracking-Id (a Amazon publica 1 vez por dia, de madrugada)'],
  ['meta', 'Meta Ads · investimento', 'API oficial (quase em tempo real)'],
]

function tempo(min?: number | null) {
  if (!min) return null
  return min >= 90 ? `${(min / 60).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} h` : `${min} min`
}

export default function Atualizacao({ dados }: { dados: Record<string, any> }) {
  return (
    <div className="cartao p-5">
      <div className="mb-3 text-sm font-semibold">Quando cada número atualiza</div>
      <div className="grid gap-3 md:grid-cols-3">
        {FONTES.map(([k, nome, como]) => {
          const x = dados?.[k] || {}
          return (
            <div key={k} className="rounded-2xl bg-painel p-4 text-xs">
              <div className="font-semibold text-tinta">{nome}</div>
              <div className="mt-0.5 text-apagado">{como}</div>
              <div className="mt-3 space-y-1">
                <div>o servidor lê <b>a cada {x.checa_min || '—'} min</b>{x.lido ? ` · última leitura ${x.lido}` : ''}{x.proxima ? ` · próxima ${x.proxima}` : ''}</div>
                {k !== 'meta' && (
                  <div>
                    a loja mudou os números {x.mudou ? <b>{x.mudou}</b> : 'ainda não medido'}
                    {x.intervalo_tipico_min ? <> · costuma atualizar a cada <b>{tempo(x.intervalo_tipico_min)}</b></> : x.mudou ? ' · medindo o intervalo' : ''}
                    {x.mudancas_24h ? ` · ${x.mudancas_24h} vez(es) em 24 h` : ''}
                  </div>
                )}
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
