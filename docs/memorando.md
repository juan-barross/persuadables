# Memorando: para quem mandar a próxima campanha

Para: gerência de CRM
Assunto: resultado do teste da comunicação de março de 2019 e público recomendado
Base: experimento com 200.039 clientes da X5, metade sorteada para receber a comunicação

## Recomendação

Mandar a próxima campanha por uplift para uma fração da base entre 45% e 55%, e não para todos.
Com contato a ₽ 3 e margem de 20%, a fração escolhida na validação foi 55%. No teste ela rende
₽ 122 mil de lucro incremental (IC de −14 a 246 mil), contra ₽ 61 mil mandando para a base
inteira (IC de −123 a 262 mil). A diferença é de +₽ 61 mil, com IC de −54 a 181 mil. Esse IC
cobre zero: com estas premissas o teste não prova que o uplift rende mais do que mandar para
todos. O que ele mostra é que o uplift gasta metade dos contatos (110 mil contra 200 mil) para
chegar a um lucro estimado maior.

A vantagem fica clara quando o contato custa mais. Com contato a ₽ 6 e margem de 20%, mandar
para todos dá prejuízo de ₽ 540 mil e o uplift fica perto de zero: a diferença é de +₽ 539 mil
(IC de 345 a 717 mil).

## O que o teste mostrou

1. A campanha funciona, mas o efeito é pequeno perto da base. A taxa de compra foi de 60,3%
   no controle para 63,7% em quem recebeu: +3,3 p.p. (IC 95% de 2,9 a 3,7), ou cerca de
   3.300 compradores a mais a cada 100 mil contatos. De cada 100 compras de quem recebeu a
   mensagem, 95 teriam acontecido sem ela.
2. O efeito muda muito de um cliente para outro. Nos 10% que menos gastavam, a campanha somou
   7,2 p.p.; nos 10% que mais gastavam, 1,5 p.p. Mudam de comportamento os clientes que
   compram menos, estão há mais dias sem comprar e são mais velhos (mediana de 58 anos contra
   39).
3. Escolher os clientes com maior chance de compra é o erro mais caro. Ordenar por chance de
   compra, o critério usual, põe no topo quem compra 95% das vezes de qualquer jeito. Nos 30%
   escolhidos assim o efeito é de 1,6 p.p., abaixo do envio aleatório. O modelo de uplift
   encontra 5,9 p.p. nos 30% que escolhe.
4. Entre os modelos de uplift, o S-learner (AUUC de 0,017, IC de 0,007 a 0,028) empata com o
   X-learner e com o class transformation: o IC da diferença de AUUC cobre zero nos dois casos.
   Ele fica acima do T-learner e da propensão.

## Quanto vale

| | Mandar para todos | Uplift, 55% da base (escolhida na validação) | Uplift, 15% da base |
|---|---:|---:|---:|
| Contatos | 200 mil | 110 mil | 30 mil |
| Compradores a mais | 6.650 (IC 4.790 a 8.650) | 4.850 (IC 3.380 a 6.200) | 2.420 (IC 1.550 a 3.150) |
| Ticket médio de quem recebe | ₽ 497 | ₽ 466 | ₽ 370 |
| Custo dos contatos | ₽ 600 mil | ₽ 330 mil | ₽ 90 mil |
| Lucro incremental | ₽ 61 mil (IC −123 a 262 mil) | ₽ 122 mil (IC −14 a 246 mil) | ₽ 90 mil (IC 25 a 146 mil) |
| Diferença para mandar para todos | | +₽ 61 mil (IC −54 a 181 mil) | +₽ 29 mil (IC −165 a 207 mil) |

Premissas: ₽ 3 por contato, margem de 20% e uma compra por comprador incremental. O valor de um
comprador incremental usa o ticket médio de quem recebe em cada fração, porque quem tem maior
uplift tem ticket menor do que a média da base (₽ 370 nos 15% de maior uplift, ₽ 496 na base).
A fração de 55% foi escolhida no conjunto de validação e o lucro foi medido no conjunto de
teste. A curva é plana entre 45% e 55%, e o ponto exato de 55% tem pouco peso.

Sensibilidade, com a fração escolhida na validação em cada caso:

- Com contato a ₽ 1, mandar para todos rende mais no ponto estimado, com margem de 15%, 20% ou
  30%. O IC da diferença cobre zero nos três.
- Com contato a ₽ 3 e margem de 30%, mandar para todos também rende mais no ponto estimado
  (diferença de −₽ 43 mil, IC de −215 a 136 mil).
- Com contato a ₽ 3 e margem de 15%, o uplift em 40% da base rende +₽ 116 mil a mais (IC de 14
  a 218 mil).
- Com contato a partir de ₽ 6, o IC da diferença fica acima de zero em todas as margens
  testadas.

O simulador testa outras premissas.

## Riscos

- O modelo aprendeu com uma única comunicação, em março de 2019. Antes de escalar, vale
  repetir com um grupo de controle aleatório dentro do público escolhido, para medir o
  efeito real da seleção.
- O teste registrou se o cliente comprou, não quanto. A próxima rodada precisa medir ticket
  e gasto nos 30 dias seguintes, definidos antes do início, para garantir que a campanha não
  troca compras grandes por pequenas.
- Margem e custo são estimativas. Com contato a ₽ 3 e margem de 20% a escolha entre uplift e
  envio para todos não se sustenta só pelo teste. Com contato a ₽ 6 ou mais ela se sustenta
  em qualquer margem testada (15% a 30%).
- A fração ótima é incerta. A curva de lucro é plana numa faixa larga e a validação, com 40 mil
  clientes, não separa pontos vizinhos.
- Todos os clientes do experimento tinham comprado nos 23 dias anteriores. Para inativos há
  mais tempo, este teste não diz nada.
