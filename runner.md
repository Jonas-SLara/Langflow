O script lê a configuração, coleta os dados do git, monta um texto único, envia para o Langflow e imprime a resposta do agente.

1. Configuração
python
FLOW_ID = os.environ["LANGFLOW_FLOW_ID"]
MAX_CHARS = int(os.environ.get("REVIEW_MAX_CHARS", "60000"))
Os valores vêm de variáveis de ambiente, por isso o source .env antes de rodar.
os.environ.get("X", padrão) usa o padrão se a variável não existir.
os.environ["X"] não tem padrão e dá KeyError se faltar. É proposital: o script falha logo e mostra qual variável está faltando.
O int(...) é necessário porque variável de ambiente sempre é texto.
2. A função git()
python
subprocess.check_output(["git", *args], text=True, errors="replace")
Roda um comando git e devolve a saída. git("show", "HEAD") equivale a digitar git show HEAD.
text=True devolve texto (str) em vez de bytes.
errors="replace" troca caracteres de encoding estranho por ? em vez de derrubar o script.
Se o git falhar (commit inexistente, por exemplo), o check_output levanta um erro.
3. A função collect()

Ela retorna 4 coisas: id da sessão, metadados, resumo dos arquivos e o diff. Tem dois caminhos:

Intervalo (ex.: main..HEAD, quando o argumento tem ..):

git log base..head lista os commits do intervalo. O formato %h | %an | %s%n%b mostra hash curto, autor, título, quebra de linha e corpo da mensagem.
git diff base...head (com três pontos) compara com o ponto onde a branch nasceu. Assim só aparece o que a sua branch adicionou, sem o que a main ganhou depois.
--stat gera o resumo por arquivo (arquivo | 12 ++--).
-U5 mostra 5 linhas de contexto em volta de cada mudança, para o agente entender o trecho.

Commit único (ex.: HEAD, a1b2c3d):

git show -s --format=... mostra só os metadados (-s suprime o diff).
--format= vazio no --stat e no diff tira o cabeçalho do commit e deixa só o que interessa.

Nos dois casos, git rev-parse converte a referência (HEAD) no hash completo, usado como id da sessão.

4. A função main()

Escolher o commit:

python
ref = sys.argv[1] if len(sys.argv) > 1 else "HEAD"

sys.argv[1] é o primeiro argumento do terminal. Sem argumento, usa HEAD, o último commit.

Truncar o diff:

python
if len(diff) > MAX_CHARS:
    diff = diff[:MAX_CHARS]

Modelos têm limite de contexto. O corte pode ocorrer no meio de uma linha, então o script acrescenta um aviso para o agente saber que a revisão é parcial.

Montar o texto:

python
texto = f"## Metadados\n{meta}\n\n## Arquivos alterados\n{stat}\n\n## Diff\n```diff\n{diff}\n```"

É um Markdown com seções. O bloco ```diff ajuda o modelo a reconhecer onde o código começa e termina.

Chamar o Langflow:

python
requests.post(f"{LANGFLOW_URL}/api/v1/run/{FLOW_ID}", headers=..., json=..., timeout=300)
A URL aponta para o seu flow.
O header x-api-key autentica a chamada.
input_value é o texto que entra no componente Chat Input.
input_type e output_type como "chat" dizem que a entrada e a saída são mensagens de chat.
session_id é o hash do commit. O Agent guarda memória por sessão, e com um id diferente por commit uma revisão não "lembra" da anterior.
timeout=300 espera até 5 minutos, porque modelos podem demorar.

Tratar a resposta:

raise_for_status() dá erro se o servidor responder 4xx ou 5xx (401 é chave errada, 404 é Flow ID errado).
data["outputs"][0]["outputs"][0]["results"]["message"]["text"] é o caminho até o texto dentro do JSON que o Langflow devolve. Ele devolve uma lista de saídas, uma por componente de saída, e a mensagem do agente está na primeira.
Se o formato for diferente (versões do Langflow mudam isso), o except imprime o JSON bruto e sai com código 1, para você ver o que veio.
5. O final
python
if __name__ == "__main__":
    main()

Só executa main() quando o arquivo é rodado direto (python3 scripts/review_commit.py), e não quando importado por outro código.