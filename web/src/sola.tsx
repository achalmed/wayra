/**
 * El kit de transmisiones SOLO en el navegador (Wayra): la cáscara mínima de Tiqsi con el módulo web del kit, contra el
 * anfitrión mínimo del backend (wayra/sola.py). No importa nada de Qillqa. Se construye desde la raíz con
 * `npm run web:construir`.
 */
import { createRoot } from 'react-dom/client'
import { CascaronMinimo } from '@qillqa/tiqsi/minimo'
import { WAYRA } from './componentes/obs/modulo'

createRoot(document.getElementById('root')!).render(<CascaronMinimo modulo={WAYRA} />)
