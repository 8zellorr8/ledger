# Coding guidelines

Binding rules for all code in this repository. API shape is covered by [API guidelines](api-guidelines.md); the step-by-step for a new feature is in [CONTRIBUTING](../CONTRIBUTING.md). Reviews check every change against them. Where a rule and the plan disagree, the rule wins unless the plan names the exception.

The goal is code a reviewer can read once and trust: each piece has one job, its name says what the job is, and the rules that protect money live in one place.

## 1. Layers

```mermaid
flowchart TB
    entry["entrypoints<br/>web app factory, CLI, config<br/>(composition root)"]
    api["api<br/>routers, request DTOs, HTTP errors,<br/>idempotency, pagination"]
    infra["infrastructure<br/>ORM rows, repositories,<br/>unit of work, engine"]
    services["services<br/>use cases, ports (Protocols), views"]
    domain["domain<br/>value objects, entities, rules,<br/>errors, events"]
    entry --> api & infra
    api --> services
    infra --> services
    services --> domain
```

| Package | Owns | Must not |
|---|---|---|
| `ledger.domain` | Value objects (`Money`, `Currency`), entities (`Account`, `Transaction`), rules (zero-sum, overdraft, reversal), error and event types | import anything else from `ledger`, FastAPI, SQLAlchemy or Pydantic |
| `ledger.services` | Use cases (`AccountService`, `PostingService`, …), ports (`UnitOfWork`, repository Protocols), views (Pydantic output models shared by API responses and events) | import `api`, `infrastructure`, FastAPI or SQLAlchemy |
| `ledger.infrastructure` | SQLAlchemy rows, repositories, `SqlAlchemyUnitOfWork`, engine | import `api` |
| `ledger.api` | Routers, request DTOs, mapping errors to HTTP, idempotency, pagination | import `infrastructure`, contain SQL or business rules |
| `ledger.entrypoints` | `create_app`, CLI, settings: the only place that wires concrete classes together | contain logic beyond wiring |

The direction is enforced in CI by `import-linter` (contracts in `pyproject.toml`). A failing contract fails the build.

## 2. Principles (SOLID, applied)

- **Single responsibility.** A class has one reason to change. `PostingService` posts transactions; it does not parse HTTP, build SQL or decide what is retried.
- **Open/closed.** New behavior is added by new classes that reuse existing ones. Hold capture (stage 2) is a new service that calls `PostingService.post`, not a new branch inside it.
- **Liskov.** A repository subclass keeps its base class contract: `get` returns `None` for another tenant's id, never raises.
- **Interface segregation.** Ports are small Protocols. A service receives the unit of work and uses only the repositories it needs.
- **Dependency inversion.** Services depend on Protocols in `services/ports.py`. Infrastructure implements them. `entrypoints` injects the concrete classes.

Composition over inheritance. Inheritance is used only for a real "is a" with shared behavior: the error hierarchy and the tenant-scoped repository base.

## 3. Patterns and where they are used

Use a pattern only for the problem it solves here. If a pattern would have one implementation and no test double, write the plain function instead.

| Pattern | Where | Problem it solves |
|---|---|---|
| Application Factory | `entrypoints/web.py: create_app()` | Tests build an app with their own settings; no import-time side effects beyond `app = create_app()` |
| Composition Root / Dependency Injection | `entrypoints/web.py`, `api/dependencies.py` | Concrete classes are chosen in one place; routers get services through `Depends` |
| Layered architecture (ports and adapters) | the packages above | Business rules are testable without HTTP or a database |
| Value Object | `domain/money.py`: `Money`, `Currency` | An amount never travels without its currency; invariants checked once in `__post_init__` |
| Entity | `domain/accounts.py: Account`, `domain/transactions.py: Transaction` | Identity plus the rules that belong to it (`Account.with_posted`, `Transaction.reversal_draft`) |
| Repository | `infrastructure/repositories/` | All SQL lives behind collection-like methods (`get`, `list_page`, `add`, `lock_many`) |
| Template Method | `infrastructure/repositories/base.py: TenantScopedRepository` | Tenant-scoped reads (`get`, `list_page`) written once; subclasses supply `_to_entity` and their own `add` |
| Data Mapper | repositories' `_to_entity` / `_to_row` | ORM rows never leak out of infrastructure; services see frozen domain objects |
| Unit of Work | `infrastructure/unit_of_work.py` | One database transaction per use case: commit or roll back everything together |
| Service Layer | `services/` | One method per use case; orchestrates entities and repositories |
| Command | the `operation` passed to `IdempotentExecutor.execute` | Idempotency wraps any write use case without knowing what it does |
| DTO | `api/schemas.py` (input), `services/views.py` (output) | Validation at the edge; one output shape for both API responses and event `data` |
| Domain Event + Unit of Work | `domain/events.py`; services call `uow.record(event, ctx=ctx)`, and `SqlAlchemyUnitOfWork.commit` writes every recorded event to the outbox in the same transaction | A change cannot commit without its event, and services never touch the outbox. A new feature adds an `EventType` and a `record` call, nothing else |
| Request Context (parameter object) | `services/context.py: RequestContext(tenant_id, api_key_id, request_id)` | Every use case gets who is acting and the correlation id explicitly, with no hidden globals. The audit field `created_by_key_id` comes from it |
| Test Data Builder | `tests/integration/builders.py`, `tests/unit/builders.py` | A test of a new feature states only what matters (`await a_wallet(tenant).with_balance(1000).create()`) |
| Strategy (stage 2–3) | `Clock` Protocol, webhook retry policy | Time and backoff are swappable in tests |

**Not used on purpose:**
- Singletons and module-level mutable state, except `app = create_app()` for uvicorn.
- Service locators and global registries.
- Abstract base classes with one subclass.
- Generic "manager", "helper" or "utils" modules.

## 4. CRUD

CRUD operations follow the same shape in every resource:

```
router (DTO in) → service method (domain in, domain out) → repository (rows) → view (DTO out)
```

| Resource | Create | Read / List | Update | Delete |
|---|---|---|---|---|
| Account | `AccountService.open` | `get`, `list_page`, `list_entries` | not offered: balances change only through transactions | not offered: an account with history is never deleted |
| Transaction | `PostingService.post`, `ReversalService.reverse` | `TransactionService.get` | **never**: append-only ([ADR 0002](decisions/0002-append-only-ledger.md)) | **never**: corrections are reversals |
| Webhook endpoint (stage 3) | `WebhookEndpointService.register` | `list_page` | — | `deactivate` (soft delete, keeps delivery history) |

The missing Update and Delete operations are deliberate: they are what makes it a ledger. Do not add them to "complete" CRUD.

Shared CRUD mechanics live in `TenantScopedRepository[RowT, EntityT]`:

| Method | Contract |
|---|---|
| `get(tenant_id, entity_id)` | returns the entity, or `None` if it does not exist or belongs to another tenant |
| `list_page(tenant_id, after, limit)` | ordered by id ascending; `after` is exclusive; returns up to `limit` items |
| `add(tenant_id, …)` | defined per repository (its input is a creation object such as `NewAccount` or `TransactionDraft`); inserts and flushes; translates constraint violations into domain errors |

## 5. Clean code rules

**Naming**
- Classes are nouns (`PostingService`), methods are verbs (`post`, `lock_many`), booleans read as questions (`allow_negative`, `is_replayed`).
- Names describe what something is for, not how it works: `available_balance`, not `bal2`.
- No abbreviations except `id`, `db`, `uow`, `dto`, `url`.
- One concept has one name everywhere: "posting" is creating a transaction; "entry" is one line of a transaction; "hold" is a reservation.

**Functions and classes**
- A function does one thing at one level of abstraction. Aim for ≤ 30 lines.
- At most 4 parameters. Group related ones into a value object or DTO (`ruff` enforces 5 as the hard limit).
- Cyclomatic complexity ≤ 10 (`ruff` C90).
- Keyword-only arguments (`*`) for anything a caller could swap by mistake (`tenant_id`, `account_id`).
- Return early instead of nesting. No flag arguments that switch behavior; write two functions.
- A module stays under about 200 lines; split by responsibility when it grows.

**Data**
- Domain objects are `@dataclass(frozen=True, slots=True)`. "Changing" one returns a new instance (`account.with_posted(delta)`).
- No magic values: limits are named constants next to their owner (`MAX_ENTRIES = 100` in `domain/transactions.py`).
- Money is always `Money` inside the domain; plain `int` only at the edges (DTOs, rows).
- Full type annotations; `mypy --strict` clean. `Any` only inside `JsonObject = dict[str, Any]` for user metadata.

**Errors**
- The domain raises subclasses of `LedgerError` with a code from [docs/errors.md](errors.md). The API maps the class to an HTTP status in one table (`api/errors.py`).
- Never return `None` or a sentinel to signal an error from a service. Repositories return `None` only for "not found" in `get`.
- Catch database exceptions only in repositories and translate them (`IntegrityError` on `uq_accounts_tenant_external_ref` → `BusinessRuleViolation("external_ref_taken")`).
- No bare `except`, no `except Exception: pass`. Anything unexpected reaches the 500 handler and is logged with its traceback.

**Transactions and events**
- Only the owner of a unit of work commits: the idempotency executor for writes. Reads open a unit of work and never commit. Services and repositories never call `commit`.
- SQL lives only in `infrastructure/repositories/`.
- Services announce changes with `uow.record(event, ctx=ctx)` and never call the outbox repository. A rolled-back unit of work drops its recorded events.

**Context, audit and logging**
- A use case's first parameter is `ctx: RequestContext`; the tenant comes from `ctx.tenant_id`, never from a separate argument. Repositories receive plain values (`tenant_id`, `created_by_key_id`), not the context.
- Objects created through the API store `created_by_key_id = ctx.api_key_id`. The CLI and background jobs use `RequestContext.system(tenant_id)`, which sets `api_key_id = None`.
- Log with `logger = logging.getLogger(__name__)` and structured fields (`logger.info("transaction posted", extra={"transaction_id": ...})`). Output is one JSON object per line with `request_id` added automatically.
- Never log API keys, webhook secrets, `Authorization` headers or request bodies. No `print`.

**Comments and docstrings**
- Every public class and public method has a one-line docstring saying what it is for.
- Comments explain **why** (a lock order, a constraint, a trade-off), never what the next line does.
- A known limitation is marked `# shortcut: <limit>, <when to upgrade>`.

## 6. Tests

- **Unit tests** (`tests/unit/`) cover the domain and pure functions: no database, no HTTP, run in milliseconds.
- **Integration tests** (`tests/integration/`) go through the HTTP API against real PostgreSQL. No mocks of the database or of our own classes.
- One behavior per test, named `test_<behavior>` (`test_insufficient_funds_writes_nothing`).
- Arrange, Act, Assert, separated by blank lines.
- Test data comes from builders, not copy-pasted request bodies:
  - integration tests use `tests/integration/builders.py`, for example `await a_wallet(tenant).with_balance(1000).create()` or `await a_transfer(tenant).debit(a, 500).credit(b, 500).post()`;
  - unit tests use `tests/unit/builders.py`, for example `an_account(posted_balance=100)`.
  
  A builder has defaults for everything, so a test only names what it checks.
- Every bug fix starts with a failing test that reproduces it.

## 7. Enforced automatically

| Check | Tool | Where |
|---|---|---|
| Layer direction | `import-linter` (`lint-imports`) | CI, pre-commit |
| Style, naming, complexity, argument count, simplifications | `ruff` rules `E, F, I, UP, B, ASYNC, SIM, RET, N, C90, PLR, ARG` | CI, pre-commit |
| Types | `mypy --strict` | CI, pre-commit |
| Coverage ≥ 85% | `pytest --cov` | CI |
| API matches the contract | `tests/integration/test_openapi_contract.py` | CI |

Everything else in this document is checked in review.
