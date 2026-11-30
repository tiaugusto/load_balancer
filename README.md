# Load Balancer TCP

Python 3.10 ou superior, usando a biblioteca padrão.

## Rodar no DInf

Abra duas sessões SSH na mesma máquina. Se o menu estiver aberto, saia com
`7`. Na primeira sessão, atualize o repositório e inicie o sistema com uma
cópia temporária do cadastro.

```sh
cd ~/load_balancer
git switch main
git pull --ff-only origin main

cadastro="$(mktemp -d)/servidores.json"
cp servers/tabela_servidores.json "$cadastro"
printf '%s\n' "$cadastro"
python3 menu.py --policy round-robin --servers-file "$cadastro"
```

A opção `1` lista os servidores `0`, `1` e `2`. Os três devem estar `UP`
e com `ENABLE=YES`. Na segunda sessão, rode seis clientes por 15 segundos.

```sh
cd ~/load_balancer
python3 clients.py -M 6 -K 15
```

Enquanto rodam, escolha `1` para ver dois clientes por servidor. Ao final,
o gerador mostra seis sucessos e a tabela volta a zero. Guarde o caminho
impresso se for testar a recarga do JSON. A opção `7` encerra o menu.

## Demonstrar e testar

Com o menu encerrado, rode as duas políticas e a suíte.

```sh
python3 demo.py --policy round-robin
python3 demo.py --policy least-connections
python3 -m unittest discover -s testes -q
```

As demonstrações retornam `"success": true` com cinco cenários cada, e a
suíte roda 19 testes. No cenário do relatório, o Round-Robin escolhe o
servidor `0` para a quarta conexão, e o Least Connections escolhe o `2`.

O [passo a passo manual](docs/testes-manuais.md) mostra como ver essas escolhas
no terminal, derrubar servidores, recarregar o cadastro (`6 → 3`) e testar
o limite de reinícios.
