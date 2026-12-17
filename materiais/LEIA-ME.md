# Materiais da apresentação

Versão de 17/12/2026, com a atualização de qualidade de código, auditoria independente e correções.

| Pasta | O que tem |
|---|---|
| [1_documentacao/](1_documentacao/) | `Desenvolvimento_agente_case_OLX.pdf`: o desenvolvimento da Selma, passo a passo. O anexo de 17/12, no fim do documento, atualiza os números das seções 16 e 19. |
| [2_roteiros_fala/](2_roteiros_fala/) | Roteiro de fala da apresentação, na versão curta e na versão de 15 minutos. |
| [3_explicacao_numeros/](3_explicacao_numeros/) | De onde vem cada número citado na apresentação. |
| [4_videos/](4_videos/) | Os vídeos dos slides: `piloto_selma.mp4` (1 min 27 s, slide 4), `antes_depois_um_mes.mp4` (70 s, slide 5) e o teste de homologação (1 min, slide 9), com e sem áudio. |
| [5_telas_homologacao/](5_telas_homologacao/) | As 7 telas da homologação em PNG, e os SVGs editáveis em `svg/`. |
| Slides | "Agente de Comprovantes" (10 slides) no Canva: <https://www.canva.com/d/MHIwwgo7hakRTk2>. A versão atual já traz os 306 testes e as 436 revisões. |

## Os números de 17/12

| Item | Até 16/12 | Em 17/12 |
|---|---|---|
| Testes automáticos | 78 | 306, todos passando |
| Cobertura de código (linhas e ramos) | 94,35% com a base privada, 79,5% sem ela | 98,7% com a base e 98,6% sem ela; o CI falha abaixo de 95% |
| Maior complexidade cognitiva | 40 | 10; o limite de 15 é conferido no CI pelo `complexipy` |
| Treino (200 pedidos) | 100% de acerto, 0 envios indevidos | igual |
| `predicoes.csv` | 3.900 envios, 1.952 escalados, 1.948 pedidos de informação | as mesmas decisões; só o texto dos rascunhos foi regenerado |
| Envios marcados para revisão | 432 | 436 |

Cobertura não é acurácia: o acerto continua medido nos 200 pedidos de treino, em que as regras foram ajustadas, e
por isso o piloto continua sendo o próximo passo.

As telas e o vídeo mostram como a homologação e o piloto funcionariam. São protótipos, não um sistema em produção.
