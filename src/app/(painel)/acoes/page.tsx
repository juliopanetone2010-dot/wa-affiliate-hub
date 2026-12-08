import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Vazio } from '@/components/ui'
import Apagar from '@/components/Apagar'

const NOME: Record<string, string> = {
  postar_agora: 'Postar agora', enviar_fila: 'Enviar para fila', turbo: 'Turbo 30%', desacelerar: 'Desacelerar',
  inicio_fila: 'Pro início da fila', clonar: 'Clonar p/ grupos', mudar_grupo: 'Mudar grupo', excluir: 'Excluir',
  status_grupos: 'Status dos grupos', buscar_fotos: 'Buscar fotos', intervalo: 'Intervalo de posts', espelho_grupo: 'Grupos do espelho',
}
const COR: Record<string, string> = {
  feito: 'bg-esmeralda-fundo text-esmeralda-escuro', 'na fila': 'bg-indigo-50 text-indigo-700', parcial: 'bg-amber-50 text-amber-800',
  pendente: 'bg-slate-100 text-slate-600', cancelado: 'bg-slate-100 text-slate-500 line-through', recusado: 'bg-rose-50 text-rose-700', vencido: 'bg-slate-100 text-slate-500',
}

export default async function Acoes() {
  const [a, f, fl, ag] = await Promise.all([painelSeguro('acoes'), painelSeguro('favoritos'), painelSeguro('fila'), painelSeguro('agenda')])
  const agenda = ag.dados?.itens || []
  const perf = ag.dados?.perfume
  const proxEspelho = (fl.dados?.espelho || []).filter((x: any) => x.previsao).sort((x: any, y: any) => x.previsao.localeCompare(y.previsao)).slice(0, 8)
  const itens = a.dados?.itens || []
  const prio = a.dados?.prioridade || []
  const ritmo = Object.entries(a.dados?.ritmo || {})
  const favs = Object.entries(f.dados?.itens || {})
  return (
    <>
      <Cabecalho ajuda="Tudo o que foi pedido pelos botões e o que o servidor fez com cada pedido, com o motivo quando recusa (preço não bateu, desconto fraco, fora do horário). O executor roda a cada minuto no VPS." titulo="Ações" sub="O que foi pedido pelos botões e o que o VPS fez com cada pedido (roda a cada minuto)" />
      <Aviso erro={a.erro} />
      <div className="mb-6 grid gap-4 md:grid-cols-3">
        <div className="cartao p-4 text-xs leading-relaxed text-apagado md:col-span-2">
          <div className="mb-1 text-sm font-semibold text-tinta">Como cada botão funciona</div>
          <b className="text-tinta">Postar agora</b>: da fila ou das sugestões, o espelho reconfere o preço na loja e posta na hora; oferta já postada é repetida com o mesmo card se o preço foi visto hoje há até 6 h.{' '}
          <b className="text-tinta">Enviar p/ fila</b> e <b className="text-tinta">Pro início</b>: entra na fila do painel e sai no próximo intervalo do espelho (pro início fura a fila).{' '}
          <b className="text-tinta">Turbo</b>: intervalo do espelho 30% menor; <b className="text-tinta">Desacelerar</b> volta ao normal (ou 30% mais lento).{' '}
          <b className="text-tinta">Clonar</b>: repete a oferta já postada nos grupos escolhidos. <b className="text-tinta">Excluir</b>: tira da fila do espelho.
        </div>
        <div className="cartao p-4 text-sm">
          <div className="rotulo">Ritmo do espelho</div>
          {ritmo.length ? ritmo.map(([arq, x]: [string, any]) => (
            <div key={arq} className="mt-2 flex justify-between"><span>{arq.includes('acai') ? 'Fitness' : 'Casa'}</span><span className="pilula bg-fundo text-tinta">{x.modo} · normal {x.base} min</span></div>
          )) : <div className="mt-2 text-xs text-apagado">Normal (turbo nunca usado)</div>}
          {prio.length > 0 && <div className="mt-3 text-xs text-apagado">{prio.length} item(ns) esperando na fila do painel</div>}
        </div>
      </div>
      <div className="grid gap-6 xl:grid-cols-[1fr_340px]">
        <Secao titulo="Pedidos" sub={`${itens.length} mais recentes`}>
          {itens.length ? (
            <div className="-mx-5 overflow-x-auto">
              <table className="tabela">
                <thead><tr><th>Quando</th><th>Ação</th><th>Status</th><th>Resultado</th><th></th></tr></thead>
                <tbody>
                  {itens.map((x: any) => (
                    <tr key={x.id}>
                      <td className="num whitespace-nowrap text-xs text-apagado">{x.quando}</td>
                      <td className="whitespace-nowrap font-medium">{NOME[x.acao] || x.acao}{x.grupos?.length ? <span className="text-xs text-apagado"> · {x.grupos.length} grupo(s)</span> : null}</td>
                      <td><span className={`pilula ${COR[x.status] || COR.pendente}`}>{x.status}</span></td>
                      <td className="max-w-[560px] text-xs"><div className="line-clamp-3" title={x.detalhe || x.itens.map((i: any) => i.nome).join(' · ')}>{x.detalhe || x.itens.map((i: any) => i.nome).join(' · ') || '—'}</div>{x.itens?.length > 1 && <div className="mt-0.5 text-[10px] text-apagado">{x.itens.length} produtos</div>}</td>
                      <td className="text-right">{['pendente', 'na fila', undefined].includes(x.status) ? <Apagar id={x.id} /> : null}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <Vazio texto="Nenhum pedido ainda." />}
        </Secao>
        <div className="space-y-6">
          {agenda.length > 0 && (
            <Secao titulo="Agendados" sub="Posts com horário marcado · o servidor confere a cada 5 min">
              <ul className="divide-y divide-borda text-[13px]">
                {agenda.map((x: any) => (
                  <li key={x.id} className="flex items-start gap-3 py-2.5">
                    <div className="grid h-12 w-14 shrink-0 place-items-center rounded-2xl bg-noite text-center text-white">
                      <div><div className="numero text-[15px] leading-none">{x.quando?.slice(11)}</div><div className="text-[9px] text-lima">{x.quando?.slice(8, 10)}/{x.quando?.slice(5, 7)}</div></div>
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium">{x.nome}</div>
                      <div className="text-[11px] text-apagado">R$ {Number(x.por).toFixed(2).replace('.', ',')}{x.de ? ` (de R$ ${Number(x.de).toFixed(2).replace('.', ',')})` : ''}{x.cupom ? ` · cupom ${x.cupom}` : ''} · {x.conferir ? 'reconfere o preço na hora' : x.fonte}</div>
                      {x.resultado ? <div className={`text-[11px] ${x.status === 'postado' ? 'text-esmeralda-escuro' : 'text-perigo'}`}>{x.resultado}</div> : null}
                    </div>
                    <span className={`pilula shrink-0 ${COR[x.status === 'postado' ? 'feito' : x.status === 'agendado' ? 'na fila' : 'recusado']}`}>{x.status}</span>
                  </li>
                ))}
              </ul>
            </Secao>
          )}
          {perf && (
            <Secao titulo="Perfume todo dia" sub="Casa #20 e #29">
              <div className="space-y-1.5 text-[13px]">
                <div className="flex justify-between"><span>Amazon (vendido pela Amazon)</span><span className={`pilula ${perf.amazon.ativo ? COR.feito : COR.pendente}`}>{perf.amazon.ativo ? `${perf.amazon.qtd} às ${perf.amazon.horarios.join(' e ')}` : 'desligado'}</span></div>
                <div className="flex justify-between"><span>Mercado Livre (árabe e importado)</span><span className={`pilula ${perf.ml.ativo ? COR.feito : COR.pendente}`}>{perf.ml.ativo ? `${perf.ml.qtd} às ${perf.ml.horarios.join(' e ')}` : 'desligado'}</span></div>
                {perf.ml.rodada ? <div className="text-[11px] text-apagado">Última rodada do ML: {perf.ml.rodada.quando} · {perf.ml.rodada.achados} achados · {perf.ml.rodada.postados} postado(s)</div> : null}
                {perf.ultimos?.length ? <div className="pt-2"><div className="rotulo">Últimos perfumes postados</div>{perf.ultimos.map((p: any, k: number) => <div key={k} className="truncate text-xs text-apagado">{p.data?.slice(5).replace('-', '/')} · {p.nome}</div>)}</div> : null}
              </div>
            </Secao>
          )}
          {prio.length > 0 && (
            <Secao titulo="Fila do painel" sub="Sai um a cada intervalo do espelho, na frente do espelho · horário previsto">
              <ul className="divide-y divide-borda text-[13px]">
                {prio.map((p: any, k: number) => (
                  <li key={`${p.aid}-${p.chave}-${k}`} className="flex items-center gap-3 py-2.5">
                    <div className="grid h-12 w-14 shrink-0 place-items-center rounded-2xl bg-noite text-center text-white">
                      <div><div className="numero text-[15px] leading-none">{p.previsao ? p.previsao.slice(11) : '—'}</div><div className="text-[9px] text-lima">previsto</div></div>
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium">{k + 1}. {p.nome}</div>
                      <div className="text-[11px] text-apagado">
                        {{ fila: 'da fila do espelho', garimpo: 'do garimpo na hora', repost: 'repetição' }[p.tipo as string] || p.tipo} · {p.funil === 'mercado' ? 'Fitness' : 'Casa'} · na fila desde {p.desde.slice(11)}
                        {p.fora_janela ? <span className="ml-1 text-amber-700">· fora do horário: sai na abertura</span> : null}
                      </div>
                    </div>
                    {p.aid && <Apagar id={p.aid} chave={p.chave} nome={p.nome} />}
                  </li>
                ))}
              </ul>
            </Secao>
          )}
          <Secao titulo="Depois, saem do espelho" sub="Próximos da fila do espelho com o horário previsto" href="/fila">
            {proxEspelho.length ? (
              <ul className="divide-y divide-borda text-[13px]">
                {proxEspelho.map((x: any, k: number) => (
                  <li key={k} className="flex items-center gap-3 py-2">
                    <span className="numero w-12 shrink-0 text-[15px]">{x.previsao}</span>
                    <span className="min-w-0 flex-1"><span className="block truncate font-medium">{x.nome}</span><span className="text-[11px] text-apagado">{x.funil === 'mercado' ? 'Fitness' : x.funil === 'perfume' ? 'Perfume' : 'Casa'} · {x.loja}{x.vence_antes ? ' · vence antes da vez' : ''}</span></span>
                  </li>
                ))}
              </ul>
            ) : <Vazio texto="Fila do espelho vazia." />}
          </Secao>
          <Secao titulo="Favoritos" sub="Produtos marcados com estrela">
            {favs.length ? (
              <ul className="divide-y divide-borda text-[13px]">
                {favs.map(([k, v]: [string, any]) => <li key={k} className="py-2"><div className="truncate font-medium">{v.nome || k}</div><div className="text-[11px] text-apagado">{k} · {v.quando}</div></li>)}
              </ul>
            ) : <Vazio texto="Nenhum favorito." />}
          </Secao>
        </div>
      </div>
    </>
  )
}
