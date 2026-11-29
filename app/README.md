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

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/` | health check (usado pelo ALB) |
| `POST` | `/api/v1/auth/login` | login `{ "registration": "..." }`: retorna o usuário (com `id` e `professor`) ou 404 (vai para o cadastro) |
| `POST` | `/api/v1/users` | cadastro de aluno ou professor (409 se a matrícula já existe) |
| `GET` | `/api/v1/users?professor=&course=&turn=` | lista usuários em ordem alfabética, com `id`; `?professor=false` traz só alunos (professor view) |
| `GET` | `/api/v1/users/{id}` | busca o usuário pelo id |
| `PUT` | `/api/v1/users/{id}` | atualiza o cadastro (sem o campo `professor`, mantém o valor atual) |
| `DELETE` | `/api/v1/users/{id}` | exclui o usuário e todas as presenças dele (204; 404 se não existir) |
| `GET` | `/api/v1/users/{id}/presences` | dashboard: `presences`, `absences` (datas), `present_today` e `total_absences` |
| `POST` | `/api/v1/users/{id}/presences` | check presence `{ "room": "Lab 04" }` (409 se já fez hoje) |
| `DELETE` | `/api/v1/users/{id}/presences/{presence_id}` | exclui uma presença do usuário (204; 404 se não existir ou for de outro usuário) |

**Faltas:** como não há calendário de aulas, um dia de aula é qualquer dia (antes de hoje e depois do cadastro do aluno) em que alguém do mesmo curso e turno fez presença. Falta é um desses dias sem presença do aluno. Professores não têm faltas: na listagem, `total_absences` e `status` vêm `null` para eles.

**Status (alunos na listagem):** `warning` se faltas > `ABSENCE_LIMIT` (padrão 5), senão `present` se fez presença hoje, senão `default`.

**Tabelas:** `users` e `user_presences`. Bancos criados antes dessa mudança mantêm as tabelas antigas `students` e `presences`, que não são mais usadas (os dados não são migrados).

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
