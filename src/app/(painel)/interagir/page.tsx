import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Vazio } from '@/components/ui'
import Interagir from '@/components/Interagir'

const COR: Record<string, string> = {
  aguardando: 'bg-indigo-50 text-indigo-700', feito: 'bg-esmeralda-fundo text-esmeralda-escuro', 'sem pedidos': 'bg-slate-100 text-slate-600',
}

export default async function PaginaInteragir() {
  const { dados, erro } = await painelSeguro('interagir')
  const rodadas = dados?.rodadas || []
  return (
    <>
      <Cabecalho titulo="Interagir com o grupo" sub="Pergunta o que a galera quer comprar, lê as respostas e posta o que pediram, sozinho"
        ajuda="Duas vezes por dia (ou nos horários que você escolher) o servidor pergunta em cada grupo o que as pessoas estão procurando, marcando todo mundo. Depois do tempo de espera ele lê as respostas, junta os produtos mais pedidos, garimpa no Mercado Livre e posta as melhores ofertas desses produtos com o nosso link. Tudo só acontece com a chave ligada." />
      <Aviso erro={erro} />
      {dados && <Interagir inicial={dados.config} />}
      <div className="mt-6">
        <Secao titulo="Rodadas" sub="O que foi perguntado, o que pediram e o que saiu">
          {rodadas.length ? (
            <ul className="divide-y divide-borda text-[13px]">
              {rodadas.map((x: any) => (
                <li key={`${x.funil}-${x.id}`} className="py-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium">{x.quando}</span>
                    <span className="text-xs text-apagado">{x.funil === 'mercado' ? 'Mercado' : 'Casa'} · {x.grupos?.length || 0} grupo(s)</span>
                    <span className={`pilula ${COR[x.status] || COR.aguardando}`}>{x.status}</span>
                  </div>
                  {x.pedidos?.length ? <div className="mt-1 text-xs">Pediram: {x.pedidos.map(([t, n]: [string, number]) => `${t} (${n})`).join(', ')}</div> : null}
                  {x.postar?.length ? <div className="mt-1 text-xs text-esmeralda-escuro">Vai postar: {x.postar.map((p: any) => `${p.nome.slice(0, 40)} (${Math.round(p.desconto)}% off)`).join(' · ')}</div> : null}
                  {x.faltou?.length ? <div className="mt-1 text-xs text-apagado">Sem desconto bom agora: {x.faltou.join(', ')}</div> : null}
                  {x.resultado ? <div className="mt-1 text-xs text-apagado">{x.resultado}</div> : null}
                  {x.erros?.length ? <div className="mt-1 text-xs text-perigo">{x.erros.join(' · ')}</div> : null}
                </li>
              ))}
            </ul>
          ) : <Vazio texto="Nenhuma rodada ainda. Ligue a interação e ela roda no próximo horário." />}
        </Secao>
      </div>
    </>
  )
}
