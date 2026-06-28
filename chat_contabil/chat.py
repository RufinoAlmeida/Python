import sys

sys.stdout.reconfigure(encoding='utf-8')

while True:
    print("\nMENU")
    print("1 - Olá")
    print("2 - Como você está?")
    print("3 - Sair")

    opcao = input("Escolha uma opção: ")

    if opcao == "1":
        print("Olá! Seja bem-vindo.")

    elif opcao == "2":
        print("Espero que esteja tendo um ótimo dia!")

    elif opcao == "3":
        print("Programa encerrado.")
        break

    else:
        print("Erro: digite apenas 1, 2 ou 3.")