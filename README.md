# Rota Inteligente: Otimizacao de Entregas com Algoritmos de IA

Projeto didatico para a empresa ficticia **Sabor Express**. A aplicacao monta um grafo de ruas a partir de CSVs, agrupa pedidos com K-Means, calcula caminhos minimos com A* e organiza as paradas com uma heuristica de vizinho mais proximo. O programa compara a estrategia com uma rota de referencia e salva um relatorio de texto.

## Problema e objetivos

Em horarios de pico, a escolha manual de rotas pode elevar distancias, custos de combustivel e atrasos. Esta simulacao mostra como representar ruas e intersecoes como grafo e aplicar algoritmos classicos para:

- calcular caminhos minimos entre o deposito e os pontos de entrega;
- agrupar pedidos espacialmente para distribuir zonas entre entregadores;
- comparar a distancia total de uma estrategia agrupada com uma ordem de entrega de referencia;
- tornar explicitas as premissas, metricas e limitacoes de uma prova de conceito.

## Requisitos

- Python 3.10 ou superior;
- nenhuma biblioteca externa (somente a biblioteca padrao do Python).

## Execucao

Na raiz do repositorio:

```bash
python rota_inteligente_delivery.py
```

O mapa e os pedidos de demonstracao vem dos CSVs em `data/`. O resultado e exibido no terminal e salvo em `outputs/demo.txt`. O diretorio `outputs/` e criado automaticamente.

Personalize o numero de entregadores e os locais de entrega (intersecoes de `A1` a `E5`; o deposito `C3` nao e uma entrega):

```bash
python rota_inteligente_delivery.py --clusters 2 --orders A1,B2,D4,E5
```

Defina outro caminho para o relatorio:

```bash
python rota_inteligente_delivery.py --output outputs/experimento_2.txt
```

Execute os testes automatizados:

```bash
python -m unittest discover -s tests -v
```

## Organizacao

```text
.
|-- data/
|   |-- nodes.csv       # intersecoes e coordenadas x,y
|   |-- roads.csv       # ruas, distancias e indicador de bloqueio
|   `-- orders.csv      # pedidos de demonstracao
|-- docs/
|   `-- roteiro_pitch.md
|-- outputs/
|   `-- demo.txt        # gerado ao executar o programa
|-- src/
|   |-- __init__.py
|   `-- route_optimizer.py
|-- tests/
|   `-- test_route_optimizer.py
`-- rota_inteligente_delivery.py  # ponto de entrada
```

## Grafo e dados

O mapa e uma grade sintetica 5x5. Cada intersecao e um vertice e cada rua aberta e uma aresta bidirecional ponderada pela distancia em quilometros. As ruas `B2-B3` e `D3-D4` estao marcadas como fechadas em `roads.csv`; o carregador ignora essas arestas. O deposito fica em `C3`.

```mermaid
flowchart TB
  subgraph Linha_A
    A1 --- A2 --- A3 --- A4 --- A5
  end
  subgraph Linha_B
    B1 --- B2
    B3 --- B4 --- B5
  end
  subgraph Linha_C
    C1 --- C2 --- C3 --- C4 --- C5
  end
  subgraph Linha_D
    D1 --- D2 --- D3
    D4 --- D5
  end
  subgraph Linha_E
    E1 --- E2 --- E3 --- E4 --- E5
  end
  A1 --- B1
  A2 --- B2
  A3 --- B3
  A4 --- B4
  A5 --- B5
  B1 --- C1
  B2 --- C2
  B3 --- C3
  B4 --- C4
  B5 --- C5
  C1 --- D1
  C2 --- D2
  C3 --- D3
  C4 --- D4
  C5 --- D5
  D1 --- E1
  D2 --- E2
  D3 --- E3
  D4 --- E4
  D5 --- E5
  classDef depot fill:#f9c74f,stroke:#333,stroke-width:3px
  class C3 depot
```

As conexoes entre `B2-B3` e `D3-D4` nao aparecem no diagrama porque estao fechadas. Os custos variam de 1,0 a 1,3 km; sao dados sinteticos para exercitar pesos e caminhos alternativos, nao distancias reais.

## Algoritmos e decisoes

### A* — caminho minimo entre duas intersecoes

O A* usa `f(n) = g(n) + h(n)`, onde `g(n)` e a distancia percorrida e `h(n)` e a distancia Manhattan ate o destino. Como cada passo ortogonal da grade custa pelo menos 1 km, a heuristica e admissivel e consistente; A* encontra um caminho de distancia minima. O codigo tambem conta vertices expandidos.

A* resolve cada trecho entre duas paradas. Para ordenar varias entregas, o problema e uma variante do caixeiro-viajante; a aplicacao usa vizinho mais proximo como heuristica, nao como garantia de otimo global.

### K-Means — agrupamento dos pedidos

O K-Means agrupa as coordenadas dos pedidos em `k` zonas. A inicializacao deterministica seleciona pontos distantes entre si; os centroides seguintes sao medias das coordenadas. Um reparo simples evita grupos vazios. As zonas agrupam por proximidade euclidiana, que pode diferir da distancia real na rede viaria.

### Por que nao BFS ou DFS?

BFS encontra o caminho com menos arestas apenas quando todas as arestas tem o mesmo custo. DFS nao garante caminho minimo. Como as ruas tem pesos diferentes e o objetivo e minimizar distancia, A* e mais adequado. BFS/DFS poderiam ser comparados em outra instancia sem pesos ou para verificar conectividade.

### Comparacao e metricas

A referencia divide os pedidos, na ordem recebida, em lotes equilibrados para o mesmo numero de entregadores e mantem essa ordem de visita. A estrategia candidata aplica K-Means, ordena cada zona pelo vizinho mais proximo e usa A* para os trechos. Todas as rotas iniciam e terminam em `C3`.

O relatorio compara distancia total (km), diferenca percentual e vertices expandidos em A*. Diferenca positiva significa que a estrategia candidata percorreu menos distancia; diferenca negativa significa que a referencia foi melhor nesta instancia. O resultado e calculado ao rodar o codigo e fica registrado em `outputs/demo.txt`.

## Analise, complexidade e limitacoes

- A* com fila de prioridade tem custo tipico `O((V + E) log V)`; no pior caso, pode explorar grande parte do grafo.
- K-Means executa ate `I = 100` iteracoes e custa aproximadamente `O(I * k * n)` para `n` pedidos e `k` grupos.
- A heuristica de vizinho mais proximo pode ser subotima; nao garante a menor rota global de multiplas paradas.
- O agrupamento usa distancia euclidiana entre coordenadas, nao tempos de viagem na rede.
- Distancia e apenas um indicador substituto de combustivel e tempo. Nao existem dados reais de transito, velocidade, janelas de entrega, capacidade, sentido unico, custo por veiculo nem variacao de demanda.
- O mapa pequeno e artificial; os resultados nao devem ser interpretados como promessa de economia operacional.

Para avaliacao quantitativa, rode varios conjuntos de pedidos e registre distancia, tempo estimado, atrasos, entregas por hora e combustivel. Uma evolucao possivel e comparar a heuristica com 2-opt ou um solver MILP em instancias pequenas, e validar os resultados com dados historicos.

## Pesquisa e extensoes conceituais

- **UPS ORION** (On-Road Integrated Optimization and Navigation): o enunciado cita a combinacao de heuristicas e dados de trafego. Aqui, A* demonstra busca heuristica em grafo, mas nao usa trafego em tempo real nem reproduz os resultados operacionais citados.
- **Clustering e MILP**: K-Means esta implementado para zonas. DBSCAN pode ser util quando os pedidos tem densidades diferentes; MILP pode modelar atribuicao e roteamento com restricoes em casos pequenos.
- **IA para roteamento dinamico**: IoT e atualizacoes de transito poderiam fornecer estados dinamicos. Aprendizado por reforco poderia aprender politicas de decisao com recompensas de tempo/custo, e redes Bayesianas poderiam representar incerteza (por exemplo, probabilidade de atraso condicionada ao horario e clima). Nao estao implementados nesta prova de conceito.
- **Kardinal / entrega de produtos frescos**: planejamento continuo e analise de territorio sao motivacoes para uma futura extensao com replanejamento quando novos pedidos ou bloqueios surgirem.

O enunciado informa os nomes dessas fontes, mas alguns enderecos estao concatenados/incompletos. Confirme os URLs e os dados citados (como valores de economia) na bibliografia original antes de entregar uma versao academica final.

## Roteiro de demonstracao

O roteiro para um pitch de ate quatro minutos esta em [`docs/roteiro_pitch.md`](docs/roteiro_pitch.md). Para demonstrar o sistema, execute o comando principal e mostre `outputs/demo.txt`.
