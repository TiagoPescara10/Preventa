"""Comando `seed_demo`: carga los datos de demostración (ver apps/pedidos/demo.py y
docs/demo.md).

    DEMO_PASSWORD='...' python manage.py seed_demo            # crea lo que falte
    DEMO_PASSWORD='...' python manage.py seed_demo --reset    # borra la demo y la vuelve a crear

Con DEBUG=False (producción), --reset exige además --forzar.
"""

import os

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.exceptions import ReglaDeNegocioError

from ... import demo


class Command(BaseCommand):
    help = (
        "Carga datos de demostración de una distribuidora ficticia: zonas, listas de "
        "precios, catálogo, comercios, usuarios de los tres roles y pedidos en todos los "
        "estados. Idempotente. La contraseña de los usuarios sale de DEMO_PASSWORD."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Borra solo los datos de la demo (con sus pedidos) y los vuelve a crear, "
            "con los pedidos del próximo reparto a partir de hoy.",
        )
        parser.add_argument(
            "--forzar",
            action="store_true",
            help="Necesario para usar --reset con DEBUG=False (producción).",
        )

    def handle(self, *args, reset: bool, forzar: bool, **options):
        password = self._password()
        if reset and not settings.DEBUG and not forzar:
            raise CommandError(
                "--reset borra datos y DEBUG está en False (producción): si de verdad "
                "querés borrar y volver a crear la demo, agregá --forzar."
            )

        try:
            if reset:
                borrados = demo.borrar()
                detalle = ", ".join(f"{n} {que}" for que, n in borrados.items() if n)
                self.stdout.write(f"Demo borrada: {detalle or 'no había datos de la demo'}.")
            resumen = demo.sembrar(password=password)
        except demo.DemoError as error:
            raise CommandError(str(error)) from error
        except ReglaDeNegocioError as error:
            # No debería pasar: los datos están armados para cumplir las reglas.
            raise CommandError(
                f"Una regla rechazó los datos de la demo ({error.codigo}): {error.detalle}"
            ) from error

        creados = ", ".join(f"{n} {que}" for que, n in resumen.creados.items())
        self.stdout.write(self.style.SUCCESS(f"Demo lista. Creados: {creados or 'nada nuevo'}."))
        if resumen.pedidos_existentes:
            self.stdout.write(
                "Los comercios de la demo ya tenían pedidos: no se crearon otros. Para "
                "regenerarlos con las fechas de hoy, usá --reset."
            )
        self.stdout.write(
            f"Próximo reparto (panel y consolidado): {resumen.fecha_proximo_reparto}."
        )
        self.stdout.write("Usuarios (contraseña: la de DEMO_PASSWORD):")
        for usuario in demo.USUARIOS:
            self.stdout.write(f"  {usuario.rol:<9} {usuario.email}")

    def _password(self) -> str:
        """DEMO_PASSWORD es obligatoria y tiene que pasar las mismas validaciones que
        cualquier contraseña del sistema. Nunca hay una contraseña fija en el código."""
        password = os.environ.get("DEMO_PASSWORD", "")
        if not password.strip():
            raise CommandError(
                "Falta la variable de entorno DEMO_PASSWORD con la contraseña de los "
                "usuarios demo. Ejemplo: DEMO_PASSWORD='una-clave-larga' python manage.py "
                "seed_demo"
            )
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(
                "DEMO_PASSWORD no sirve como contraseña: " + " ".join(error.messages)
            ) from error
        return password
