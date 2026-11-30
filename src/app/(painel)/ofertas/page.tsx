import Link from 'next/link'
import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho } from '@/components/ui'
import ListaOfertas, { type ItemOferta } from '@/components/ListaOfertas'

const FUNIS = [['', 'Todos'], ['casa', 'Casa'], ['mercado', 'Mercado'], ['perfume', 'Perfume']]

export default async function Ofertas({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams
  const qs = new URLSearchParams({ limite: '150' })
  for (const k of ['funil', 'q', 'loja', 'nicho']) if (sp[k]) qs.set(k, sp[k])
  const [p, r] = await Promise.all([painelSeguro(`posts?${qs}`), painelSeguro('resumo')])
  const itens: ItemOferta[] = (p.dados?.itens || []).map((x: any) => ({
    chave: x.chave, nome: x.nome, foto: x.foto, loja: x.loja, por: x.por, de: x.de, desconto: x.desconto,
    cupom: x.cupom, link: x.link, url: x.url, data: x.data, funil: x.funil, favorito: x.favorito,
    origem: x.espelho || (x.fonte !== 'espelho' ? x.fonte : ''), grupos: x.grupos_nomes,
  }))
  const grupos = (r.dados?.grupos || []).map((g: any) => ({ id: g.id, nome: g.nome }))
  const link = (o: Record<string, string>) => `/ofertas?${new URLSearchParams({ ...sp, ...o })}`

  return (
    <>
      <Cabecalho ajuda="Cada oferta que os robôs postaram, com a foto, o preço De/Por, o desconto, o cupom, de onde veio (qual concorrente o espelho copiou, garimpo, rodízio ou painel) e o link que foi no grupo. Marque ofertas e use o painel de Ações: repetir agora, clonar para outros grupos, favoritar." titulo="Ofertas postadas" sub={`Prova de cada post (ofertas-postadas.jsonl): foto, preço, fonte e link. ${p.dados ? p.dados.total.toLocaleString('pt-BR') + ' no histórico.' : ''}`}>
        <div className="flex rounded-full bg-white p-1 shadow-cartao">
          {FUNIS.map(([v, n]) => (
            <Link key={v} href={link({ funil: v })} className={`aba ${(sp.funil || '') === v ? 'aba-ativa' : ''}`}>{n}</Link>
          ))}
        </div>
        <form className="flex flex-wrap gap-2">
          {sp.funil && <input type="hidden" name="funil" value={sp.funil} />}
          <input name="q" defaultValue={sp.q} placeholder="Buscar produto…" className="campo w-full sm:w-56" />
          <select name="loja" defaultValue={sp.loja || ''} className="campo">
            <option value="">Todas as lojas</option>
            <option value="Mercado Livre">Mercado Livre</option>
            <option value="Amazon">Amazon</option>
          </select>
          <button className="botao-sec">Filtrar</button>
        </form>
      </Cabecalho>
      <Aviso erro={p.erro} />
      <ListaOfertas itens={itens} grupos={grupos} />
    </>
  )
}
