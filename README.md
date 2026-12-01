# 06 · Cartório digital

Materiais de apoio: roteiros, testes e referências sugeridos. As entregas exigidas continuam na aba Enunciado. Ferramentas são opcionais; use dados sintéticos, respeite as licenças das fontes e registre as versões consultadas.

Organizar beneficiários, evidências e decisões de sucessão em um fluxo auditável, com regras didáticas e revisão humana.

## Por onde começar

- Comece pela jornada de quem recebe a notícia, identifica o investimento, comprova vínculo e escolhe o próximo passo. Inclua a pessoa que não sabia que era beneficiária.

- Crie duas jurisdições fictícias, A e B, e explicite suas diferenças. Essas regras são hipóteses do laboratório; não atribua a um país real uma regra sucessória inventada.

- Modele estados e permissões: indicação, alteração, comunicação de evento, conferência, contestação, decisão e execução. Separe quem solicita de quem confirma e quem executa.

- Diferencie autenticidade de um documento, validade da regra e autorização da operação. Um registro ou assinatura digital não resolve, por si, disputa de herança ou conflito de leis.

## Dados e materiais para preparar

- Monte duas famílias fictícias, beneficiários e percentuais que somem 100%. Registre versões das instruções e inclua um caso em que o titular revoga a indicação anterior.

- Escreva uma tabela de regras A/B com documentos exigidos no cenário, número de confirmações independentes, prazo fictício de contestação, destino e fórmula de penalidade simulada.

- Prepare documentos textuais FICTÍCIOS de comunicação do evento, comprovação de vínculo e conferência. Não use certidões ou biometria reais.

- Estruture a trilha com caso, ator/papel, ação, instante, estado anterior/novo e versão da regra. Dados pessoais ficam fora de um registro público; a auditoria deve ter acesso controlado.

## Duas regras, uma decisão explicável

No cenário A, a execução exige duas confirmações de pessoas distintas e ausência de contestação no prazo de teste. No B, exige também revisão de um analista. Se faltar essa revisão, o caso B permanece pendente mesmo com duas confirmações. A justificativa mostra o item da regra fictícia que impede avançar, sem declarar uma conclusão jurídica sobre um país real.

## Como testar

- Teste soma de percentuais diferente de 100%, beneficiário duplicado e mudança após início da análise.

- Envie duas confirmações da mesma pessoa e confirme que não contam como duas testemunhas distintas.

- Simule confirmações simultâneas, contestação e revogação concorrentes. Deve haver uma decisão consistente e no máximo uma execução.

- Demonstre portabilidade e resgate com conta da penalidade fictícia. Documente o que segue para avaliação humana e o que não foi implementado.

## Referências comentadas

- [OWASP · Autorização](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — Inglês. Estude a verificação de permissões a cada operação. Transforme sua matriz de papéis em testes de acesso permitido e negado no servidor.

- [OWASP · Logs de aplicação](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — Inglês. Consulte quais eventos registrar e quais dados excluir. Planeje evidências de auditoria sem gravar senhas, tokens de sessão ou documentos pessoais nos logs.

- [W3C · Credenciais verificáveis](https://www.w3.org/TR/vc-data-model/) — Inglês. Explore os papéis de emissor, titular e verificador. É uma referência opcional para pensar comprovação digital; uma credencial verificável não determina a validade jurídica da sucessão.

## Termos para aprofundar

- máquina de estados trilha de auditoria segregação de funções

- credenciais verificáveis emissor titular verificador

- regras versionadas concorrência idempotência


Pesquisa e revisão: 28/10/2026. Referências externas podem mudar.
