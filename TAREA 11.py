#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sistema Avanzado de Gestión de Inventario (Consola)
---------------------------------------------------
- POO con clases Producto e Inventario
- Uso de colecciones: dict (almacenamiento principal), set (índice de nombres),
  list (resultados y vistas), tuple (menú de opciones)
- Persistencia en archivos JSON
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Set, Tuple
import json
import os
import re


# ==========================
# Utilidades
# ==========================

def normalizar_nombre(nombre: str) -> str:
    """Normaliza un nombre para búsquedas: minúsculas y espacios simples."""
    return re.sub(r'\s+', ' ', nombre.strip().lower())


def tokenizar(nombre: str) -> Set[str]:
    """
    Convierte un nombre en un conjunto de tokens (palabras) para indexación.
    Ej.: "Leche Entera 1L" -> {"leche", "entera", "1l"}
    """
    base = normalizar_nombre(nombre)
    # Dividir por espacios y caracteres no alfanuméricos (incluye letras con acentos)
    tokens = re.split(r'[^0-9a-záéíóúüñ]+', base)
    return {t for t in tokens if t}


# ==========================
# Modelo de dominio
# ==========================

@dataclass
class Producto:
    """
    Clase Producto con encapsulación a través de properties.
    Se implementa con dataclass para facilitar serialización,
    pero se exponen getters/setters validados con @property.
    """
    _id: int
    _nombre: str
    _cantidad: int
    _precio: float

    # ---- Getters/Setters con validación ----
    @property
    def id(self) -> int:
        return self._id

    @id.setter
    def id(self, value: int) -> None:
        if not isinstance(value, int) or value < 0:
            raise ValueError("El ID debe ser un entero no negativo.")
        self._id = value

    @property
    def nombre(self) -> str:
        return self._nombre

    @nombre.setter
    def nombre(self, value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("El nombre no puede estar vacío.")
        self._nombre = value.strip()

    @property
    def cantidad(self) -> int:
        return self._cantidad

    @cantidad.setter
    def cantidad(self, value: int) -> None:
        if not isinstance(value, int) or value < 0:
            raise ValueError("La cantidad debe ser un entero >= 0.")
        self._cantidad = value

    @property
    def precio(self) -> float:
        return self._precio

    @precio.setter
    def precio(self, value: float) -> None:
        if not isinstance(value, (int, float)) or value < 0:
            raise ValueError("El precio debe ser un número >= 0.")
        self._precio = float(value)

    # ---- Serialización ----
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "nombre": self.nombre,
            "cantidad": self.cantidad,
            "precio": self.precio,
        }

    @staticmethod
    def from_dict(d: Dict) -> 'Producto':
        return Producto(
            _id=int(d["id"]),
            _nombre=str(d["nombre"]),
            _cantidad=int(d["cantidad"]),
            _precio=float(d["precio"]),
        )


class Inventario:
    """
    Inventario con:
    - dict[int, Producto] productos: acceso O(1) por ID
    - dict[str, set[int]] indice_nombre: tokens -> IDs para búsqueda rápida
    """
    def __init__(self) -> None:
        self.productos: Dict[int, Producto] = {}
        self.indice_nombre: Dict[str, Set[int]] = {}

    # ---- Gestión de índice ----
    def _indexar_producto(self, p: Producto) -> None:
        for tk in tokenizar(p.nombre):
            self.indice_nombre.setdefault(tk, set()).add(p.id)

    def _desindexar_producto(self, p: Producto) -> None:
        for tk in tokenizar(p.nombre):
            ids = self.indice_nombre.get(tk)
            if ids:
                ids.discard(p.id)
                if not ids:
                    self.indice_nombre.pop(tk, None)

    # ---- Operaciones CRUD ----
    def anadir_producto(self, p: Producto) -> None:
        if p.id in self.productos:
            raise KeyError(f"Ya existe un producto con ID {p.id}.")
        self.productos[p.id] = p
        self._indexar_producto(p)

    def eliminar_producto(self, producto_id: int) -> None:
        p = self.productos.pop(producto_id, None)
        if p is None:
            raise KeyError(f"No existe el producto con ID {producto_id}.")
        self._desindexar_producto(p)

    def actualizar_cantidad(self, producto_id: int, nueva_cantidad: int) -> None:
        p = self._obtener(producto_id)
        self._desindexar_producto(p)
        p.cantidad = nueva_cantidad
        self._indexar_producto(p)

    def actualizar_precio(self, producto_id: int, nuevo_precio: float) -> None:
        p = self._obtener(producto_id)
        self._desindexar_producto(p)
        p.precio = nuevo_precio
        self._indexar_producto(p)

    def _obtener(self, producto_id: int) -> Producto:
        p = self.productos.get(producto_id)
        if p is None:
            raise KeyError(f"No existe el producto con ID {producto_id}.")
        return p

    # ---- Búsquedas y vistas ----
    def buscar_por_nombre(self, consulta: str) -> List[Producto]:
        """
        Búsqueda por tokens. Si no hay coincidencia directa en el índice,
        realiza una búsqueda por subcadena como respaldo.
        """
        q_tokens = tokenizar(consulta)
        if not q_tokens:
            return []

        # Intersección de conjuntos de IDs por token: AND lógico.
        conjuntos: List[Set[int]] = []
        for tk in q_tokens:
            conjuntos.append(self.indice_nombre.get(tk, set()))

        ids_candidatos: Set[int] = set.intersection(*conjuntos) if conjuntos else set()

        resultados: List[Producto] = [self.productos[i] for i in ids_candidatos]

        # Respaldo por subcadena si no hay tokens coincidentes
        if not resultados:
            sub = normalizar_nombre(consulta)
            for p in self.productos.values():
                if sub in normalizar_nombre(p.nombre):
                    resultados.append(p)

        # Orden alfabético por nombre
        resultados.sort(key=lambda x: normalizar_nombre(x.nombre))
        return resultados

    def listar_todos(self, ordenar_por: str = "id") -> List[Producto]:
        if ordenar_por == "nombre":
            return sorted(self.productos.values(), key=lambda p: normalizar_nombre(p.nombre))
        return sorted(self.productos.values(), key=lambda p: p.id)

    # ---- Persistencia ----
    def guardar_en_archivo(self, ruta: str) -> None:
        data = {str(pid): p.to_dict() for pid, p in self.productos.items()}
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def cargar_desde_archivo(self, ruta: str) -> None:
        if not os.path.exists(ruta):
            return
        with open(ruta, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.productos.clear()
        self.indice_nombre.clear()
        for _, p_dict in data.items():
            p = Producto.from_dict(p_dict)
            self.productos[p.id] = p
            self._indexar_producto(p)


# ==========================
# Interfaz de usuario (CLI)
# ==========================

ARCHIVO_POR_DEFECTO = "inventario.json"

def input_entero(msg: str) -> int:
    while True:
        try:
            return int(input(msg).strip())
        except ValueError:
            print("Valor inválido. Ingrese un entero.")

def input_flotante(msg: str) -> float:
    while True:
        try:
            return float(input(msg).strip())
        except ValueError:
            print("Valor inválido. Ingrese un número.")

def menu() -> None:
    inv = Inventario()
    inv.cargar_desde_archivo(ARCHIVO_POR_DEFECTO)

    opciones: Tuple[str, ...] = (
        "1) Añadir producto",
        "2) Eliminar producto por ID",
        "3) Actualizar cantidad",
        "4) Actualizar precio",
        "5) Buscar por nombre",
        "6) Mostrar todos (por ID)",
        "7) Mostrar todos (por nombre)",
        "8) Guardar inventario",
        "9) Cargar inventario",
        "0) Salir",
    )

    acciones = {
        "1": lambda: accion_anadir(inv),
        "2": lambda: accion_eliminar(inv),
        "3": lambda: accion_actualizar_cantidad(inv),
        "4": lambda: accion_actualizar_precio(inv),
        "5": lambda: accion_buscar(inv),
        "6": lambda: accion_listar(inv, por_nombre=False),
        "7": lambda: accion_listar(inv, por_nombre=True),
        "8": lambda: accion_guardar(inv),
        "9": lambda: accion_cargar(inv),
        "0": lambda: salir(inv),
    }

    while True:
        print("\n=== Sistema de Inventario ===")
        for op in opciones:
            print(op)
        eleccion = input("Seleccione una opción: ").strip()
        accion = acciones.get(eleccion)
        if accion is None:
            print("Opción no válida.")
            continue
        try:
            accion()
        except Exception as e:
            print(f"Error: {e}")


# ---- Acciones del menú ----

def accion_anadir(inv: Inventario) -> None:
    print("\n[Añadir producto]")
    pid = input_entero("ID (entero, único): ")
    nombre = input("Nombre: ").strip()
    cantidad = input_entero("Cantidad (entero >= 0): ")
    precio = input_flotante("Precio (>= 0): ")

    p = Producto(_id=pid, _nombre=nombre, _cantidad=cantidad, _precio=precio)
    inv.anadir_producto(p)
    print("Producto añadido.")

def accion_eliminar(inv: Inventario) -> None:
    print("\n[Eliminar producto]")
    pid = input_entero("ID del producto a eliminar: ")
    inv.eliminar_producto(pid)
    print("Producto eliminado.")

def accion_actualizar_cantidad(inv: Inventario) -> None:
    print("\n[Actualizar cantidad]")
    pid = input_entero("ID del producto: ")
    cantidad = input_entero("Nueva cantidad (entero >= 0): ")
    inv.actualizar_cantidad(pid, cantidad)
    print("Cantidad actualizada.")

def accion_actualizar_precio(inv: Inventario) -> None:
    print("\n[Actualizar precio]")
    pid = input_entero("ID del producto: ")
    precio = input_flotante("Nuevo precio (>= 0): ")
    inv.actualizar_precio(pid, precio)
    print("Precio actualizado.")

def accion_buscar(inv: Inventario) -> None:
    print("\n[Buscar por nombre]")
    q = input("Consulta: ").strip()
    resultados = inv.buscar_por_nombre(q)
    if not resultados:
        print("Sin resultados.")
        return
    imprimir_productos(resultados)

def accion_listar(inv: Inventario, por_nombre: bool) -> None:
    print("\n[Listar productos]")
    productos = inv.listar_todos(ordenar_por="nombre" if por_nombre else "id")
    if not productos:
        print("Inventario vacío.")
        return
    imprimir_productos(productos)

def accion_guardar(inv: Inventario) -> None:
    print("\n[Guardar inventario]")
    ruta = input(f"Ruta de archivo [{ARCHIVO_POR_DEFECTO}]: ").strip() or ARCHIVO_POR_DEFECTO
    inv.guardar_en_archivo(ruta)
    print(f"Inventario guardado en '{ruta}'.")

def accion_cargar(inv: Inventario) -> None:
    print("\n[Cargar inventario]")
    ruta = input(f"Ruta de archivo [{ARCHIVO_POR_DEFECTO}]: ").strip() or ARCHIVO_POR_DEFECTO
    inv.cargar_desde_archivo(ruta)
    print(f"Inventario cargado desde '{ruta}'.")

def salir(inv: Inventario) -> None:
    print("Saliendo...")
    raise SystemExit(0)


# ---- Salida amigable ----

def imprimir_productos(productos: List[Producto]) -> None:
    # Cabecera
    print(f"{'ID':>5}  {'Nombre':<30}  {'Cantidad':>8}  {'Precio':>10}")
    print("-" * 60)
    for p in productos:
        print(f"{p.id:>5}  {p.nombre:<30}  {p.cantidad:>8}  {p.precio:>10.2f}")


if __name__ == "__main__":
    menu()
