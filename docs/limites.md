# O que o sistema resolve × o que continua dependendo da lei e de gente

## A tecnologia resolve (neste protótipo)
| Tema | Como |
|---|---|
| Integridade cadastral | percentuais somam 100%, sem duplicidade, versões imutáveis com hash |
| Autorização | matriz de papéis verificada em cada operação + escopo (dono da conta/pleito) |
| Segregação de funções | quem emite ≠ confere; quem confirma ≠ revisa ≠ executa |
| Testemunhas independentes | contagem por **pessoa distinta** do pool; repetição é idempotente |
| Prazo | janela de contestação por jurisdição, calculada no relógio (simulado) |
| Conflito de regras | consolidação declarativa com **cláusula de origem** por campo |
| Regras versionadas | versão fixada na abertura do pleito; repinar exige analista e invalida revisão |
| Extensibilidade | país novo entra por JSON validado, sem alterar código |
| Cálculo | penalidade e taxas por fórmula declarativa, com memória de cálculo |
| Irreversibilidade controlada | execução só com parecer fresco APROVADO + termo conferido + idempotência + lock |
| Auditoria | trilha append-only encadeada por hash, verificação de integridade, PII fora do log |

## Continua humano / jurídico (não implementado de propósito)
1. **Validade legal do óbito e do vínculo.** O sistema confere *autenticidade técnica* de um
   documento fictício; aceite legal é decisão de cartório/autoridade real.
2. **Conflito de leis real.** A consolidação "mais restritiva" é hipótese didática. Direito
   internacional privado real exige parecer profissional.
3. **Disputa entre herdeiros.** Contestação suspende o pleito; a decisão registrada é apenas
   o *registro* de uma decisão recebida de fora (judicial ou administrativa).
4. **Capacidade e nomeação de guardião.** O protótipo exige guardião para menor, mas nomeação,
   destituição e prestação de contas são atos jurídicos.
5. **Representante local e liberação de custódia.** A regra BOR veda recebimento direto e cria
   conta em `BLOQUEADA_CUSTODIA`; a liberação é processo humano.
6. **Estorno de execução.** Prova de vida cancela o caso, mas **não desfaz** transferência já
   feita: o sistema emite `REVERSAO_MANUAL_NECESSARIA`.
7. **Residual da posição.** Se um pleito é negado, o saldo restante não é redistribuído
   automaticamente (`RESIDUAL_PENDENTE_HUMANO`).
8. **Execução parcial por falta de liquidez.** Aborta e volta para `APROVADO`; nada é
   transferido parcialmente sem decisão humana.
9. **Identidade real.** "Biometria" é um número sintético determinístico; não há KYC,
   sanções, PEP, verificação de documento oficial nem assinatura digital juridicamente válida.
10. **Rede/blockchain.** Não há contrato em rede de teste: o registro é convencional, com
    trilha encadeada por hash. Um adaptador pode substituir `MercadoSecundario` (desafio 9)
    e/ou a persistência sem tocar nos serviços.

## Fora do escopo declarado
Autenticação real (o "login" é escolha de ator), criptografia em repouso do cofre, LGPD
completa (base legal, retenção, direitos do titular), multi-tenant, alta disponibilidade,
e integração com registros civis. Nada aqui deve ser usado com dados reais.