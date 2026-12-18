# automata-interpreter

Interpretador de autômatos no terminal, em Python: **AFD**, **AFN com transições ε** e
**autômato com pilha (AP) não determinístico**. O usuário define o autômato (alfabeto,
estados, quantidade de transições, o que cada transição faz…), executa palavras e vê se
cada uma é **aceita ou rejeitada**, com o **rastro** da execução passo a passo.

Trabalho individual de Teoria da Computação. Máquinas de Turing e interface gráfica
estão fora do escopo.

## 1. Como rodar

Requisito: **Python 3.10+**. O programa usa **só a biblioteca padrão** (nenhuma dependência).
Para ter o comando `automata-interpreter`, instale o projeto uma vez, de preferência num
ambiente virtual:

```
pip install -e .
```

```
automata-interpreter                         # menu
automata-interpreter exemplos/ap_anbn.txt    # menu, já com o autômato carregado
```

Sem instalar, o mesmo programa roda com `python -m automata_interpreter` (com `_`, porque
nome de módulo Python não pode ter `-`), aceitando os mesmos argumentos.

Menu:

```
1. Criar autômato (interativo)          5. Testar várias palavras
2. Carregar de arquivo (.txt ou .jff)   6. Salvar autômato
3. Mostrar definição formal e tabela δ  7. Converter AFN → AFD (extra)
4. Testar uma palavra (com rastro)      8. Verificar com automata-lib (oráculo, se instalada)
```

A opção 1 é o fluxo do enunciado: tipo, estados, alfabeto Σ (no AP também Γ, Z0 e o
modo de aceitação), estado inicial, estados finais, a **quantidade x de transições** e
depois **"Transição i de x"**. Cada transição aparece em notação δ assim que é digitada
(`δ(q0, a) = q1`). Toda resposta é validada na hora; se estiver errada, a pergunta se
repete com o motivo. No fim, o programa mostra a definição formal e a tabela δ e oferece
salvar.

**Modo direto**, para testes rápidos: uma linha por palavra com `ACEITA`, `REJEITA` ou
`INDETERMINADO` e o motivo; com `--rastro`, também a sequência de configurações.

```
> automata-interpreter exemplos/ap_anbn.txt aabb aab "" --rastro
aabb  ACEITA         palavra toda lida e q2 ∈ F (aceitação por estado final)
              (q0, aabb, Z)
    ⊢[a,Z/AZ] (q0, abb, AZ)
    ⊢[a,A/AA] (q0, bb, AAZ)
    ⊢[b,A/ε]  (q1, b, AZ)
    ⊢[b,A/ε]  (q1, ε, Z)
    ⊢[ε,Z/Z]  (q2, ε, Z)
...
```

A palavra vazia pode ser `""`, `ε`, `eps` ou `λ`. No Windows PowerShell antigo (5.1),
`""` some da linha de comando; use `ε` ou `eps`.

| Exemplo (`exemplos/`)          | Modelo | Linguagem                          |
|--------------------------------|--------|------------------------------------|
| `afd_termina_em_ab.txt`        | AFD    | palavras sobre {a, b} que terminam em `ab` |
| `afd_numero_par_de_a.txt`      | AFD    | número par de `a`                  |
| `afn_eps_contem_aa_ou_bb.txt`  | AFN-ε  | contêm `aa` ou `bb`                |
| `ap_anbn.txt`                  | AP     | aⁿbⁿ, n ≥ 0                        |
| `ap_palindromo_par.txt`        | AP     | w wᴿ (palíndromos de tamanho par)  |

## 2. Formato de arquivo (`.txt`)

`#` começa um comentário e linhas vazias são ignoradas. O cabeçalho vem no formato
`chave: valor`, e `transicoes:` é a última seção, com uma transição por linha. ε pode
ser escrito `ε`, `eps` ou `λ`. Erros de leitura informam o número da linha. Como `#` é
comentário, ele não pode ser símbolo nem nome de estado neste formato.

AFD (o AFN é igual, com `tipo: AFN`, e aceita linhas como `q0 ε q1`):

```
tipo: AFD
estados: q0 q1 q2
alfabeto: a b
inicial: q0
finais: q2
transicoes:
q0 a q1
q0 b q0
q1 a q1
q1 b q2
q2 a q1
q2 b q0
```

AP, com transições `origem símbolo desempilha -> destino empilha`:

```
tipo: AP
estados: q0 q1 q2
alfabeto: a b
alfabeto_pilha: A Z
inicial: q0
simbolo_inicial_pilha: Z       # opcional, padrão Z
finais: q2
aceitacao: estado_final        # opcional: estado_final (padrão) | pilha_vazia | ambos
transicoes:
q0 a Z -> q0 AZ
q0 a A -> q0 AA
q0 ε Z -> q2 Z
q0 b A -> q1 ε
q1 b A -> q1 ε
q1 ε Z -> q2 Z
```

Salvar e carregar de novo produz o mesmo autômato (há teste de ida e volta).

**Arquivos `.jff` do JFLAP** também podem ser carregados (só `fa` e `pda`): o nome
de cada estado vem do atributo `name`, tag vazia significa ε, e Σ e Γ são inferidos dos
símbolos usados. Um `fa` vira AFD se for determinístico; senão, AFN. Num `pda` valem os
padrões do JFLAP (Z0 = `Z`, aceitação por estado final), que o menu permite trocar.

## 3. Decisões teóricas

- **ε** é a string vazia `""` por dentro (|ε| = 0 e εw = w, como na teoria) e aparece
  como `ε` na tela. ε não pode pertencer a Σ nem a Γ, e cada símbolo de Σ e de Γ tem
  exatamente 1 caractere. Nomes de estados podem ter vários (`q10`, `par`).
- **AFD com δ parcial**: um par (q, a) sem transição leva a um **estado morto
  implícito** (não final, que só leva a ele mesmo), e a palavra é rejeitada. A tabela
  δ mostra `—` nessas células. Duas transições com o mesmo (q, a) e destinos diferentes
  são recusadas, e o erro cita as duas.
- **AFN-ε**: a simulação acompanha o *conjunto* de estados ativos, com o fecho-ε E(S)
  e `mover(S, a)`: (S, aw) ⊢ (E(mover(S, a)), w). Ela aceita se o conjunto final
  intersecta F e rejeita cedo se o conjunto ficar vazio.
- **AP**: a pilha é lida com o **topo à esquerda**: `AZ` tem `A` no topo, e empilhar
  `AB` deixa `A` no topo. O símbolo inicial padrão é `Z` (como no JFLAP). Uma transição
  com *desempilha* = ε não consulta nem remove o topo e por isso pode disparar até com a
  pilha vazia. Os **modos de aceitação** exigem a palavra toda lida e, além disso:
  `estado_final` (padrão) exige estado ∈ F; `pilha_vazia` exige pilha vazia (F é
  ignorado); `ambos` exige as duas coisas. *(Decisão pendente: confirmar com o professor
  qual definição é usada em aula.)*
- **Busca do AP e INDETERMINADO**: como o AP é não determinístico, a simulação é uma
  busca em largura (BFS) sobre configurações (q, w, pilha). A BFS acha o ramo de
  aceitação mais curto e não fica presa num ramo infinito. Transições ε que só empilham
  geram infinitas configurações, então a busca ignora pilhas acima de **2·|w| + 50** e
  para depois de **100 000** configurações; os dois limites são configuráveis. Se algum
  limite cortou a busca e nenhum ramo aceitou, a resposta é **INDETERMINADO**: não dá
  para afirmar que a palavra é rejeitada, porque a aceitação poderia estar além do
  limite. Na rejeição, o rastro mostra quantas configurações foram exploradas e quais
  avançaram mais na palavra.
- **Extra, AFN → AFD**: construção de subconjuntos com o mesmo `fecho_epsilon` e
  `mover` do AFN. Cada estado do AFD é um conjunto (`{q0,q2}`), só os subconjuntos
  alcançáveis são gerados, e ∅ não vira estado (cai no estado morto implícito).

## 4. O que é implementação própria e o que é biblioteca

Tudo em `automata_interpreter/nucleo/`, `automata_interpreter/entrada/` e `automata_interpreter/cli/` é **implementação própria e
usa só a biblioteca padrão**: representação, validação, δ, configurações e a relação ⊢,
fecho-ε, pilha, BFS, conversão, formato de arquivo e importação de `.jff`. O código segue
a notação da aula (`Q`, `sigma`, `delta`, `q0`, `F`, `gamma`, `Z0`, `passo`, `passos`,
`delta_estendida`, `fecho_epsilon`, `mover`), e as docstrings citam a definição formal.

A **automata-lib** aparece **só em `automata_interpreter/verificacao/`**, como **oráculo de testes**:
ela recebe um autômato que o nosso núcleo já construiu e validou, e confere a definição e
as respostas do nosso motor em todas as palavras até um comprimento N. Ela nunca decide
uma palavra no uso normal. O import é feito dentro das funções, então **o programa
funciona com ela desinstalada** (a opção 8 do menu apenas avisa). O teste
`testes/test_isolamento.py` comprova isso de três formas: lê o código com `ast` e falha
se `nucleo/`, `entrada/` ou `cli/` importarem `automata`; exige que, em `verificacao/`,
o import esteja dentro de funções; e roda o programa com a biblioteca bloqueada.

Ao conferir a API da versão instalada (9.2.0), apareceram duas diferenças em relação ao
nosso AP, que a conversão para o oráculo trata para a comparação ser exata:

1. na biblioteca nenhuma transição dispara com a pilha vazia. A conversão põe um símbolo
   de fundo ⊥ embaixo de Z0, para que a nossa pilha vazia corresponda à pilha "só ⊥";
2. o `acceptance_mode="both"` dela aceita com estado final **ou** pilha vazia, enquanto
   o nosso `ambos` exige os dois. A conversão usa `empty_stack` com um estado novo que só
   remove o ⊥ a partir de estados finais.

## Testes

```
python -m unittest
```

Os testes do oráculo são pulados se a automata-lib não estiver instalada. Para rodá-los:

```
python -m venv .venv
.venv\Scripts\activate          (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
python -m unittest
```

Eles cobrem casos escritos à mão para cada motor (com a resposta esperada, sem depender
do oráculo), as validações, o formato de arquivo (ida e volta, erros com linha), o `.jff`,
o modo interativo e o menu com um usuário simulado. Também comparam com o oráculo os
exemplos (até N = 8) e centenas de autômatos aleatórios com semente fixa, sem nenhuma
divergência.