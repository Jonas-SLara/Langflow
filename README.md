# Agente de IA para revisar commits (Langflow)

Este guia monta um agente no Langflow que recebe o diff de um commit (ou de um PR), revisa o código e devolve um relatório em Markdown. O agente pode ser chamado de duas formas:

- **Localmente**, por um git hook (`post-commit`), logo depois de cada commit.
- **No GitHub**, por uma GitHub Action que comenta no Pull Request.

Arquitetura:

```
git commit / PR
      │  (script coleta mensagem + arquivos + diff)
      ▼
POST /api/v1/run/<FLOW_ID>   ──►   Langflow: Chat Input → Agent → Chat Output
      │
      ▼
Relatório .md (terminal, arquivo ou comentário no PR)
```

---

Gere a secret key com `openssl rand -hex 32`

```bash
docker compose up -d
```

Abra <http://localhost:7860> e faça login com o usuário e a senha do `.env`.

---

## 2. Criar o flow no Langflow

Os nomes na interface podem variar um pouco entre versões.

1. **New Flow** → template **Simple Agent** (ou em branco).
2. Deixe apenas três componentes ligados:
   `Chat Input` → `Agent` → `Chat Output`
3. No componente **Agent**:
   - Escolha o provedor/modelo (OpenAI, Anthropic, Google, etc.) e informe a API key. O melhor é salvar a chave como *Global Variable* em vez de colar no componente.
   - Cole o prompt no campo **Agent Instructions**.
   - **Remova as tools** (Calculator, URL, etc.). Para revisar um diff elas só atrapalham.
4. Teste no **Playground** colando um diff qualquer (`git show HEAD`).
5. Anote o **Flow ID**: aparece na URL (`/flow/<FLOW_ID>`) e também em **Publish → API access**. Coloque no `.env`.

### 2.1 Prompt do agente (Agent Instructions)

[prompt.txt](/prompt.txt)

Dica: se o projeto tem convenções próprias (padrão de nomes, arquitetura, o que é proibido), acrescente uma seção "Convenções do projeto" ao prompt. Isso melhora muito a qualidade.

---

## 3. Criar a API key

Em **Settings → Langflow API Keys → Add New**, gere uma chave e coloque em `LANGFLOW_API_KEY` no `.env`. Como `LANGFLOW_AUTO_LOGIN=false`, ela é obrigatória para chamar a API.

Teste rápido:

```bash
source .env
curl -s -X POST "$LANGFLOW_URL/api/v1/run/$LANGFLOW_FLOW_ID" \
  -H "Content-Type: application/json" \
  -H "x-api-key: $LANGFLOW_API_KEY" \
  -d '{"input_value": "Diff de teste: - x = 1  + x = 2", "input_type": "chat", "output_type": "chat"}'
```

---

## 4. Script que envia o commit para o agente

### 4.1 criar o .venv

```bash
cd scripts
python3 -m venv .venv
source .venv/bin/activate
instalar dependencias do requirements.txt
```

Uso:

```bash
set -a; source .env; set +a
python3 scripts/review_commit.py            # último commit (HEAD)
python3 scripts/review_commit.py a1b2c3d    # um commit específico
python3 scripts/review_commit.py main..HEAD # tudo que a branch atual tem a mais
```

---

## 5. revisão automática local (git hook)

Hooks dentro de `.git/` não são versionados. `.githooks`
Um git hook é um script que o git executa sozinho quando algo acontece. O post-commit roda logo depois de cada git commit. O que você vai montar é isto: você faz o commit, o hook chama o scripts/review_commit.py em segundo plano, o script manda o diff para o agente no Langflow, e a resposta é salva em .reviews/<id-do-commit>.md.

O git procura hooks em .git/hooks/, que não vai para o repositório. Por isso o guia usa uma pasta .githooks/ (que pode ser versionada) e avisa o git para olhar nela.

```bash
mkdir -p .githooks
git config core.hooksPath .githooks
```

```bash
chmod +x .githooks/post-commit
echo ".reviews/" >> .gitignore
```

testar
```bash
set -a; source .env; set +a
python3 scripts/review_commit.py HEAD
```
---

## 6. Opção B: revisão em Pull Requests (GitHub Actions)

O runner precisa **alcançar o Langflow**. `localhost` não funciona no `ubuntu-latest`. Use um servidor com URL acessível (com HTTPS) ou um *self-hosted runner* na mesma rede.

Cadastre em **Settings → Secrets and variables → Actions**: `LANGFLOW_URL`, `LANGFLOW_FLOW_ID`, `LANGFLOW_API_KEY`.

`.github/workflows/ai-review.yml`:

PRs vindos de forks não têm acesso aos secrets, então a revisão não roda neles.

---

## 7. Cuidados

- **Privacidade**: o diff é enviado ao provedor do modelo escolhido. Não use em código que não pode sair da empresa, ou use um modelo local (ex.: Ollama) no Langflow.
- **Segredos**: se alguém commitou uma chave por engano, ela vai no diff. Considere filtrar arquivos sensíveis (`.env`, `*.pem`) no script antes de enviar.
- **Exposição do Langflow**: se for publicar na internet, coloque atrás de HTTPS e não deixe a porta 7860 aberta sem autenticação.
- **Tamanho do diff**: o script trunca em 60 mil caracteres (`REVIEW_MAX_CHARS`). Para commits gigantes, revise por arquivo ou por commit individual.
- **A IA erra**: trate o relatório como um segundo par de olhos, não como aprovação final.

---