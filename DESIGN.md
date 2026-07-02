# DESIGN.md — Approval Service

## Модель данных

```
approval_requests
├── id: UUID (PK)
├── workspace_id: string (indexed)
├── source_type: enum(publication, scenario, edit, external)
├── source_id: string
├── title: string
├── description: text (nullable)
├── status: enum(pending, approved, rejected, cancelled)
├── idempotency_key: string (unique, nullable)
├── created_by: string
├── created_at: datetime
├── updated_at: datetime
└── reviewers: [ApprovalReviewer]
    decisions: [ApprovalDecision]

approval_reviewers
├── id: UUID (PK)
├── request_id: FK → approval_requests.id
├── user_id: string
└── created_at: datetime

approval_decisions
├── id: UUID (PK)
├── request_id: FK → approval_requests.id
├── decision: enum(approve, reject, cancel)
├── user_id: string
├── comment: text (nullable)
├── reason: text (nullable)
├── idempotency_key: string (unique, nullable)
└── created_at: datetime
```

### Комментарии

- `sourceType`, `sourceId`, `reviewerUserIds` — внешние идентификаторы. Сервис не хранит связанные сущности, только ссылки.
- Статусы `approved`, `rejected`, `cancelled` — финальные. После финального решения заявка не может быть изменена.
- Каждое решение (approve/reject/cancel) сохраняется как отдельная запись в `approval_decisions` — полный audit trail.

## Границы сервиса

Сервис отвечает только за процесс согласования. Соседние сервисы (публикации, сценарии, пользователи, workspace) передаются как внешние идентификаторы и не реализуются.

## Обработка повторов (Idempotency)

- POST endpoints поддерживают заголовок `Idempotency-Key`.
- При создании: если запись с таким ключом уже существует в workspace, возвращается существующая (200 вместо 201).
- При принятии решения: если решение с таким ключом уже существует, возвращается текущее состояние заявки.

Ключ хранится в колонке `idempotency_key` с unique constraint. Конфликт на уровне БД исключает race condition.

## События / Интеграции

Сервис публикует события через встроенный `EventPublisher` (in-memory, подписчики регистрируются на старте):

- `approval_request.created`
- `approval_request.approved`
- `approval_request.rejected`
- `approval_request.cancelled`

Архитектура позволяет заменить in-memory publisher на брокер сообщений (Kafka, RabbitMQ, Redis Streams) без изменения бизнес-логики — достаточно реализовать интерфейс с тем же методом `publish(event_type, payload)`.

Из событий и логов исключаются секреты, токены, email, storage keys и provider URLs (фильтр `sensitive_keys`).

## Безопасность

- Auth-заглушка через заголовки `X-Workspace-ID`, `X-User-ID`, `X-Actions`.
- Workspace изолированы: все запросы к данным фильтруются по `workspace_id` из заголовка.
- Действия проверяются через `require_action()` на каждом endpoint.

## Известные компромиссы

1. **SQLite в продакшене** — для локального запуска используется SQLite. Для продакшена рекомендуется PostgreSQL (миграции совместимы — используются строковые enum вместо нативных).

2. **Auth-заглушка** — нет реальной аутентификации. В проде заменить на JWT/OAuth с валидацией прав пользователя в workspace.

3. **In-memory events** — нет гарантии доставки при падении сервиса. При интеграции с брокером сообщений добавить at-least-once delivery и dead letter queue.

4. **Плоская таблица решений** — все решения (approve/reject/cancel) в одной таблице. Для большого объёма можно разделить по типу решения или партиционировать.

5. **Sync SQLAlchemy** — для простоты используется синхронный SQLAlchemy. Для высоких нагрузок перейти на async с aiosqlite/asyncpg.

6. **`Base.metadata.create_all` на старте** — для dev-режима. В проде использовать `alembic upgrade head`.
