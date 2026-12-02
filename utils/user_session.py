"""Current application identity and role-based screen access."""

from dataclasses import dataclass


@dataclass(frozen=True)
class UserSession:
    name: str
    role: str
    employee_id: int = None
    barber_id: int = None


_CURRENT_USER = UserSession("Administrador", "admin")

_SCREEN_ACCESS = {
    "admin": None,
    "recepcao": {"atendimento", "agenda", "clientes"},
    "barbeiro": {"atendimento", "agenda"},
}


def set_current_user(user):
    if not isinstance(user, UserSession) or user.role not in _SCREEN_ACCESS:
        raise ValueError("Perfil de usuário inválido.")
    global _CURRENT_USER
    _CURRENT_USER = user


def get_current_user():
    return _CURRENT_USER


def can_access_screen(screen):
    if _CURRENT_USER.role not in _SCREEN_ACCESS:
        return False
    allowed = _SCREEN_ACCESS[_CURRENT_USER.role]
    return allowed is None or screen in allowed


def require_screen_access(screen):
    if not can_access_screen(screen):
        raise PermissionError("Seu perfil não tem acesso a esta função.")


def require_role(*roles):
    if _CURRENT_USER.role not in roles:
        raise PermissionError("Seu perfil não tem permissão para esta operação.")
