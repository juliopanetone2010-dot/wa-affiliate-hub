import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao, Vazio } from '@/components/ui'

const NOME: Record<string, string> = {
  postar_agora: 'Postar agora', enviar_fila: 'Enviar para fila', turbo: 'Turbo 30%', desacelerar: 'Desacelerar',
  inicio_fila: 'Pro início da fila', clonar: 'Clonar p/ grupos', mudar_grupo: 'Mudar grupo', excluir: 'Excluir',
  status_grupos: 'Status dos grupos', buscar_fotos: 'Buscar fotos',
}

export default async function Acoes() {
  const [a, f] = await Promise.all([painelSeguro('acoes'), painelSeguro('favoritos')])
  const itens = a.dados?.itens || []
  const favs = Object.entries(f.dados?.itens || {})
  return (
    <>
      <Cabecalho titulo="Ações pedidas" sub="Tudo o que foi pedido pelos botões da dash (/root/painel-dash/acoes.jsonl)" />
      <Aviso erro={a.erro} />
      <div className="mb-6 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
        Os pedidos ficam gravados no VPS, mas os robôs ainda não leem esse arquivo: a dash não mexe nos robôs sem o seu OK.
        Para ligar, peça ao Claude para fazer o robô (robo_ofertas.py e espelho) ler <code>/root/painel-dash/acoes.jsonl</code>.
      </div>
      <div className="grid gap-6 xl:grid-cols-[1fr_340px]">
        <Secao titulo="Pedidos" sub={`${itens.length} mais recentes`}>
          {itens.length ? (
            <div className="-mx-5 overflow-x-auto">
              <table className="tabela">
                <thead><tr><th>Quando</th><th>Ação</th><th>Itens</th><th>Grupos</th><th>Status</th></tr></thead>
                <tbody>
                  {itens.map((x: any) => (
                    <tr key={x.id}>
                      <td className="num whitespace-nowrap text-xs text-apagado">{x.quando}</td>
                      <td className="font-medium">{NOME[x.acao] || x.acao}</td>
                      <td className="max-w-[420px] text-xs">{x.itens.map((i: any) => i.nome).join(' · ') || '—'}</td>
                      <td className="text-xs">{x.grupos.length || '—'}</td>
                      <td><span className="pilula bg-amber-50 text-amber-800">{x.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : <Vazio texto="Nenhum pedido ainda." />}
        </Secao>
        <Secao titulo="Favoritos" sub="Produtos marcados com estrela">
          {favs.length ? (
            <ul className="divide-y divide-borda text-[13px]">
              {favs.map(([k, v]: [string, any]) => <li key={k} className="py-2"><div className="truncate font-medium">{v.nome || k}</div><div className="text-[11px] text-apagado">{k} · {v.quando}</div></li>)}
            </ul>
          ) : <Vazio texto="Nenhum favorito." />}
        </Secao>
      </div>
    </>
  )
}
