from fastapi import Depends, HTTPException, status
from main import SECRET_KEY, ALGORITHM, oauth2_scheme
from sqlalchemy.orm import sessionmaker, Session
from models import Usuario, db
from jose import jwt, JWTError 




def pegar_sessao():
    try:
        Session = sessionmaker(bind=db)
        sessao = Session()
        yield sessao
        
    finally:
        sessao.close()

def verificar_token(token: str=Depends(oauth2_scheme), session: Session = Depends(pegar_sessao)):
    try:
        dic_info =jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        id_usuario = dic_info.get("sub")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido, verifiquei o tempo do token")
    
    usuario = session.query(Usuario).filter(Usuario.id==id_usuario).first()
    if not usuario:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário não encontrado")
    return usuario 
