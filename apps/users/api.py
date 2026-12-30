from django.contrib.auth import authenticate, get_user_model
from ninja import Router
from ninja.errors import HttpError

from apps.users.auth import AuthBearer, create_access_token
from apps.users.schemas import LoginIn, RegisterIn, TokenOut, UserOut

User = get_user_model()

router = Router(tags=["Auth"])


@router.post("/register", response={201: UserOut}, auth=None, summary="Registrasi akun peminjam baru")
def register(request, payload: RegisterIn):
    if User.objects.filter(username__iexact=payload.username).exists():
        raise HttpError(400, "Username sudah digunakan.")
    if User.objects.filter(email__iexact=payload.email).exists():
        raise HttpError(400, "Email sudah terdaftar.")

    user = User.objects.create_user(
        username=payload.username,
        email=payload.email,
        password=payload.password,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        nim_nip=payload.nim_nip,
        role=User.Role.USER,
    )
    return 201, user


@router.post("/login", response=TokenOut, auth=None, summary="Login dan dapatkan JWT access token")
def login(request, payload: LoginIn):
    user = authenticate(request, username=payload.username, password=payload.password)
    if user is None and "@" in payload.username:
        matched_user = User.objects.filter(email__iexact=payload.username).first()
        if matched_user and matched_user.check_password(payload.password) and matched_user.is_active:
            user = matched_user

    if user is None:
        raise HttpError(401, "Username atau password salah.")

    token = create_access_token(user)
    return {"access_token": token, "token_type": "Bearer", "user": user}


@router.get("/me", response=UserOut, auth=AuthBearer(), summary="Profil pengguna yang sedang login")
def me(request):
    return request.auth
