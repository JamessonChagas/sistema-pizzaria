# Sistema de Pizzaria — versão mínima vendável

Sistema para pizzaria/restaurante feito para substituir o sGourmet (Delphi + Firebird) da
**Telepizza** (Av. Osório de Paiva, 5868 - Granja Portugal, Fortaleza-CE).
Já vem carregado com o **cardápio real da Telepizza**, extraído do Anota AI em 21/12/2026:
50 pizzas com preços por tamanho (P/M/G), 7 bordas recheadas, sanduíches de pão árabe e
pão bola/brioche, bebidas e vitaminas.

## Como rodar

### Jeito recomendado para o cliente: executável de um clique (Windows)

O cliente final **não precisa de Python nem de abrir navegador e digitar endereço**:
ele clica duas vezes em **`SistemaPizzaria.exe`** e o sistema abre numa **janela própria
de aplicativo** (sem barra de endereço). Fechou a janela, o sistema encerra limpo.
Por dentro é o mesmo sistema, então cardápio, pedidos, caixa, impressão de comanda e
banco de dados funcionam igual — e o celular/outro PC da rede continua acessando pelo
IP do computador (ver abaixo).

**Como gerar o .exe (uma vez, no seu PC Windows, que já tem Python):**

1. Na pasta do sistema, clique duas vezes em **`gerar-executavel.bat`**.
   - Se o arquivo chegou como `gerar-executavel.txt`, renomeie para
     `gerar-executavel.bat` antes (o Windows não deixa enviar .bat direto).
2. Ele instala o PyInstaller sozinho (só na primeira vez, precisa de internet) e gera
   o executável. Leva alguns minutos.
3. No fim, o executável está em **`dist\SistemaPizzaria.exe`**, já com o ícone da pizza.

**Como entregar para a Telepizza:**

- Copie a **pasta `dist` inteira** para o computador da loja (pen drive ou nuvem):
  o `SistemaPizzaria.exe` e o `dados.db` **ao lado dele**. Se não houver `dados.db`
  ao lado, o programa cria um novo na primeira abertura, já com o cardápio carregado.
- Opcional: crie um atalho do .exe na área de trabalho (botão direito no .exe →
  Enviar para → Área de trabalho).
- O banco de dados é o arquivo `dados.db` ao lado do .exe; os backups ficam na pasta
  `backup\` ao lado também. Para trocar de computador, copie a pasta inteira.
- **Backup continua igual:** tela Configurações → baixar/salvar backup, e guarde uma
  cópia fora do computador da loja.

> ⚠️ **Aviso do Windows (SmartScreen):** na primeira abertura pode aparecer
> "O Windows protegeu o seu PC". Isso acontece porque o programa não tem assinatura
> digital paga — não é vírus. Clique em **"Mais informações" → "Executar assim mesmo"**.
> Alguns antivírus também podem estranhar na primeira vez; libere o
> `SistemaPizzaria.exe` se pedirem. Avise a Telepizza disso antes, para não assustar.

> A janela do aplicativo usa o Microsoft Edge (que já vem no Windows) em modo
> aplicativo, com perfil próprio — não mistura com a navegação pessoal de ninguém.
> Se o Edge/Chrome não existir no computador, o sistema abre no navegador padrão.

### Jeito pelo código (desenvolvimento/demonstração)

Pré-requisito: **Python 3** instalado (grátis, em python.org). Nenhuma outra dependência —
o sistema usa só a biblioteca padrão do Python e o banco SQLite embutido.

- **Janela própria, igual ao .exe:** clique duas vezes em `abrir-sistema.bat`
  (se chegou como `.txt`, renomeie para `.bat`).
- **Modo servidor no navegador:** clique duas vezes em `iniciar.bat`
  (ou rode `python servidor.py` na pasta) e abra **http://localhost:8765**.
- **Linux/Mac:** `./iniciar.sh` (ou `python3 servidor.py`).

Para usar do celular ou de outro computador na mesma rede Wi-Fi da loja, abra
`http://IP-DO-COMPUTADOR:8765` (ex.: `http://192.168.0.10:8765`). O computador que roda o
sistema precisa ficar ligado durante o expediente. Isso vale também com o .exe aberto.

Para parar: feche a janela do aplicativo (ou a janela do servidor / `Ctrl+C` nela).

## O que o sistema faz

- **Pedidos:** delivery (cliente, telefone, endereço, bairro, referência, taxa de entrega),
  balcão e mesa. Status: recebido → preparando → saiu para entrega → entregue (ou cancelado).
  Busca automática do cliente pelo telefone e salva cliente novo sozinho.
- **Pizzas:** tamanhos Pequena/Média/Grande com preço por tamanho, **metade-metade**
  (preço pelo maior sabor ou pela média — configurável), **borda recheada** e observação
  por item (ex.: "sem cebola").
- **Caixa:** dinheiro, Pix, cartão de crédito/débito, troco a devolver, resumo do dia por
  forma de pagamento e fechamento de caixa registrado.
- **Impressão:** comanda da cozinha e recibo do cliente em layout de impressora térmica
  **80mm**, pela impressão do navegador. Na janela de impressão, escolha a impressora
  térmica e, se possível, desative cabeçalho/rodapé do navegador.
- **Cardápio:** cadastrar, editar e desativar itens, categorias e bordas, direto na tela
  "Cardápio", sem mexer em código.
- **Relatórios:** vendas por dia e por período, ticket médio, por forma de pagamento,
  por tipo de pedido e itens mais vendidos.
- **Banco de dados:** arquivo `dados.db` (SQLite) na pasta do sistema. Tudo fica salvo
  mesmo fechando o servidor ou desligando o computador.

## Como trocar/ajustar o cardápio

Pela tela **Cardápio** do sistema: botão "+ Novo item", "Editar" em cada item (preços por
tamanho para pizza, preço único para os demais), "Desativar" para tirar do cardápio sem
apagar o histórico. Categorias e bordas também são editáveis na mesma tela.

> ⚠️ **Confira com a Telepizza:** no Anota AI, alguns sabores estão com a pizza **Pequena
> mais cara que a Média** (ex.: 10 - Calamista P R$ 32 / M R$ 30; vários sabores na faixa
> R$ 34/32/39 e R$ 35/33/41). Mantivemos os preços exatamente como estavam no site —
> provavelmente é erro de cadastro deles. Corrija na tela Cardápio depois de confirmar.
> As descrições/ingredientes foram preenchidas com o padrão de cada sabor e também devem
> ser conferidas.

## Backup

Na tela **Configurações**: "Baixar backup agora" baixa uma cópia completa do banco
(`backup-AAAA-MM-DD-HHMMSS.db`); "Salvar backup na pasta do sistema" grava na pasta
`backup/`. Faça backup todo dia (ou pelo menos toda semana) e guarde uma cópia fora do
computador da loja (pen drive ou nuvem).

Para **restaurar**: pare o servidor, substitua o arquivo `dados.db` pelo arquivo de
backup renomeado para `dados.db` e inicie de novo.

## Estrutura da pasta

```
sistema-pizzaria/
├── abrir_sistema.py       # abre o sistema na janela própria (entrada do .exe)
├── servidor.py            # backend + API (Python puro, sem dependências)
├── public/index.html      # interface (pt-BR, responsiva)
├── dados.db               # banco de dados SQLite (criado na 1ª execução, com o cardápio)
├── backup/                # backups salvos pelo sistema
├── gerar-executavel.bat   # gera dist/SistemaPizzaria.exe no Windows (um clique)
├── requirements-build.txt # dependência só de build (PyInstaller)
├── icone.ico / icone.png  # ícone do executável (gerar_icone.py redesenha)
├── abrir-sistema.bat      # janela própria pelo código, sem gerar .exe
├── iniciar.bat            # modo servidor no navegador (localhost:8765)
├── iniciar.sh             # atalho para Linux/Mac
└── README.md
```

Na entrega para o cliente vai só a pasta `dist/` gerada: `SistemaPizzaria.exe` +
`dados.db` ao lado (+ pasta `backup/` criada sozinha).

## O que falta para vender (próximos passos)

1. **Login/senha** por usuário (atendente, caixa, dono) — hoje quem abre o endereço usa tudo.
2. **Hospedagem na nuvem** (opcional): rodar fora da loja permite acesso de qualquer lugar
   e backup automático, mas tem custo mensal pequeno e exige internet estável na loja.
   Rodando local, como está, o custo é zero.
3. **Fiscal:** emissão de NFC-e/NF-e não está incluída. Se a pizzaria emite nota, é preciso
   integrar com um emissor e o certificado digital dela.
4. **Cardápio digital / pedidos online** (link para o cliente pedir sozinho, estilo Anota AI)
   e integração com WhatsApp/iFood — fase 2, depois que a operação interna estiver rodando.
5. **Controle de entregadores** (quem saiu com qual pedido, acerto de taxas) e
   **estoque** de ingredientes — fase 2.
6. **Impressão automática** sem abrir a janela do navegador (requer um programinha local
   de impressão ou impressora de rede configurada).
7. Conferir os preços Pequena > Média e os ingredientes com a Telepizza (ver aviso acima),
   e definir a **taxa de entrega** padrão em Configurações (no Anota AI ela não aparecia;
   hoje está R$ 0 e pode ser ajustada por pedido).
