"""Guarda habitaciones, nodos y lecturas en SQLite."""

import hashlib
import secrets
import sqlite3
import threading
from datetime import UTC, datetime, timedelta

ESQUEMA = """
pragma journal_mode = wal;
pragma foreign_keys = on;
create table if not exists habitacion (
  id integer primary key,
  nombre text not null unique,
  temp_umbral real not null,
  co_umbral integer not null
);
create table if not exists nodo (
  id integer primary key,
  habitacion_id integer not null references habitacion(id) on delete cascade,
  nombre text not null,
  clave text not null unique,
  visto text
);
create table if not exists lectura (
  id integer primary key,
  nodo_id integer not null references nodo(id) on delete cascade,
  momento text not null,
  temperatura real,
  humedad real,
  co integer not null,
  ventilador integer not null
);
create index if not exists lectura_nodo on lectura(nodo_id, momento);
"""


def ahora() -> datetime:
    return datetime.now(UTC)


def texto(momento: datetime) -> str:
    return momento.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def cifrar(clave: str) -> str:
    return hashlib.sha256(clave.encode()).hexdigest()


class Repetida(Exception):
    pass


class Base:
    def __init__(self, ruta: str):
        self._candado = threading.Lock()
        self._db = sqlite3.connect(ruta, check_same_thread=False, isolation_level=None)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(ESQUEMA)

    def _filas(self, sql: str, *valores) -> list[dict]:
        with self._candado:
            return [dict(f) for f in self._db.execute(sql, valores).fetchall()]

    def _una(self, sql: str, *valores) -> dict | None:
        filas = self._filas(sql, *valores)
        return filas[0] if filas else None

    # Habitaciones

    def crear_habitacion(self, nombre: str, temp_umbral: float, co_umbral: int) -> int:
        try:
            return self._una("insert into habitacion(nombre, temp_umbral, co_umbral) values (?,?,?) returning id",
                             nombre, temp_umbral, co_umbral)["id"]
        except sqlite3.IntegrityError:
            raise Repetida from None

    def cambiar_umbrales(self, habitacion: int, temp_umbral: float, co_umbral: int) -> bool:
        return bool(self._filas("update habitacion set temp_umbral=?, co_umbral=? where id=? returning id",
                                temp_umbral, co_umbral, habitacion))

    def borrar_habitacion(self, habitacion: int) -> bool:
        return bool(self._filas("delete from habitacion where id=? returning id", habitacion))

    def habitaciones(self) -> list[dict]:
        """Cada habitación con sus nodos, y cada nodo con su última lectura."""
        nodos = self._filas("""
            select n.id, n.habitacion_id, n.nombre, n.visto, l.momento, l.temperatura, l.humedad, l.co, l.ventilador
            from nodo n left join lectura l on l.id = (
              select id from lectura where nodo_id = n.id order by momento desc, id desc limit 1)
            order by n.id""")
        salida = []
        for h in self._filas("select * from habitacion order by id"):
            suyos = []
            for n in nodos:
                if n["habitacion_id"] != h["id"]:
                    continue
                ultima = None
                if n["momento"]:
                    ultima = {k: n[k] for k in ("momento", "temperatura", "humedad", "co")}
                    ultima["ventilador"] = bool(n["ventilador"])
                suyos.append({"id": n["id"], "nombre": n["nombre"], "visto": n["visto"], "ultima": ultima})
            salida.append({**h, "nodos": suyos})
        return salida

    # Nodos

    def crear_nodo(self, habitacion: int, nombre: str) -> tuple[int, str]:
        """La clave se devuelve una sola vez: en la base queda cifrada."""
        clave = secrets.token_urlsafe(18)
        nodo = self._una("insert into nodo(habitacion_id, nombre, clave) values (?,?,?) returning id",
                         habitacion, nombre, cifrar(clave))
        return nodo["id"], clave

    def nodo_por_clave(self, clave: str) -> dict | None:
        return self._una("""select n.id, h.temp_umbral, h.co_umbral from nodo n
                            join habitacion h on h.id = n.habitacion_id where n.clave = ?""", cifrar(clave))

    def existe_nodo(self, nodo: int) -> bool:
        return self._una("select 1 from nodo where id=?", nodo) is not None

    # Lecturas

    def guardar_lectura(self, nodo: int, temperatura: float | None, humedad: float | None, co: int, ventilador: bool,
                        momento: datetime | None = None) -> None:
        cuando = texto(momento or ahora())
        with self._candado:
            self._db.execute("begin")
            self._db.execute(
                "insert into lectura(nodo_id, momento, temperatura, humedad, co, ventilador) values (?,?,?,?,?,?)",
                (nodo, cuando, temperatura, humedad, co, ventilador))
            self._db.execute("update nodo set visto=? where id=?", (cuando, nodo))
            self._db.execute("commit")

    def historia(self, nodo: int, horas: int, puntos: int = 120) -> list[dict]:
        """Promedia por tramos para que un día entero quepa en un gráfico."""
        inicio = ahora() - timedelta(hours=horas)
        tramo = max(1, horas * 3600 // puntos)
        return self._filas("""
            select min(momento) as momento, round(avg(temperatura), 1) as temperatura, round(avg(humedad), 1) as humedad,
                   cast(round(avg(co)) as integer) as co, max(co) as co_maximo, round(avg(ventilador), 2) as ventilador
            from lectura where nodo_id = ? and momento >= ?
            group by unixepoch(momento) / ? order by 1""", nodo, texto(inicio), tramo)

    def limpiar(self, dias: int) -> int:
        return len(self._filas("delete from lectura where momento < ? returning id", texto(ahora() - timedelta(days=dias))))
