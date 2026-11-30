import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho } from '@/components/ui'
import Garimpo from '@/components/Garimpo'
import Intervalo from '@/components/Intervalo'

export default async function PaginaGarimpo({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const q = (await searchParams).q
  const [r, g, c] = await Promise.all([painelSeguro('resumo'), painelSeguro('garimpo'), painelSeguro('config')])
  const grupos = (r.dados?.grupos || []).map((x: any) => ({ id: x.id, nome: x.nome }))
  return (
    <>
      <Cabecalho titulo="Garimpar agora" sub="Busca ofertas no Mercado Livre pelo servidor, na hora, sem o PC"
        ajuda="Escolha os produtos (ou digite outro), o desconto mínimo e o grupo. O servidor busca na Central de Afiliados do ML com a sua sessão conectada em Conexões e traz preço atual, preço antigo, desconto, comissão e vendidos. Marque “Postar a melhor oferta” para mandar a de maior desconto na hora, ou selecione as que quiser e use Postar agora / Enviar p/ fila no painel de Ações. O link sai como meli.la." />
      <Aviso erro={r.erro} />
      <Garimpo grupos={grupos} ultimo={g.dados?.itens?.length ? g.dados : null} inicial={q ? [q] : undefined} />
      {c.dados && <div className="mt-6"><Intervalo config={c.dados} /></div>}
    </>
  )
}
