# Approval Service

Backend сервис согласования контента перед публикацией. Принимает заявки на согласование и фиксирует итоговое решение (approve/reject/cancel).

## Быстрый старт

```bash
# Установка зависимостей
pip install -r requirements-dev.txt

# Запуск
uvicorn app.main:app --reload --port 8000

# Сервис будет доступен на http://localhost:8000
```

## Docker

```bash
docker-compose up --build
```

## API

### Auth

Все запросы (кроме `/health` и `/ready`) требуют заголовки:

| Header | Описание | Пример |
|--------|----------|--------|
| `X-Workspace-ID` | ID рабочего пространства | `ws_1` |
| `X-User-ID` | ID пользователя | `usr_1` |
| `X-Actions` | Разрешённые действия (через запятую) | `approval:read,approval:create` |

**Действия:**

| Действие | Где используется |
|----------|-----------------|
| `approval:read` | GET endpoints |
| `approval:create` | POST создание заявки |
| `approval:decide` | POST approve/reject |
| `approval:cancel` | POST cancel |

### Endpoints

#### Health
```bash
curl http://localhost:8000/health
# {"status": "ok"}

curl http://localhost:8000/ready
# {"status": "ok"}
```

#### Создание заявки
```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests \
  -H "Content-Type: application/json" \
  -H "X-Workspace-ID: ws_1" \
  -H "X-User-ID: usr_1" \
  -H "X-Actions: approval:create" \
  -H "Idempotency-Key: unique-key-123" \
  -d '{
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_1", "usr_2"]
  }'
```

#### Список заявок
```bash
curl "http://localhost:8000/api/v1/workspaces/ws_1/approval-requests?offset=0&limit=20" \
  -H "X-Workspace-ID: ws_1" \
  -H "X-User-ID: usr_1" \
  -H "X-Actions: approval:read"
```

#### Получить заявку
```bash
curl http://localhost:8000/api/v1/workspaces/ws_1/approval-requests/{request_id} \
  -H "X-Workspace-ID: ws_1" \
  -H "X-User-ID: usr_1" \
  -H "X-Actions: approval:read"
```

#### Согласовать
```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests/{request_id}/approve \
  -H "Content-Type: application/json" \
  -H "X-Workspace-ID: ws_1" \
  -H "X-User-ID: usr_2" \
  -H "X-Actions: approval:decide" \
  -d '{"comment": "Approved"}'
```

#### Отклонить
```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests/{request_id}/reject \
  -H "Content-Type: application/json" \
  -H "X-Workspace-ID: ws_1" \
  -H "X-User-ID: usr_2" \
  -H "X-Actions: approval:decide" \
  -d '{"reason": "Brand tone is wrong"}'
```

#### Отменить
```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests/{request_id}/cancel \
  -H "Content-Type: application/json" \
  -H "X-Workspace-ID: ws_1" \
  -H "X-User-ID: usr_1" \
  -H "X-Actions: approval:cancel" \
  -d '{"reason": "Draft was removed"}'
```

### Idempotency

POST запросы поддерживают заголовок `Idempotency-Key`. Повторный запрос с тем же ключом возвращает предыдущий результат без создания дубля.

## Тесты

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```
