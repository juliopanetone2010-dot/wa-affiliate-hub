import Link from 'next/link'
import { painelSeguro } from '@/lib/painel'
import { Aviso, Cabecalho, Secao } from '@/components/ui'

export default async function Sistema({ searchParams }: { searchParams: Promise<Record<string, string>> }) {
  const sp = await searchParams
  const filtro = sp.filtro || ''
  const [s, c, l] = await Promise.all([painelSeguro('saude'), painelSeguro('config'), painelSeguro(`log?n=250&filtro=${encodeURIComponent(filtro)}`)])
  return (
    <>
      <Cabecalho ajuda="Saúde técnica: há quantos minutos cada arquivo dos robôs foi gravado (parado há muito tempo = robô travado), as regras de cada robô e o log ao vivo do servidor, com filtro." titulo="Saúde e log" sub="Arquivos dos robôs, sessões do WhatsApp, regras e as últimas linhas do grupos.log" />
      <Aviso erro={s.erro} />
      <div className="grid gap-6 xl:grid-cols-3">
        <Secao titulo="Arquivos" sub="Minutos desde a última gravação">
          <ul className="space-y-2 text-[13px]">
            {Object.entries(s.dados?.arquivos || {}).map(([k, v]: [string, any]) => (
              <li key={k} className="flex items-center justify-between gap-3">
                <span className="truncate font-mono text-xs">{k}</span>
                {v ? <span className={`pilula ${v.min_atras > 90 ? 'bg-rose-50 text-rose-700' : v.min_atras > 30 ? 'bg-amber-50 text-amber-800' : 'bg-esmeralda-fundo text-esmeralda-escuro'}`}>{v.min_atras} min</span> : <span className="text-xs text-apagado">não existe</span>}
              </li>
            ))}
          </ul>
        </Secao>
        <Secao titulo="Regras dos robôs" sub="robo-config*.json (só leitura)" className="xl:col-span-2">
          <div className="grid gap-4 md:grid-cols-3">
            {Object.entries(c.dados || {}).map(([f, x]: [string, any]) => (
              <div key={f} className="rounded-xl bg-fundo p-3 text-xs">
                <div className="mb-2 text-sm font-semibold capitalize">{f}</div>
                <dl className="grid grid-cols-2 gap-y-1">
                  <dt className="text-apagado">Intervalo</dt><dd>{x.intervalo_min} min</dd>
                  <dt className="text-apagado">Janela</dt><dd>{x.inicio}–{x.fim}</dd>
                  <dt className="text-apagado">Desconto mín.</dt><dd>{x.desconto_min ?? '—'}%</dd>
                  <dt className="text-apagado">Preço mín.</dt><dd>R$ {x.preco_min ?? '—'}</dd>
                  <dt className="text-apagado">Mín. membros</dt><dd>{x.min_membros_postar ?? '—'}</dd>
                  <dt className="text-apagado">Tag Amazon</dt><dd className="font-mono">{x.tag_amazon || '—'}</dd>
                </dl>
                <div className="mt-2 text-apagado">{x.termos.length} termos de busca</div>
              </div>
            ))}
          </div>
        </Secao>
      </div>
      <Secao className="mt-6" titulo="grupos.log" sub="Hora de Brasília. Mais recentes primeiro."
        acao={
          <form className="flex flex-wrap gap-2">
            <input name="filtro" defaultValue={filtro} placeholder="filtrar (ex.: robô, espelho, erro)" className="campo w-full sm:w-64" />
            <button className="botao-sec">Filtrar</button>
            {filtro && <Link href="/sistema" className="botao-sec">Limpar</Link>}
          </form>
        }>
        <pre className="max-h-[520px] overflow-auto rounded-xl bg-tinta p-4 text-[11.5px] leading-relaxed text-slate-200">
          {(l.dados?.linhas || []).map((x: string, i: number) => (
            <div key={i} className={/erro|falh|HTTP 4|HTTP 5/i.test(x) ? 'text-rose-300' : /postou/.test(x) ? 'text-emerald-300' : ''}>{x}</div>
          ))}
        </pre>
      </Secao>
    </>
  )
}
