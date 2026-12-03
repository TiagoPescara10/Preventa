"""Endpoints de autenticación y gestión de usuarios (solo ADMIN).

El access token va en el body de la respuesta (el frontend lo guarda en memoria).
El refresh token solo se envía como cookie httpOnly, con los atributos de
settings.JWT_REFRESH_COOKIE (configurables por entorno).

Login, refresh y logout actúan con esa cookie: verifican el origen del pedido contra CSRF
(core/seguridad.py). El login además tiene límite de intentos (throttles.py).
"""

from contextlib import suppress

from django.conf import settings
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from core.permissions import IsAdmin
from core.seguridad import OrigenConfiable

from . import selectors, services
from .serializers import (
    UsuarioAdminSerializer,
    UsuarioCrearSerializer,
    UsuarioEditarSerializer,
    UsuarioFiltroSerializer,
    UsuarioSerializer,
)
from .throttles import DemasiadosIntentos, LoginPorEmail, LoginPorIP


def _cookie() -> dict:
    """Se lee en cada pedido (no al importar), así los tests pueden cambiarla por entorno."""
    return settings.JWT_REFRESH_COOKIE


def _set_refresh_cookie(response, refresh: str):
    cookie = _cookie()
    response.set_cookie(
        cookie["NAME"],
        refresh,
        max_age=cookie["MAX_AGE"],
        path=cookie["PATH"],
        httponly=cookie["HTTPONLY"],
        secure=cookie["SECURE"],
        samesite=cookie["SAMESITE"],
    )


class LoginView(TokenObtainPairView):
    """POST email + password -> {"access": ...} y cookie del refresh.

    Con límite de intentos por IP y por email: al pasarlo responde 429 con Retry-After.
    """

    permission_classes = [OrigenConfiable]
    throttle_classes = [LoginPorIP, LoginPorEmail]

    def throttled(self, request, wait):
        raise DemasiadosIntentos(wait)

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0]) from e

        data = serializer.validated_data
        response = Response(
            {"access": data["access"], "usuario": UsuarioSerializer(serializer.user).data},
            status=status.HTTP_200_OK,
        )
        _set_refresh_cookie(response, data["refresh"])
        return response


class RefreshView(APIView):
    """POST con la cookie del refresh -> nuevo {"access": ...}."""

    permission_classes = [OrigenConfiable]
    authentication_classes = []

    @extend_schema(
        request=None,
        responses=inline_serializer("AccessToken", {"access": serializers.CharField()}),
    )
    def post(self, request):
        refresh = request.COOKIES.get(_cookie()["NAME"])
        if not refresh:
            return Response(
                {"detail": "Falta el refresh token."}, status=status.HTTP_401_UNAUTHORIZED
            )

        serializer = TokenRefreshSerializer(data={"refresh": refresh})
        try:
            serializer.is_valid(raise_exception=True)
        except (TokenError, AuthenticationFailed):
            # Cubre InvalidToken y un usuario desactivado. Se responde directamente: sin
            # authentication_classes, DRF convertiría AuthenticationFailed en un 403.
            return Response(
                {"detail": "Refresh token inválido o expirado."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        response = Response({"access": serializer.validated_data["access"]})
        if "refresh" in serializer.validated_data:  # solo si ROTATE_REFRESH_TOKENS está activo
            _set_refresh_cookie(response, serializer.validated_data["refresh"])
        return response


class LogoutView(APIView):
    """POST -> pone el refresh token en la blacklist y borra su cookie."""

    permission_classes = [OrigenConfiable]
    authentication_classes = []

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        refresh = request.COOKIES.get(_cookie()["NAME"])
        if refresh:
            # Ya es inválido o expiró: no hay nada que revocar.
            with suppress(TokenError):
                RefreshToken(refresh).blacklist()

        response = Response(status=status.HTTP_204_NO_CONTENT)
        cookie = _cookie()
        response.delete_cookie(cookie["NAME"], path=cookie["PATH"], samesite=cookie["SAMESITE"])
        return response


class MeView(APIView):
    """GET del usuario autenticado."""

    @extend_schema(responses=UsuarioSerializer)
    def get(self, request):
        return Response(UsuarioSerializer(request.user).data)


@extend_schema_view(
    list=extend_schema(parameters=[UsuarioFiltroSerializer]),
    create=extend_schema(request=UsuarioCrearSerializer, responses={201: UsuarioAdminSerializer}),
    partial_update=extend_schema(request=UsuarioEditarSerializer),
    desactivar=extend_schema(request=None),
    activar=extend_schema(request=None),
)
class UsuarioViewSet(viewsets.GenericViewSet):
    """Gestión de usuarios: listar, crear, detalle, editar nombre/rol, activar/desactivar.

    Sin DELETE: los usuarios se desactivan (RN-09). Solo ADMIN.
    """

    permission_classes = [IsAdmin]
    serializer_class = UsuarioAdminSerializer
    queryset = selectors.listar_usuarios()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def list(self, request):
        filtros = UsuarioFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        f = filtros.validated_data
        usuarios = selectors.listar_usuarios(
            busqueda=f.get("search"), rol=f.get("rol"), activo=f.get("activo")
        )
        page = self.paginate_queryset(usuarios)
        return self.get_paginated_response(UsuarioAdminSerializer(page, many=True).data)

    def create(self, request):
        entrada = UsuarioCrearSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        usuario = services.crear_usuario(**entrada.validated_data)
        return Response(UsuarioAdminSerializer(usuario).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        return Response(UsuarioAdminSerializer(self._get_usuario(pk)).data)

    def partial_update(self, request, pk=None):
        usuario = self._get_usuario(pk)
        entrada = UsuarioEditarSerializer(data=request.data, context={"usuario": usuario})
        entrada.is_valid(raise_exception=True)
        usuario = services.editar_usuario(
            usuario=usuario, actor=request.user, **entrada.validated_data
        )
        return Response(UsuarioAdminSerializer(usuario).data)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None):
        usuario = services.desactivar_usuario(usuario=self._get_usuario(pk), actor=request.user)
        return Response(UsuarioAdminSerializer(usuario).data)

    @action(detail=True, methods=["post"])
    def activar(self, request, pk=None):
        usuario = services.activar_usuario(usuario=self._get_usuario(pk))
        return Response(UsuarioAdminSerializer(usuario).data)

    def _get_usuario(self, pk):
        return get_object_or_404(selectors.listar_usuarios(), pk=pk)
