# Load Balancer TCP

Python 3.10 ou superior, usando a biblioteca padrão.

## Executar

Extraia o pacote e entre na pasta do projeto.

```sh
tar -xzf load_balancer.tgz
cd load_balancer
```

No primeiro terminal, inicie o menu com uma cópia do cadastro.

```sh
cadastro="$(mktemp -d)/servidores.json"
cp servers/tabela_servidores.json "$cadastro"
printf '%s\n' "$cadastro"
python3 menu.py --policy round-robin --servers-file "$cadastro"
```

A opção `1` deve listar os servidores `0`, `1` e `2` em `UP` e habilitados.
No segundo terminal, na mesma máquina e dentro da pasta do projeto, rode:

```sh
python3 clients.py -M 6 -K 15
```

O cadastro define a quantidade de servidores. `-M` define quantos clientes
rodam e `-K` por quantos segundos. Durante a carga, a opção `1` do menu
mostra dois clientes por servidor. Ao final, o gerador mostra seis sucessos
e a tabela volta a zero. A opção `7` encerra o menu.
Use `--duration-step 1` junto ao comando dos clientes para variar as durações.

## Demonstração e testes

Com o menu encerrado, rode as duas políticas e a suíte.

```sh
python3 demo.py --policy round-robin
python3 demo.py --policy least-connections
python3 -m unittest discover -s testes -q
```

São cinco cenários por política, incluindo conexões simultâneas, queda e
recuperação de um servidor e queda de todos. As demonstrações retornam
`"success": true` e a suíte deve passar nos 19 testes.

<details>
<summary>Passos para demonstrar manualmente</summary>

**Políticas.** Reinicie o menu na primeira sessão para começar com a tabela
vazia. Na segunda, use este cliente interativo para ver qual servidor respondeu.

```sh
python3 -i -c '
import socket

def enviar(cliente):
    cliente.sendall(b"teste\n")
    with cliente.makefile("rb") as resposta:
        print(resposta.readline().decode().strip())

def ligar():
    cliente = socket.create_connection(("localhost", 8000), timeout=5)
    enviar(cliente)
    return cliente
'
```

1. Digite `a, b, c = ligar(), ligar(), ligar()`. Os servidores devem ser `0`, `1` e `2`.
2. Digite `c.close()` e espere a opção `1` do menu mostrar zero conexões no `2`.
   Ao rodar `d = ligar()`, o Round-Robin escolhe `0`.
3. Feche `a`, `b` e `d`, saia do menu com `7` e reinicie com
   `python3 menu.py --policy least-connections --servers-file "$cadastro"`.
   Repita os passos. A quarta conexão deve ir para o `2`, que ficou livre.

**Falhas.** Feche as conexões da comparação. Abra `a = ligar()` e `b = ligar()` para
manter clientes nos servidores `0` e `1`. Em um terceiro terminal, use
`kill -TERM` com o PID atual do processo do servidor `0` mostrado no menu.
Ao aparecer `DOWN`, confira que `enviar(b)` ainda responde e que novas conexões
vão para os outros. Após a espera de 15 segundos, o servidor volta a `UP`
com outro PID. Feche os clientes e repita o teste com os três PIDs atuais.
Rode `python3 clients.py -M 1 -K 2` enquanto todos estiverem `DOWN` e depois
que voltarem a `UP`. A primeira carga falha e a segunda recebe resposta.

**Menu e JSON.** Digite um número por vez nas sequências da tabela. Use a cópia
do cadastro cujo caminho foi impresso ao iniciar.

| Teste | Passos e resultado |
| --- | --- |
| Desabilitar e recarregar | Com uma conexão aberta, use `2 → 2` e informe o ID que a atende. Ela segue respondendo, e a próxima vai para outro servidor. Edite `_enable` para `YES` no JSON de teste e use `6 → 3` para aplicar. |
| Adicionar e remover | Use `4 → 1` com o mesmo IP local dos demais e uma porta livre. Inicie e habilite o novo servidor pelas opções `3 → 1` e `2 → 1`. Sem clientes ativos, pare com `3 → 2` e remova com `4 → 2`. |
| Limite de reinícios | Rode `python3 -m unittest discover -s testes -p 'test_monitor.py' -v`. Um dos testes ocupa a porta de um servidor e confirma que o monitor para de tentar após o limite de falhas seguidas. |

Saia do cliente interativo com `exit()` e do menu com `7`. O encerramento
deve registrar zero conexões. Os logs ficam em `logs/`.

</details>
