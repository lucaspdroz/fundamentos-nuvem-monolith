# API (FastAPI)

## Rodando localmente

```bash
cd app
python -m venv .venv
.venv\Scripts\activate         
pip install -r requirements.txt
uvicorn main:app --reload
```

- API: <http://localhost:8000>
- Documentação interativa (Swagger): <http://localhost:8000/docs>

Sem configuração, o banco é SQLite em `./data/classmate.db` (criado automaticamente). Para usar PostgreSQL (ex.: o RDS da stack `database`), defina `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` e `DB_PASSWORD` no `.env`: com `DB_HOST` preenchido, a API ignora o `DATABASE_URL` e conecta no Postgres.

## Endpoints

Todas as rotas da API usam o prefixo `/api/v1`. Existe uma única tabela de usuários (`users`): cada usuário é aluno ou professor (campo `professor`). Depois do login, o usuário é identificado pelo `id`; a matrícula (`registration`) só é usada no login e no cadastro, e é obrigatória, única e com no mínimo 4 caracteres.

No cadastro e na edição, `course` e `turn` só aceitam estes valores (qualquer outro retorna 422):

- `course`: `Análise e Desenvolvimento de Sistemas`, `Ciência da Computação`, `Engenharia de Software`, `Sistemas de Informação`, `Não se aplica`
- `turn`: `Manhã`, `Tarde`, `Noite`

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/` | health check (usado pelo ALB) |
| `POST` | `/api/v1/auth/login` | login `{ "registration": "..." }`: retorna o usuário (com `id` e `professor`) ou 404 (vai para o cadastro) |
| `POST` | `/api/v1/users` | cadastro de aluno ou professor (409 se a matrícula já existe) |
| `GET` | `/api/v1/users?professor=&course=&turn=` | lista usuários em ordem alfabética, com `id`; `?professor=false` traz só alunos (professor view) |
| `GET` | `/api/v1/users/{id}` | busca o usuário pelo id |
| `PUT` | `/api/v1/users/{id}` | atualiza o cadastro (sem o campo `professor`, mantém o valor atual; 409 ao trocar aluno/professor de quem tem vínculo com disciplina) |
| `DELETE` | `/api/v1/users/{id}` | exclui o usuário, as presenças e os vínculos com disciplinas (204; 404 se não existir; 409 se for o único professor de alguma disciplina) |
| `GET` | `/api/v1/users/{id}/presences` | dashboard: `presences` (com disciplina, sala e horário), `subjects` (faltas por disciplina), `present_today` e `total_absences` |
| `POST` | `/api/v1/users/{id}/presences` | check-in do aluno `{ "subject_id": 1, "room": "Lab 04" }` (403 se não estiver vinculado à disciplina; 409 se já fez hoje nessa disciplina) |
| `DELETE` | `/api/v1/users/{id}/presences/{presence_id}` | exclui uma presença do usuário (204; 404 se não existir ou for de outro usuário) |
| `GET` | `/api/v1/subjects?user_id=` | lista disciplinas; com `user_id`, só as do professor ou aluno |
| `POST` | `/api/v1/subjects` | cria a disciplina `{ "name": "...", "professor_id": 1 }` e vincula o professor que criou |
| `GET` / `PUT` / `DELETE` | `/api/v1/subjects/{id}` | detalhe (com professores e alunos), renomear `{ "name": "..." }`, excluir (apaga vínculos e presenças da disciplina) |
| `POST` / `DELETE` | `/api/v1/subjects/{id}/professors[/{user_id}]` | vincula `{ "user_id": 1 }` / desvincula professor (422 se o usuário não for professor; 409 ao remover o último professor) |
| `POST` / `DELETE` | `/api/v1/subjects/{id}/students[/{user_id}]` | vincula `{ "user_id": 1 }` / desvincula aluno (422 se o usuário for professor; 409 se já vinculado) |
| `GET` | `/api/v1/subjects/{id}/attendance?date=AAAA-MM-DD` | chamada do dia (padrão: hoje): alunos já matriculados naquele dia (ou com registro nele), com presença, sala e horário |
| `POST` | `/api/v1/subjects/{id}/attendance` | professor registra presença já aprovada `{ "professor_id": 1, "student_id": 2, "room": "Lab 04" }` (403 se professor ou aluno não estiverem vinculados) |
| `PUT` | `/api/v1/subjects/{id}/attendance/{presence_id}/review` | professor aprova ou recusa um registro `{ "professor_id": 1, "status": "approved" \| "rejected" }`, de qualquer dia (403 se o professor não estiver vinculado; 404 se o registro não for da disciplina) |

**Disciplinas:** cada disciplina tem N professores e N alunos; um aluno pode estar em N disciplinas. Só aluno vinculado faz check-in na disciplina, e só professor vinculado registra a chamada dela (para alunos vinculados). A presença guarda **sala**, **disciplina** e **horário** (o momento do registro), e vale uma presença por aluno, por disciplina, por dia.

**Aprovação:** toda presença tem `status`. O check-in do aluno nasce `pending` (aguardando o professor); a presença marcada pelo professor na chamada nasce `approved`. Um professor vinculado à disciplina aprova (`approved`) ou recusa (`rejected`) o registro, e pode mudar a avaliação depois; ficam gravados `reviewed_by` e `reviewed_at`. Registro recusado continua no histórico e o aluno não pode reenviar na mesma disciplina no mesmo dia.

**Faltas:** são contadas por disciplina. Como não há calendário de aulas, um dia de aula da disciplina é qualquer dia (antes de hoje e depois da matrícula do aluno na disciplina) com pelo menos uma presença **aprovada** nela. Assim, o check-in de um aluno sozinho (pendente ou recusado) não cria falta para os colegas. Falta é um desses dias sem presença **aprovada** do aluno; presença **pendente** não conta como presença nem como falta até ser avaliada, e presença **recusada** conta como falta. O total do aluno é a soma das disciplinas. Professores não têm faltas: na listagem, `total_absences` e `status` vêm `null` para eles.

**Status (alunos na listagem):** `warning` se faltas > `ABSENCE_LIMIT` (padrão 5), senão `present` se tem presença aprovada hoje (em qualquer disciplina), senão `default`.

**Identificação:** não há login com senha; o `professor_id` da chamada vem no corpo da requisição. As telas do front só mostram ao professor as disciplinas dele, mas a API não verifica quem está chamando.

**Tabelas:** `users`, `subjects`, `subject_professors`, `subject_students` e `user_presences`. Bancos criados antes dessa mudança mantêm as tabelas antigas `students` e `presences`, que não são mais usadas (os dados não são migrados).

## Rodando com Docker

```bash
cd app
docker build -t fundamentos-nuvem-api .
docker run -p 8000:8000 fundamentos-nuvem-api
```

- API: <http://localhost:8000>
- Documentação interativa (Swagger): <http://localhost:8000/docs>

## Estrutura

```text
app/
├── main.py             # ponto de entrada (instância do FastAPI)
├── src/
│   ├── controllers/    # rotas/endpoints (APIRouter) + dependencies.py
│   ├── services/       # regras de negócio
│   ├── repositories/   # acesso ao banco de dados
│   ├── models/         # entidades do banco
│   ├── schemas/        # modelos Pydantic de entrada/saída
│   ├── core/           # configurações, fuso horário, exceções e logging
│   ├── database/       # conexão com o banco
│   └── middlewares/    # tratamento de erros
├── .env.example        # exemplo de variáveis de ambiente
├── requirements.txt
└── Dockerfile
```

Dentro de `controllers/`, `services/`, `repositories/`, `models/` e `schemas/` há uma subpasta por domínio: `users/`, `presences/` e `auth/`.

## Logs (CloudWatch)

A API escreve logs em JSON no stdout. Na AWS, o Docker envia o stdout para o CloudWatch Logs (driver `awslogs`), no Log Group `/classmate/<stack>/api`, com um stream por EC2 (`app-a`, `app-b`). O health check do ALB (`GET /`) não é logado.

Campo `event` de cada log:

| `event` | Quando |
| --- | --- |
| `http.request` | toda requisição (`method`, `path`, `status_code`) |
| `auth.login` | login (`user_id`, `registration`, `professor`) |
| `user.created` / `user.updated` / `user.deleted` | cadastro / atualização / exclusão de usuário |
| `subject.created` / `subject.updated` / `subject.deleted` | criação / renomeação / exclusão de disciplina |
| `subject.professor_added` / `subject.professor_removed` / `subject.student_added` / `subject.student_removed` | vínculos da disciplina (`subject_id`, `user_id`) |
| `presence.checked_in` / `presence.deleted` | check presence / exclusão de presença (`user_id`, `registration`, `room`) |
| `app.error` | erros esperados: 404, 409 (`status_code`, `path`) |
| `app.unhandled_error` | erro 500, com o traceback em `exception` |

Exemplos de consulta (CloudWatch Logs Insights, também usados no data source CloudWatch do Grafana):

```text
filter event = "presence.checked_in"
| stats count(*) as presencas by bin(1h)

filter event = "http.request"
| stats count(*) by status_code

filter level = "ERROR"
| fields @timestamp, path, message, exception
| sort @timestamp desc
```
