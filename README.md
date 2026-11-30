# Load Balancer TCP

Python 3.10 ou superior, usando a biblioteca padrão.

## Executar

Se recebeu o pacote, extraia com `tar -xzf load_balancer.tgz` e entre na
pasta `load_balancer`.

No primeiro terminal, abra o menu.

```sh
python3 menu.py --policy round-robin
```

Para usar Least Connections no menu, troque `round-robin` por
`least-connections`.

No segundo terminal, na mesma máquina e na mesma pasta, rode os clientes.

```sh
python3 clients.py -M 6 -K 15
```

`-M` é a quantidade de clientes e `-K` é a duração em segundos.
A opção `1` do menu mostra os servidores e os contadores de conexões.
A opção `7` encerra o sistema.

Os servidores são cadastrados em `servers/tabela_servidores.json`. Para
recarregar o arquivo pelo menu, escolha `6` e depois `3`.

## Demonstrar

Encerre o menu e rode uma demonstração para cada política.

```sh
python3 demo.py --policy round-robin
python3 demo.py --policy least-connections
```

O `demo.py` sobe o sistema, verifica a distribuição e a recuperação após
falhas e encerra os processos. Cada execução testa cinco cenários e mostra
`"success": true` quando todos passam.

## Rodar os testes

```sh
python3 -m unittest discover -s testes -q
```

A suíte executa 19 testes. O resultado esperado é `OK`.
