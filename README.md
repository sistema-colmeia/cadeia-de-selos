# CADEIA DE SELOS — qualidade em camadas, com código

**O sistema de conferência da Colmeia: nenhuma entrega sai sem selo
completo, vigente e sobre o mesmo MD5 do arquivo final — e quem produz
nunca aprova o próprio trabalho.**

Este repositório publica o **protocolo** e o **código real** (Python,
só biblioteca padrão) do validador que roda na operação: ele recebe o
registro de um candidato (um vídeo, com seus selos e assinantes) e
devolve **LIBERADO** ou **BLOQUEADO nomeando o item que faltou**.

---

## Por que ele existe

Ele nasceu de um erro real, em 18/12/2026: um vídeo defeituoso foi
postado mesmo com o filtro e o selo **invalidados** horas antes. A
regra existia no papel — mas ninguém conferiu a invalidação **no ato
da subida**. A lição virou arquitetura:

> Regra escrita não protege entrega. **Trava executável no caminho**
> protege.

## A regra central

Um selo completo exige, **todos ao mesmo tempo**:

- todos os carimbos da lista, válidos e vigentes;
- todos sobre o **mesmo MD5** do arquivo final (selo de outro arquivo
  = selo que não existe);
- assinados por **quem não produziu** — o uploader nunca assina o
  próprio upload;
- nenhuma **invalidação vigente** sobre aquele MD5 — invalidação mata
  o selo inteiro até re-assinatura por conferente independente;
- confirmação final da instância máxima (o Veredito) **no ato da
  subida**, não na hora de carimbar.

Selo parcial, condicional, vencido ou de outro MD5 = **não existe**
para upload. Não há "quase pronto" postável.

## Os selos de um vídeo de canal

Quíntuplos de áudio medidos no MP4 final · VA-005 (design do traço) ·
VA-007/008/009 independentes · 8 portões de estilo/identidade ·
coerência em movimento com zoom no olho · filtro final assistindo o
vídeo inteiro · Selo Master de assinatura única · selo de IA ativado
na plataforma · anti-duplicado · pré-voo de conta · confirmação do
Veredito.

Cada portão maior se decompõe em **10 subportões**; só com 10/10 o
portão emite o **11º selo**, que libera a passagem.

## As travas que o código implementa

- **Validador no ato da subida** (`validador_ato_subida.py`): relê o
  estado ao vivo imediatamente antes de publicar. Reassinatura por
  rota alternativa **não ressuscita** selo invalidado — só a instância
  máxima levanta uma invalidação, explicitamente, sobre aquele MD5.
- **Trava escalonada fail-closed:** defeito que rompe uma trava ganha
  camadas de verificação em cima (3 → 10 → 100 → 1000 verificações
  mecânicas sobre o MD5). A força sobe; o tempo de conferência, não.
- **Veredito 100%:** abaixo de 100% de certeza de vídeo completo
  (mapa de planos × renderizado igual, narração transcrita palavra
  por palavra, movimento integral assistido), não passa.
- **Quem carimba errado perde o aval:** o conferente volta a
  provisório, seus carimbos sobre o MD5 afetado são invalidados, e a
  causa raiz vira trava mecânica — não desculpa repetida.
- **Alternância de conferentes:** quem errou sai da função e entra
  reserva treinado; o reset é só do setor quebrado, preservando o
  aprendizado.

## Arquivos

| Arquivo | O que é |
|---|---|
| `protocolo_selos.py` | O validador central: selo completo, trava escalonada, Veredito 100%, VA-005. Devolve LIBERADO/BLOQUEADO nomeando o item. |
| `portoes_dez.py` | Os 10 subportões por portão + o 11º selo que libera. |
| `validador_ato_subida.py` | A trava no ato da subida: relê invalidações vivas antes de qualquer upload. |
| `disparador_selos.py` | Dispara a cadeia de carimbagem na ordem certa. |
| `test_*.py` | A suíte de testes do validador — incluindo casos reais anonimizados de bloqueio (selo invalidado, selo condicional, auto-assinatura). |

## Como usar no seu projeto

1. Defina a sua lista de selos (o que precisa ser conferido antes de
   uma entrega sua sair).
2. Registre cada candidato com MD5 + selos + assinantes +
   invalidações, em JSON.
3. Rode o validador **no ato** da publicação — não na hora de
   produzir. Fora do validador, não sobe.
4. Quando um defeito romper uma trava, transforme a causa em
   verificação mecânica nova. Erro repetido vira trava, nunca vira
   rotina.

## Limite honesto

A trava vale pra quem chama o validador. Publicar fora da rota
continua sendo possível tecnicamente — por isso, na Colmeia, quem
publica fora da rota **perde o aval** e a invalidação vigente é
conferida no ato, nunca na memória da rodada. Código + consequência:
é o par que funciona.

---

*Cadeia de Selos — Sistema Colmeia, em operação desde 18/12/2026.
Protocolo completo e provas de aplicação vivem no Cérebro privado da
Colmeia; aqui está o método e o código do validador.*
