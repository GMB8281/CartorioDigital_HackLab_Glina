# Cartório Digital de Sucessão — protótipo de laboratório (Hackathon · Desafio 6)

> **Tudo aqui é FICTÍCIO.** Jurisdições, famílias, documentos, taxas, penalidades e "biometria"
> são sintéticos. Nenhuma regra deste repositório descreve a lei de um país real, nem produto,
> taxa ou política real de qualquer empresa. Não use certidões, CPFs ou biometria reais.

Protótipo em **Python 3.10+**, **sem nenhuma biblioteca externa**, de um cartório digital que:

1. registra beneficiários e instruções do titular **com histórico versionado**;
2. recebe a **comunicação do evento sucessório** e localiza quem nem sabia que era beneficiário;
3. **verifica identidade e vínculo** com documentos fictícios, conferência humana e
   confirmação por **2 de 3 pessoas de confiança**;
4. roda uma **máquina de múltiplas jurisdições** que consolida a regra do país da estrutura
   com a regra do país do beneficiário e emite **parecer explicável** (aprova / nega / pede documentos);
5. abre **prazo de contestação** antes de qualquer execução;
6. oferece **portabilidade da posição** ou **resgate com penalidade fictícia**, ligados a um
   **mercado secundário simulado** (porta de entrada para o desafio 9);
7. grava **trilha de auditoria append-only com encadeamento de hashes**, sem dados pessoais.

---

## 1. Como rodar

Requisitos: Python 3.10 ou superior. Nada mais.

```bash
# na raiz do projeto
python main.py                 # menu interativo (CLI)
python main.py --demo          # roteiro automático ponta a ponta (recomendado na avaliação)
python main.py --testes        # roda a suíte de testes (unittest)
python main.py --reset         # apaga estado/trilha e recomeça com as sementes
python main.py --dados ./out   # usa outro diretório de dados