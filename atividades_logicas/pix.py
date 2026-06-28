# ================================
# SIMULADOR DE PIX (CLI)
# ================================

class Usuario:
    def __init__(self, nome, saldo, chave_pix):
        self.nome = nome
        self.saldo = saldo
        self.chave_pix = chave_pix

    def transferir(self, destino, valor):
        if valor <= 0:
            return False, "Valor inválido."
        if valor > self.saldo:
            return False, "Saldo insuficiente."

        self.saldo -= valor
        destino.saldo += valor
        return True, "Transferência realizada com sucesso."


def criar_usuario(nome):
    print(f"\n--- Cadastro de {nome} ---")

    while True:
        try:
            saldo = float(input(f"Informe o saldo inicial de {nome}: R$ "))
            if saldo < 0:
                print("Saldo não pode ser negativo.")
                continue
            break
        except ValueError:
            print("Digite um valor numérico válido.")

    chave = input(f"Cadastre a chave PIX de {nome}: ").strip()

    return Usuario(nome, saldo, chave)


def confirmar_sim_nao(pergunta):
    while True:
        resp = input(pergunta + " (sim/não): ").strip().lower()
        if resp in ["sim", "s", "yes", "y"]:
            return True
        elif resp in ["não", "nao", "n", "no"]:
            return False
        else:
            print("Resposta inválida. Digite 'sim' ou 'não'.")


def main():
    print("=== SIMULADOR DE PIX ===")

    # Cadastro dos usuários
    lola = criar_usuario("Lola")
    snoopy = criar_usuario("Snoopy")

    # Pergunta de transferência
    deseja_transferir = confirmar_sim_nao(
        "\nSnoopy deseja fazer uma transferência para Lola?"
    )

    if not deseja_transferir:
        print("Operação encerrada.")
        return

    # Verificação da chave PIX
    chave_informada = input("\nInforme a chave PIX da Lola: ").strip()

    if chave_informada != lola.chave_pix:
        print("Chave PIX incorreta. Operação cancelada.")
        return

    # Valor da transferência
    while True:
        try:
            valor = float(input("Informe o valor da transferência: R$ "))
            break
        except ValueError:
            print("Digite um valor válido.")

    # Execução da transferência
    sucesso, mensagem = snoopy.transferir(lola, valor)
    print("\n" + mensagem)

    # Resultado final
    print("\n=== SALDOS ATUALIZADOS ===")
    print(f"{snoopy.nome}: R$ {snoopy.saldo:.2f}")
    print(f"{lola.nome}: R$ {lola.saldo:.2f}")


if __name__ == "__main__":
    main()