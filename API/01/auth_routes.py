from fastapi import APIRouter, Depends, HTTPException, status
from models import Usuario, db
from sqlalchemy.orm import sessionmaker
from dependecies import pegar_sessao
from main import bcrypt_context
from schemas import UsuarioSchema, LoginSchema
from sqlalchemy.orm import Session

auth_router = APIRouter(prefix="/auth", tags=["auth"])


# TOKEN

def criar_token(id_usuario: int):
    token = "1234567890{0}".format(id_usuario)  # Aqui você pode implementar a lógica para criar um token real
    return token


#Autenticar 

def autenticar_usuario(email: str, senha: str, session: Session):
    usuario = session.query(Usuario).filter(Usuario.email == email).first()
    if not usuario:
        return False
    if not bcrypt_context.verify(senha, usuario.senha):
        return False
    return usuario



@auth_router.get("/")
async def home():
    return{"mensagem": "você acessou uma rota"}


@auth_router.post("/criar_conta")
async def criar_conta(usuario_schema: UsuarioSchema, session: Session = Depends(pegar_sessao)):
    usuario = session.query(Usuario).filter(Usuario.email == usuario_schema.email).first()
    if usuario:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail="Usuário já existe")
    
    else:
        senha_criptografada = bcrypt_context.hash(usuario_schema.senha)
        novo_usuario = Usuario(nome=usuario_schema.nome, email=usuario_schema.email, 
                               senha=senha_criptografada, ativo=usuario_schema.ativo, admin=usuario_schema.admin)
        session.add(novo_usuario)
        session.commit()
        return {"mensagem": f"Usuário criado com sucesso {usuario_schema.nome}"}


@auth_router.post("/login")
async def login(login_schema: LoginSchema, session: Session = Depends(pegar_sessao)):
    usuario = autenticar_usuario(login_schema.email, login_schema.senha, session)
    if not usuario:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas")

        acess_token = criar_token(usuario.id)
        return {"mensagem": f"Login realizado com sucesso", "token": acess_token}