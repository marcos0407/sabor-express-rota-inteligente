# Roteiro do pitch (ate 4 minutos)

## 0:00–0:35 | Problema

"A Sabor Express define rotas manualmente. Nos horarios de pico, isso pode aumentar a distancia percorrida e atrasar pedidos. O objetivo deste projeto e demonstrar como algoritmos classicos podem apoiar a decisao sem afirmar que uma simulacao pequena substitui um sistema de mapas real."

## 0:35–1:15 | Modelo

"Representei a cidade como uma grade de 25 intersecoes. As intersecoes sao vertices e as ruas sao arestas ponderadas por distancia. Os arquivos `data/nodes.csv`, `data/roads.csv` e `data/orders.csv` separam o mapa e os pedidos do codigo. Duas ruas estao bloqueadas para representar restricoes urbanas; o deposito e `C3`."

## 1:15–2:15 | Algoritmos

"Primeiro, K-Means agrupa as entregas em zonas para um numero escolhido de entregadores. Dentro de cada zona, a heuristica de vizinho mais proximo escolhe qual parada visitar em seguida. Para cada trecho entre dois pontos, A* encontra um caminho minimo na rede usando a distancia Manhattan como heuristica. Como cada rua custa pelo menos um quilometro por passo, essa estimativa nao superestima o custo restante."

## 2:15–3:10 | Demonstracao e metricas

"Vou executar `python rota_inteligente_delivery.py`. O programa exibe as zonas, os caminhos, a distancia por entregador e os vertices expandidos. Tambem compara a distancia total com uma referencia em ordem de chegada, usando o mesmo numero de rotas, e salva o resultado em `outputs/demo.txt`. A diferenca pode ser positiva ou negativa: o metodo heuristico nao garante vencer para toda lista de pedidos."

## 3:10–3:45 | Limitacoes e proximo passo

"O mapa e sintetico, nao ha transito em tempo real, janelas de entrega nem capacidades. K-Means mede proximidade geometrica e a ordem de visita e heuristica. Como proximos passos, eu integraria dados de transito, avaliaria tempo e atraso em dados historicos e compararia a solucao com 2-opt ou MILP. Aprendizado por reforco e redes Bayesianas sao possibilidades de pesquisa, mas nao fazem parte do codigo atual."

## 3:45–4:00 | Encerramento

"O projeto demonstra como grafos, busca heuristica e clustering podem compor um prototipo explicavel e reproduzivel. O codigo, os dados, os testes e as instrucoes estao organizados no repositorio."
