import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import type { ItemCatalogo } from '../../../types/catalogo'
import type { Rol, Usuario } from '../../../types/usuario'
import { AuthContext, type AuthContextValue, type MotivoSinSesion } from '../../auth/AuthContext'
import { claveCarrito, guardarCarrito, leerCarrito } from '../almacenamiento'
import { CarritoProvider } from '../CarritoProvider'
import { useCarrito } from '../useCarrito'

const YERBA: ItemCatalogo = {
  id: 1,
  codigo: 'YER-1',
  nombre: 'Yerba 1kg',
  presentacion: 'Bulto x10',
  categoria: { id: 1, nombre: 'Almacén' },
  precio: '38500.00',
  hay_stock: true,
}
const ACEITE: ItemCatalogo = { ...YERBA, id: 2, codigo: 'ACE-1', nombre: 'Aceite', precio: '0.10' }

function usuario(id: number, rol: Rol = 'CLIENTE'): Usuario {
  return {
    id,
    email: `u${id}@example.com`,
    nombre: `Usuario ${id}`,
    rol,
    comercio:
      rol === 'CLIENTE'
        ? { id, nombre_fantasia: 'Almacén', zona: { id: 1, nombre: 'Norte' } }
        : null,
  }
}

function auth(u: Usuario | null, motivo: MotivoSinSesion = 'sin-sesion'): AuthContextValue {
  return {
    usuario: u,
    cargando: false,
    motivoSinSesion: motivo,
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
}

/** Muestra el carrito y deja tocarlo con botones. */
function Sonda() {
  const c = useCarrito()
  return (
    <div>
      <p data-testid="lineas">{c.lineas.map((l) => `${l.nombre}:${l.cantidad}`).join(',')}</p>
      <p data-testid="productos">{c.cantidadProductos}</p>
      <p data-testid="total">{c.totalEstimado}</p>
      <button onClick={() => c.agregar(YERBA)}>agregar yerba</button>
      <button onClick={() => c.agregar(ACEITE)}>agregar aceite</button>
      <button onClick={() => c.cambiarCantidad(1, 5)}>yerba 5</button>
      <button onClick={() => c.cambiarCantidad(1, 5000)}>yerba 5000</button>
      <button onClick={() => c.quitar(1)}>quitar yerba</button>
      <button onClick={() => c.vaciar()}>vaciar</button>
    </div>
  )
}

function arbol(valor: AuthContextValue) {
  return (
    <AuthContext value={valor}>
      <CarritoProvider>
        <Sonda />
      </CarritoProvider>
    </AuthContext>
  )
}

let cambiarSesion: (valor: AuthContextValue) => void = () => {}

function montar(inicial = auth(usuario(1))) {
  const { rerender } = render(arbol(inicial))
  cambiarSesion = (valor) => rerender(arbol(valor))
  return userEvent.setup()
}

const lineas = () => screen.getByTestId('lineas').textContent
const productos = () => screen.getByTestId('productos').textContent

afterEach(() => localStorage.clear())

describe('CarritoProvider', () => {
  it('agrega, suma, cambia cantidades, quita y calcula el total estimado', async () => {
    const user = montar()

    await user.click(screen.getByText('agregar yerba'))
    await user.click(screen.getByText('agregar yerba'))
    await user.click(screen.getByText('agregar aceite'))
    expect(lineas()).toBe('Yerba 1kg:2,Aceite:1')
    expect(productos()).toBe('2')
    expect(screen.getByTestId('total')).toHaveTextContent('77000.1')

    await user.click(screen.getByText('yerba 5'))
    expect(lineas()).toBe('Yerba 1kg:5,Aceite:1')

    await user.click(screen.getByText('yerba 5000'))
    expect(lineas()).toBe('Yerba 1kg:999,Aceite:1')

    await user.click(screen.getByText('agregar yerba'))
    expect(lineas()).toBe('Yerba 1kg:999,Aceite:1')

    await user.click(screen.getByText('quitar yerba'))
    expect(lineas()).toBe('Aceite:1')
    expect(productos()).toBe('1')
  })

  it('persiste en localStorage con la clave del usuario y lo recupera al volver', async () => {
    const user = montar()
    await user.click(screen.getByText('agregar yerba'))

    expect(leerCarrito(1).map((l) => l.cantidad)).toEqual([1])
    expect(localStorage.getItem(claveCarrito(1))).toContain('Yerba 1kg')
  })

  it('al entrar carga el carrito guardado de ese usuario', () => {
    guardarCarrito(1, [
      {
        producto: 1,
        codigo: 'Y',
        nombre: 'Yerba',
        presentacion: 'B',
        precio: '10.00',
        cantidad: 3,
      },
    ])
    montar()

    expect(lineas()).toBe('Yerba:3')
  })

  it('al cerrar sesión se vacía y se borra lo guardado', async () => {
    const user = montar()
    await user.click(screen.getByText('agregar yerba'))

    act(() => cambiarSesion(auth(null, 'logout')))

    expect(lineas()).toBe('')
    expect(localStorage.getItem(claveCarrito(1))).toBeNull()
  })

  it('si la sesión expira se conserva para cuando vuelva a entrar', async () => {
    const user = montar()
    await user.click(screen.getByText('agregar yerba'))

    act(() => cambiarSesion(auth(null, 'expirada')))
    expect(lineas()).toBe('')
    act(() => cambiarSesion(auth(usuario(1))))

    expect(lineas()).toBe('Yerba 1kg:1')
  })

  it('otro usuario en el mismo navegador ve su propio carrito', async () => {
    const user = montar()
    await user.click(screen.getByText('agregar yerba'))

    act(() => cambiarSesion(auth(usuario(2))))

    expect(lineas()).toBe('')
    expect(leerCarrito(1)).toHaveLength(1)
  })

  it('vaciar lo deja vacío y borra lo guardado', async () => {
    const user = montar()
    await user.click(screen.getByText('agregar yerba'))
    await user.click(screen.getByText('vaciar'))

    expect(lineas()).toBe('')
    expect(localStorage.getItem(claveCarrito(1))).toBeNull()
  })

  it.each<Rol>(['ADMIN', 'OPERADOR'])('para %s no guarda nada', async (rol) => {
    const user = montar(auth(usuario(9, rol)))
    await user.click(screen.getByText('agregar yerba'))

    expect(lineas()).toBe('')
    expect(localStorage.length).toBe(0)
  })
})
