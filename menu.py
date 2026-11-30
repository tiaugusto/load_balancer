"""Menu administrativo integrado ao LB e ao monitoramento."""

import os
import select
import sys

from management.configure_logs import managenment_logs


def read_line(prompt, should_stop):
    print(prompt, end="", flush=True)
    data = bytearray()
    # Ler sem bloquear a parada e sem antecipar outras linhas do stdin.
    while not should_stop():
        if not select.select([sys.stdin], [], [], 0.2)[0]:
            continue
        char = os.read(sys.stdin.fileno(), 1)
        if not char:
            raise EOFError
        if char == b"\n":
            return data.decode(sys.stdin.encoding or "utf-8").strip()
        data.extend(char)
    raise EOFError


def header_padrao():
    print("\n--- Load Balancer ---\n"
          "1 - Ver lista de servidores\n"
          "2 - Habilitar/Desabilitar servidores\n"
          "3 - Iniciar/Parar servidores\n"
          "4 - Adicionar/Remover servidores\n"
          "5 - Informações da equipe\n"
          "6 - Configurações\n"
          "7 - Sair", flush=True)


def respostas(resposta, table, monitor, ask):
    match resposta:
        case "1":
            table.list_servers()
            return True
        case "5":
            print("Tiago Augusto Fiatte Prestes - GRR20232334\n"
                  "Gabriel Oliveira de Matos - GRR20240011")
            return True
        case "7":
            return False
        case "2":
            opcoes = [
                ("Habilitar servidor", "enable"),
                ("Desabilitar servidor", "disable"),
                ("Habilitar todos", "enable_all"),
                ("Desabilitar todos", "disable_all"),
            ]
        case "3":
            opcoes = [
                ("Iniciar servidor", "start"),
                ("Parar servidor", "stop"),
                ("Iniciar todos", "start_all"),
                ("Parar todos", "stop_all"),
            ]
        case "4":
            opcoes = [
                ("Adicionar servidor", "create"),
                ("Remover servidor", "delete"),
                ("Remover todos", "delete_all"),
            ]
        case "6":
            opcoes = [
                ("Mudar porta", "set_port"),
                ("Mudar IP", "set_ip"),
                ("Recarregar tabela do JSON", "reload"),
            ]
        case _:
            print("Opção inválida")
            return True

    if resposta != "6":
        opcoes.append(("Configurações", "settings"))
    opcoes.extend([("Voltar", "back"), ("Sair", "exit")])
    acoes = {}
    for numero, (rotulo, acao) in enumerate(opcoes, start=1):
        print(f"{numero} - {rotulo}")
        acoes[str(numero)] = acao

    action = acoes.get(ask("Resposta: "))
    if action == "exit":
        return False
    if action == "back":
        return True
    if action == "settings":
        return respostas("6", table, monitor, ask)
    if action is None:
        print("Opção inválida")
        return True

    try:
        arguments = []
        if action == "create":
            arguments = [ask("IP: "), int(ask("Porta: "))]
        elif action != "reload" and not action.endswith("_all"):
            arguments = [int(ask("ID do servidor: "))]
            if action == "set_port":
                arguments.append(int(ask("Nova porta: ")))
            elif action == "set_ip":
                arguments.append(ask("Novo IP: "))
        result = monitor.execute(action, *arguments)
        print(result)
        managenment_logs.info("Operação %s: %s", action, result)
    except (ValueError, OSError) as error:
        print("Operação recusada:", error)
        managenment_logs.warning("Operação recusada: %s", error)
    return True


def run_menu(table, monitor, should_stop):
    def ask(prompt):
        return read_line(prompt, should_stop)

    try:
        while not should_stop():
            header_padrao()
            if not respostas(ask("Resposta: "), table, monitor, ask):
                return
    except EOFError:
        return


if __name__ == "__main__":
    from run_system import main
    raise SystemExit(main(default_menu=True))
