import type { Config } from 'tailwindcss'

export default {
  content: ['./src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        fundo: '#eef0f5',
        lima: { DEFAULT: '#c6f432', escuro: '#365314' },
        noite: '#0f172a',
        painel: '#ffffff',
        tinta: '#0f172a',
        apagado: '#5a6a82',
        borda: '#e2e8f0',
        esmeralda: { DEFAULT: '#10b981', escuro: '#0f9f73', claro: '#d1fae5', fundo: '#ecfdf5' },
        casa: '#0f9f73',
        mercado: '#4f5bd5',
        perfume: '#d4891c',
        alerta: '#b45309',
        perigo: '#dc2626',
      },
      fontFamily: { sans: ['var(--font-inter)', 'system-ui', 'sans-serif'], display: ['var(--font-display)', 'var(--font-inter)', 'sans-serif'] },
      boxShadow: { cartao: '0 1px 2px rgba(15,23,42,.04), 0 4px 16px -8px rgba(15,23,42,.08)' },
    },
  },
  plugins: [],
} satisfies Config
