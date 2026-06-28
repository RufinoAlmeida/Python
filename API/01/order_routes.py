from fastapi import APIRouter, Depends, HTTPException, status
import models
from schemas import UsuarioSchema, LoginSchema
from sqlalchemy.orm import Session
from dependecies import pegar_sessao
from schemas import PedidosSchema
from models import Pedido



order_router = APIRouter(prefix="/pedidos", tags=["pedidos"])

@order_router.get("/")
async def pedidos():
    return {"message": "List of orders"}


@order_router.post("/pedido")
async def criar_pedido(pedido_schema: PedidosSchema, session: Session = Depends(pegar_sessao)):
    novo_pedido = Pedido(**pedido_schema.dict())
    session.add(novo_pedido)
    session.commit()
    return {"mensagem": f"Pedido criado com sucesso para o usuário {novo_pedido.id_usuario}"}




  