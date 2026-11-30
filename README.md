# Load Balancer TCP

Python 3.10 ou superior, usando a biblioteca padrão.

## Executar

Se recebeu o pacote, extraia com `tar -xzf load_balancer.tgz` e entre na
pasta `load_balancer`.

No primeiro terminal, abra o menu com o cadastro padrão.

```sh
python3 menu.py --policy round-robin
```

Para usar Least Connections no menu, troque `round-robin` por
`least-connections`.

Use outro terminal, na mesma máquina e na mesma pasta, para rodar seis
clientes por 15 segundos.

```sh
python3 clients.py -M 6 -K 15
```

A opção `1` do menu lista os servidores `0`, `1` e `2`. Durante a carga,
o Round-Robin distribui dois clientes por servidor. Ao final, confira
`"successful": 6`, `"failed": 0` e zero conexões na tabela. Saia com `7`.

## Demonstração e testes

Encerre o menu antes de rodar as demonstrações e a suíte de testes.

```sh
python3 demo.py --policy round-robin
python3 demo.py --policy least-connections
python3 -m unittest discover -s testes -q
```

O `demo.py` sobe e encerra o sistema sozinho. Ele testa a distribuição, a
carga com durações diferentes, a queda de um servidor e a de todos. No
exemplo do relatório, três clientes ocupam os três servidores e o terceiro
cliente fecha a conexão. O próximo vai para o servidor `0` no Round-Robin
e para o `2` no Least Connections. Confira `"success": true` nas duas
demonstrações e os 19 testes passando. A suíte cobre também a recarga do
cadastro e o limite de reinícios.

## Ver uma recuperação pelo menu

Com o menu rodando, copie o PID atual de um servidor criado pelo monitor.
Em outro terminal, rode `kill -TERM PID_DO_SERVIDOR`, trocando
`PID_DO_SERVIDOR` pelo número mostrado. O monitor registra `DOWN`, espera
pelo menos 15 segundos e volta a marcar `UP` após reiniciar o servidor.

## Testar mudanças no cadastro

Para adicionar ou editar servidores durante o teste, encerre o menu e abra
uma cópia do JSON.

```sh
cp servers/tabela_servidores.json servidores-teste.json
python3 menu.py --policy round-robin --servers-file servidores-teste.json
```

Cada item da lista `servers` no JSON cadastra um servidor. O menu salva as
mudanças nessa cópia. Se editar o JSON fora do menu, use `6` (Configurações)
e depois `3` (Recarregar tabela do JSON).
