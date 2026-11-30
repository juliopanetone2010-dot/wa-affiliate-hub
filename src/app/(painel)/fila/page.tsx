import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Vazio } from '@/components/ui'
import ListaOfertas, { type ItemOferta } from '@/components/ListaOfertas'
import Intervalo from '@/components/Intervalo'
import { brl } from '@/lib/formato'

export default async function Fila() {
  const [f, r, c] = await Promise.all([painelSeguro('fila'), painelSeguro('resumo'), painelSeguro('config')])
  const itens: ItemOferta[] = (f.dados?.espelho || []).map((x: any) => ({
    chave: x.chave, nome: x.nome, foto: x.foto, loja: x.loja, por: x.por, de: x.de,
    desconto: x.de && x.por && x.de > x.por ? (100 * (x.de - x.por)) / x.de : null,
    cupom: x.cupom, url: x.url, data: x.desde, funil: x.funil, origem: x.grupo_origem,
    // 30/11 Julio: "coloca que horas vai sair os próximos"
    extra: [x.previsao ? `⏱ sai ~${x.previsao} (${x.posicao}º do ${x.funil})${x.vence_antes ? ' · vence antes da vez' : ''}${x.fora_janela ? ' · fora do horário' : ''}` : 'já saiu nas últimas 24 h: o espelho pula',
      x.vence_min != null ? `vale mais ${x.vence_min} min` : '',
      x.por_post && x.por && x.por_post !== x.por ? `no concorrente: ${brl(x.por_post)}` : ''].filter(Boolean).join(' · '),
  }))
  const grupos = (r.dados?.grupos || []).map((g: any) => ({ id: g.id, nome: g.nome }))
  const cfg = c.dados || {}

  return (
    <>
      <Cabecalho ajuda="O que o espelho pegou dos concorrentes e ainda está esperando a vez de sair (vale 1 hora). O preço mostrado é o visto no concorrente; antes de postar o espelho reconfere na loja. Os cartões de cima mostram o ritmo de cada robô. Use Postar agora, Pro início ou Excluir." titulo="Fila do espelho" sub="O que o espelho pegou dos concorrentes, na ordem em que sai, com o horário previsto" />
      <Aviso erro={f.erro} />
      {c.dados && <div className="mb-6"><Intervalo config={c.dados} /></div>}
      <div className="mb-6 grid gap-4 md:grid-cols-3">
        {Object.entries(cfg).map(([funil, x]: [string, any]) => (
          <div key={funil} className="cartao p-4 text-sm">
            <div className="rotulo">Ritmo · {funil}</div>
            <div className="mt-2 text-lg font-bold">espelho a cada {x.espelho_intervalo_min ?? '—'} min</div>
            <div className="mt-1 text-xs text-apagado">{x.inicio}–{x.fim} · garimpo a cada {x.intervalo_min || '—'} min · desconto mín. do garimpo {x.desconto_min ?? '—'}% · não repete {x.nao_repetir_dias ?? '—'} dias</div>
          </div>
        ))}
      </div>
      {itens.length ? <ListaOfertas itens={itens} grupos={grupos} modo="fila" /> : <Secao titulo="Fila vazia"><Vazio texto="Nada esperando agora." /></Secao>}
    </>
  )
}
