// 01/12 Julio: "sinto a dash muito lenta quando clico". Sem isto o clique ficava parado até o VPS responder; agora a
// tela troca na hora com este esqueleto e os dados entram quando chegam.
export default function Carregando() {
  return (
    <div className="animate-pulse" aria-busy="true" aria-label="Carregando">
      <div className="mb-6 mt-2 space-y-2">
        <div className="h-8 w-56 rounded-xl bg-slate-200" />
        <div className="h-4 w-80 max-w-full rounded-lg bg-slate-200/70" />
      </div>
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {[0, 1, 2, 3].map((k) => <div key={k} className="cartao h-28" />)}
      </div>
      <div className="grid gap-6 xl:grid-cols-[1.6fr_1fr]">
        <div className="cartao h-80" />
        <div className="cartao h-80" />
      </div>
    </div>
  )
}
