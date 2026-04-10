# Open B3 - Plataforma de Investimentos

Uma plataforma web **rápida e minimalista**, construída em **Python e com poucas libs** (apenas o essencial, como Flask e Pandas), focada em alta performance e simplicidade. 

Nesta plataforma você pode importar os dados oficiais da bolsa para **listar seus investimentos**, **calcular o preço médio automaticamente**, visualizar **gráficos de alocação**, realizar **análises de patrimônio e rentabilidade** e, como recurso principal, **exportar os relatórios detalhados diretamente para a declaração do Imposto de Renda (IR)**.

Para pegar o histórico de cotações da b3, utilizei o [cotações históricas](https://www.b3.com.br/pt_br/market-data-e-indices/servicos-de-dados/market-data/historico/mercado-a-vista/cotacoes-historicas/)

## Como Funciona (Passo a Passo de Exportação)

Para popular seu dashboard, você precisa apenas do arquivo de negociações emitido pela B3. Siga estes 4 passos:

1. Acesse o [Portal do Investidor da B3](https://login.b3.com.br/) e faça seu login.
2. No menu principal, navegue até a aba **Extrato** e selecione **Negociação**.
3. Filtre o período que deseja analisar e clique no botão **Baixar Extrato**.
4. Na janela que abrir, selecione a opção com o ícone vermelho: **"Arquivo em Excel para ser importado em planilhas"**.

> **Imagens de Referência do Processo:**
> 
> ![Demonstração da Plataforma](docs/site-example-gif.gif)
> ![Dashboard Open B3](docs/site-example.png)
> ![Planilha Gerada para Imposto de Renda](docs/ir-xlsx.png)
> ![Tela de Negociação B3](docs/b3-tela-negociacao.png)
> ![Baixando o Extrato em Excel](docs/b3-modal-exportar.png)

Com o arquivo `.xlsx` gerado, basta arrastar e soltar na interface do Open B3! A plataforma montará seu resumo patrimonial instantaneamente e disponibilizará o botão para exportar a planilha final detalhada para sua declaração de Imposto de Renda.

---

## Declaração de Imposto de Renda (Relatório Excel)

O cálculo de Imposto de Renda (IR) é um dos recursos originais mais fortes do projeto. Ao clicar no botão **Exportar XLSX (Imposto de Renda)** na interface, os dados extraídos geram abas prontas para sua declaração:

- **Cálculo de Preço Médio e Custo:** Consolida todas as suas múltiplas entradas de compra/venda, controlando as parcelas residuais pelo valor do preço médio exato.
- **Posição em 31/12:** Gera planilhas listando exatamente quanto você tinha no encerramento de cada ano, algo essencial para o preenchimento da aba de "Bens e Direitos".
- **Lucro/Prejuízo de Vendas (Mensal e Anual):** Informa de forma detalhada as operações onde ocorreu lucro e prejuízo líquido apurado nas baixas de ativos, útil para o preenchimento da aba "Renda Variável".

---

## Estrutura do Projeto

Abaixo a estrutura raiz do repositório de forma simplificada:

```text
open-b3/
├── docs/              # Imagens e materiais de documentação
├── services/          # Lógica de processamento e extração de dados
├── static/            # Arquivos estáticos da interface web (CSS/JS)
├── templates/         # Estruturas HTML renderizadas pelo Flask
├── uploads/           # Repositório temporário para uploads em processamento
├── app.py             # Ponto inicial do servidor Flask
├── docker-compose.yml # Regras de orquestração de containers
├── Dockerfile         # Receita da imagem do sistema
├── generate_fake.py   # Criação de dados fictícios para testes locais
├── requirements.txt   # Bibliotecas e pacotes Python necessários
└── run.sh             # Comando facilitador para ações com Docker
```

---

## Como rodar em 3 comandos

O uso de Docker torna tudo padronizado. Execute na raiz do projeto:

```bash
chmod +x run.sh
./run.sh --build
```

Acesse no seu navegador: `http://172.19.0.2:5000/`

---

## Próximas Etapas (Roadmap)

O projeto ainda está recebendo novas implementações. A lista de recursos a serem concluídos em breve inclui:

- [ ] **Tratamento de Desdobramentos e Grupamentos:** Ajustar automaticamente as quantidades e os preços médios quando ocorrerem splits ou inplits nas companhias.
- [ ] **Buscador de Dados da B3 ao Vivo:** Puxar informações e indicadores extras diretamente da internet (cotação do momento, setores, gráficos de variação).
- [ ] **Controle de Proventos:** Integrar e exibir os dividendos e JSCP a partir das informações consolidadas da bolsa.
- [ ] **Testes**: - Bateria de testes para open source
- [ ] **Versionamento**: Controle de versionamento, por enquanto, é apenas eu contribuindo e estou jogando na master, no futuro, fazer um sistema de versões

---

##  Como Contribuir

Sendo um projeto com o código totalmente aberto (**Open Source**), contribuições da comunidade são sempre muito bem-vindas! Seja com novas ideias, ajustes visuais ou lógicas no backend. Para contribuir:

1. Faça um **Fork** deste repositório
2. Crie uma branch com a sua novidade (`git checkout -b feature/minha-melhoria`)
3. Adicione suas alterações à staging e faça um commit (`git commit -m 'Adiciona funcionalidade X'`)
4. Envie o código para o seu repositório (`git push origin feature/minha-melhoria`)
5. Abra um novo **Pull Request (PR)**!

*O processo de aceitação se resume a uma análise inicial que estou fazendo pessoalmente (revisando logicamente os PRs abertos).* Sinta-se à vontade para criar uma *Issue* em caso de sugestões de recursos ou problemas encontrados!

---

##  Licença

Este projeto está licenciado sob a **Licença MIT**. Sinta-se livre para usar, modificar e distribuir o código conforme necessário. Para mais detalhes, consulte o arquivo [LICENSE](LICENSE) do repositório.

