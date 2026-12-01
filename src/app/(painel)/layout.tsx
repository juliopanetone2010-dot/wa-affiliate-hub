import Sidebar from '@/components/Sidebar'
import AtivarAvisos from '@/components/AtivarAvisos'
import Navegando from '@/components/Navegando'
import { Suspense } from 'react'

export const dynamic = 'force-dynamic'

export default function LayoutPainel({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen lg:flex">
      <Suspense fallback={null}><Navegando /></Suspense>
      <Sidebar />
      <main className="min-w-0 flex-1 overflow-x-clip">
        <div className="mx-auto max-w-[1400px] px-4 pb-10 pt-4 sm:px-8 sm:pt-6"><AtivarAvisos />{children}</div>
      </main>
    </div>
  )
}
