from fastapi import APIRouter, Depends, HTTPException, status
import models
from schemas import UsuarioSchema, LoginSchema, ResponsePedidoSchema
from sqlalchemy.orm import Session
from dependecies import pegar_sessao, verificar_token
from schemas import PedidosSchema, ItemPedidosSchema
from models import Pedido, Usuario
from typing import List


order_router = APIRouter(prefix="/pedidos", tags=["pedidos"], dependencies=[Depends(verificar_token)])

@order_router.get("/")
async def pedidos():
    return {"message": "List of orders"}


@order_router.post("/pedido")
async def criar_pedido(pedido_schema: PedidosSchema, session: Session = Depends(pegar_sessao)):
    novo_pedido = Pedido(**pedido_schema.dict())
    session.add(novo_pedido)
    session.commit()
    return {"mensagem": f"Pedido criado com sucesso para o usuário {novo_pedido.id_usuario}"}


@order_router.post("/pedido/cancelar/{id_pedido}")
async def cancelar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido não encontrado")

    if not usuario.admin and pedido.id_usuario != usuario.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para cancelar este pedido")
    
    pedido.status = "CANCELADO"
    session.commit()
    return {"mensagem": f"Pedido {id_pedido} cancelado com sucesso",
            "pedido": pedido

            }

@order_router.get("/listar")
async def listar_pedidos(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    if not usuario.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para listar os pedidos")

    else:
        pedidos = session.query(Pedido).all()
        return {

            "pedidos": pedidos

            }


@order_router.post("/item")
async def adicionar_item_pedido(id_pedido: int, item_pedido_schema: ItemPedidosSchema, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    pedido = session.query(Pedido).filter(Pedido.id == item_pedido_schema.pedido).first()
    if not pedido:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido não encontrado")

    if not usuario.admin and pedido.id_usuario != usuario.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para adicionar itens a este pedido")

    item_pedido = ItemPedidosSchema(item_pedido_schema.quantidade, 
                                    item_pedido_schema.sabor, item_pedido_schema.tamanho, 
                                    item_pedido_schema.preco_unitario, 
                                    item_pedido_schema.pedido)
    pedido.calcular_preco()
    session.add(item_pedido)
    session.commit()

    return {"mensagem": f"Item adicionado ao pedido {pedido.id} com sucesso",
            "pedido": pedido,}



@order_router.post("/pedido/remover-item/{id_item_pedido}")
async def remover_item_pedido(id_item_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    item_pedido = session.query(models.ItemPedido).filter(models.ItemPedido.id == id_item_pedido).first()
    if not item_pedido:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item do pedido não encontrado")

    pedido = session.query(Pedido).filter(Pedido.id == item_pedido.pedido).first()
    if not pedido:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido não encontrado")

    if not usuario.admin and pedido.id_usuario != usuario.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para remover itens deste pedido")

    session.delete(item_pedido)
    item_pedido.pedido.calcular_preco()  # Recalcula o preço do pedido após a remoção do item
    session.commit()

    return {"mensagem": "item removido com sucesso",
            "preco_pedido": item_pedido.pedido.preco}



#visualizar  1 usuário

@order_router.get("/pedido/{id_pedido}")
async def visualizar_pedido(id_pedido: int, session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    pedido = session.query(Pedido).filter(Pedido.id == id_pedido).first()
    if not pedido:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido não encontrado")

    if not usuario.admin and pedido.id_usuario != usuario.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você não tem permissão para visualizar este pedido")

    return {"quantidade_itens_pedido": len(pedido.itens),
            "pedido": pedido}



# visualizar todos os pedidos de um usuário específico
@order_router.get("/listar/pedidos-usuario", response_model=list[ResponsePedidoSchema])
async def listar_pedidos(session: Session = Depends(pegar_sessao), usuario: Usuario = Depends(verificar_token)):
    pedidos_usuario = session.query(Pedido).filter(Pedido.id_usuario == usuario.id).all()
    return {"pedidos": pedidos_usuario}