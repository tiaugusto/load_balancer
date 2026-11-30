# Load Balancer TCP

O projeto usa Python 3.10 ou superior e a biblioteca padrão.

## Roteiro da apresentação no DInf

Use duas sessões SSH na mesma máquina. Deixe o menu na sessão **A** e rode
os clientes na sessão **B**. Abra uma sessão **C** para simular as quedas
enquanto os clientes continuam conectados. Nas sequências como `6 → 3`,
digite um número por vez e aperte Enter.

### 1. Subir o sistema

Na sessão A, encerre o menu com `7` se ele estiver aberto. Atualize o
repositório e crie uma cópia temporária do cadastro para os testes do menu.

```sh
cd ~/load_balancer
git switch main
git pull --ff-only origin main
python3 --version

cadastro="$(mktemp -d)/servidores.json"
cp servers/tabela_servidores.json "$cadastro"
printf '%s\n' "$cadastro"
python3 menu.py --policy round-robin --servers-file "$cadastro"
```

Guarde o caminho impresso do cadastro. No menu, escolha `1` para listar os
servidores. Devem aparecer os IDs **0, 1 e 2**, todos `UP` e habilitados
(`ENABLE=YES`), com zero conexões. A opção `5` mostra a equipe.

### 2. Mostrar os clientes concorrentes

Na sessão B, rode seis clientes por 15 segundos.

```sh
cd ~/load_balancer
python3 clients.py -M 6 -K 15
```

Enquanto a carga roda, escolha `1` na sessão A. Com os seis clientes
conectados, o Round-Robin distribui dois por servidor. Ao final, o gerador
mostra seis sucessos e zero falhas, e a tabela volta a zero conexões.

Para testar clientes com durações de 3 a 8 segundos, rode
`python3 clients.py -M 6 -K 3 --duration-step 1`.

### 3. Comparar Round-Robin e Least Connections

Na sessão A, saia com `7` e reinicie com o comando
`python3 menu.py --policy round-robin --servers-file "$cadastro"`.
Isso coloca o Round-Robin no início da lista.

Na sessão B, abra um cliente interativo que mostre o ID de quem respondeu.

```sh
python3 -i -c '
import socket

def enviar(conexao):
    cliente, leitura = conexao
    cliente.sendall(b"teste\n")
    print(leitura.readline().decode().strip() or "Conexão fechada")

def ligar():
    cliente = socket.create_connection(("localhost", 8000), timeout=5)
    conexao = cliente, cliente.makefile("rb")
    enviar(conexao)
    return conexao

def fechar(conexao):
    cliente, leitura = conexao
    leitura.close()
    cliente.close()
'
```

1. No prompt `>>>`, digite `a = ligar()`, `b = ligar()` e `c = ligar()`.
   As respostas mostram `OK server=0`, `OK server=1` e `OK server=2`.
2. Digite `fechar(c)`. Use a opção `1` do menu para conferir que o servidor
   `2` ficou livre e os outros dois continuam com uma conexão cada.
3. Digite `d = ligar()`. O **Round-Robin volta ao servidor 0** pela ordem
   circular. Feche as conexões com `fechar(a); fechar(b); fechar(d)`.
4. Na sessão A, saia com `7` e inicie a outra política.

   ```sh
   python3 menu.py --policy least-connections --servers-file "$cadastro"
   ```

   Repita os passos anteriores na sessão B. Desta vez, o **Least Connections
   escolhe o servidor 2** porque ele ficou livre. Feche as conexões ao final.
   Esse é o cenário comparado no relatório.

### 4. Mostrar a queda e a recuperação

**Queda de um servidor.** Com a tabela zerada, digite `a = ligar()` e
`b = ligar()` na sessão B. O Least Connections escolhe `0` e `1`.
Na sessão A, pegue o PID atual do **servidor 0** na linha de criação do processo.
Na sessão C, rode `kill -TERM` seguido desse PID.

1. Espere o monitor mostrar `Servidor 0: DOWN`.
2. Digite `enviar(b)` na sessão B. A conexão com o servidor `1` deve continuar
   respondendo. Ainda com o `0` em `DOWN`, digite `c = ligar()` e confira
   que a resposta vem de outro servidor.
3. O monitor espera pelo menos 15 segundos após detectar a queda e tenta
   reiniciar o servidor. Confira o `UP` e o novo PID. Em seguida, dê
   `fechar(a); fechar(b); fechar(c)`.

**Queda de todos.** Com os clientes fechados, use `kill -TERM` na sessão C com
os três PIDs atuais dos servidores criados pelo menu. Assim que aparecerem todos
em `DOWN`, rode na sessão C:

```sh
cd ~/load_balancer
python3 clients.py -M 1 -K 2
```

Enquanto todos estiverem em `DOWN`, a conexão falha (`failed` igual a 1).
Quando voltarem a `UP`, repita o comando e confira um sucesso.

## Cadastro pelo menu e recarga do JSON

Faça estes testes com a cópia criada no início. Cada ação volta ao menu
principal.

| Teste | Como fazer | Resultado esperado |
| --- | --- | --- |
| Parar com um cliente ativo | Com a tabela zerada, abra `a = ligar()` na sessão B. Use `3 → 2` e informe o ID retornado pelo cliente. | O menu recusa a parada. `enviar(a)` ainda recebe resposta. |
| Desabilitar | Com `a` aberto, use `2 → 2` e informe o mesmo ID. Rode `enviar(a)` e `b = ligar()`. | O servidor fica `UP` com `ENABLE=NO`. A conexão `a` continua e `b` vai para outro servidor. |
| Recarregar o cadastro | Na sessão C, abra o JSON temporário com `nano` e volte `_enable` do servidor de `a` para `YES`. No menu, use `6 → 3`. | Aparece `Cadastro recarregado`. `enviar(a)` ainda responde. Feche `a` e `b`. |
| Adicionar e iniciar | Em `4 → 1`, use o mesmo IP local dos demais e uma porta livre. Inicie o novo servidor com `3 → 1 → 3` e habilite com `2 → 1 → 3`. | O servidor `3` passa de `DOWN/NO` para `UP/YES` e entra na distribuição. |
| Alterar e remover | Com zero conexões, pare o `3` em `3 → 2 → 3`. Com ele parado, altere a porta em `6 → 1` ou o IP local em `6 → 2`. Remova com `4 → 2 → 3`. | O menu aceita editar o servidor parado e o retira da lista quando removido. |

Para escolher uma porta livre ao adicionar ou editar um servidor:

```sh
python3 -c 'import socket; s = socket.socket(); s.bind(("localhost", 0)); print(s.getsockname()[1]); s.close()'
```

## Limite de reinícios

Para esse teste, feche os clientes e saia com `7`. Na sessão A, reinicie
com uma espera menor, pare o servidor `2` pelo menu (`3 → 2 → 2`) e deixe
o monitor rodando.

```sh
python3 menu.py --policy round-robin --servers-file "$cadastro" --restart-delay 2
```

Na sessão C, ocupe temporariamente a porta do servidor `2` do seu cadastro
de teste. Cole o caminho que a sessão A imprimiu no início.

```sh
python3 -c '
import json, socket
from pathlib import Path

path = Path(input("Caminho do JSON de teste: "))
servidor = next(s for s in json.loads(path.read_text())["servers"] if s["id"] == 2)
with socket.socket() as teste:
    teste.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    teste.bind((servidor["ip"], servidor["port"]))
    teste.listen()
    input("Porta ocupada. Aperte Enter para liberar. ")
'
```

Habilite o `2` em `2 → 1 → 2`. O monitor registra três tentativas seguidas
(`1/3`, `2/3` e `3/3`) e o servidor fica `DOWN`. Libere a porta apertando
Enter na sessão C. O servidor continua `DOWN` até você iniciá-lo pelo menu com
`3 → 1 → 2`. Quando volta a responder, o monitor zera o contador de tentativas.

## Encerrar e conferir

Saia do cliente interativo com `exit()` e do menu com `7`. O sistema registra
o encerramento com zero conexões. Os logs ficam em `logs/`.

Com o menu encerrado, você também pode rodar a suíte e as duas demonstrações.

```sh
python3 -m unittest discover -s testes -q
python3 demo.py --policy round-robin
python3 demo.py --policy least-connections
```

O esperado é **19 testes passando** e `"success": true` nas duas demonstrações,
com cinco cenários por política.
