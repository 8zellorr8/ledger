"""Core schema: tenants, accounts, append-only ledger and DB-level invariants.

Revision ID: 0001
Revises:
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

# Raw DDL keeps constraint names, the trigger and GRANTs exactly as ADR 0002 states them.
UPGRADE_SQL = """
CREATE TABLE tenants (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE api_keys (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    prefix text NOT NULL UNIQUE,
    key_hash text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz
);

CREATE TABLE accounts (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    external_ref text,
    currency char(3) NOT NULL,
    allow_negative boolean NOT NULL DEFAULT false,
    posted_balance bigint NOT NULL DEFAULT 0,
    held_amount bigint NOT NULL DEFAULT 0,
    metadata jsonb NOT NULL DEFAULT '{}',
    created_by_key_id uuid REFERENCES api_keys(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_accounts_tenant_external_ref UNIQUE (tenant_id, external_ref),
    CONSTRAINT uq_accounts_id_tenant_currency UNIQUE (id, tenant_id, currency),
    CONSTRAINT ck_accounts_held_non_negative CHECK (held_amount >= 0),
    CONSTRAINT ck_accounts_available_non_negative
        CHECK (allow_negative OR posted_balance - held_amount >= 0)
);

CREATE TABLE transactions (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL REFERENCES tenants(id),
    kind text NOT NULL,
    reverses_id uuid REFERENCES transactions(id),
    description text,
    metadata jsonb NOT NULL DEFAULT '{}',
    created_by_key_id uuid REFERENCES api_keys(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_transactions_kind CHECK (kind IN ('transfer', 'hold_capture', 'reversal')),
    CONSTRAINT uq_transactions_reverses_id UNIQUE (reverses_id)
);

CREATE TABLE entries (
    id bigserial PRIMARY KEY,
    tenant_id uuid NOT NULL,
    transaction_id uuid NOT NULL REFERENCES transactions(id),
    account_id uuid NOT NULL,
    amount bigint NOT NULL,
    currency char(3) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_entries_amount_non_zero CHECK (amount <> 0),
    -- Composite FK: an entry can only hit an account of its own tenant and currency.
    CONSTRAINT fk_entries_account_tenant_currency FOREIGN KEY (account_id, tenant_id, currency)
        REFERENCES accounts(id, tenant_id, currency)
);
CREATE INDEX ix_entries_account_id_id ON entries (account_id, id);
CREATE INDEX ix_entries_transaction_id ON entries (transaction_id);

CREATE TABLE idempotency_keys (
    tenant_id uuid NOT NULL,
    key text NOT NULL,
    request_hash text NOT NULL,
    response_status integer,
    response_body jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, key)
);

CREATE TABLE outbox (
    id bigserial PRIMARY KEY,
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL UNIQUE,
    event_type text NOT NULL,
    payload jsonb NOT NULL,
    request_id text,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);
CREATE INDEX ix_outbox_unpublished ON outbox (id) WHERE published_at IS NULL;

CREATE FUNCTION ledger_check_transaction_balanced() RETURNS trigger AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM entries
        WHERE transaction_id = NEW.transaction_id
        GROUP BY currency
        HAVING SUM(amount) <> 0
    ) THEN
        RAISE EXCEPTION 'unbalanced transaction %', NEW.transaction_id;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER entries_balanced
    AFTER INSERT ON entries
    DEFERRABLE INITIALLY DEFERRED
    FOR EACH ROW EXECUTE FUNCTION ledger_check_transaction_balanced();

GRANT SELECT, INSERT ON transactions, entries TO ledger_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON tenants, api_keys, accounts, idempotency_keys, outbox TO ledger_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO ledger_app;
"""

DOWNGRADE_SQL = """
DROP TRIGGER entries_balanced ON entries;
DROP FUNCTION ledger_check_transaction_balanced();
DROP TABLE outbox, idempotency_keys, entries, transactions, accounts, api_keys, tenants;
"""


def upgrade() -> None:
    """Create the core schema."""
    for statement in _split(UPGRADE_SQL):
        op.execute(statement)


def downgrade() -> None:
    """Drop the core schema."""
    for statement in _split(DOWNGRADE_SQL):
        op.execute(statement)


def _split(script: str) -> list[str]:
    # asyncpg rejects multi-statement strings; the only ';' inside a body is the plpgsql function.
    function_start = script.find("CREATE FUNCTION")
    if function_start == -1:
        return [s.strip() for s in script.split(";") if s.strip()]
    function_end = script.index("$$ LANGUAGE plpgsql;") + len("$$ LANGUAGE plpgsql;")
    return (
        _split(script[:function_start])
        + [script[function_start:function_end].rstrip(";")]
        + _split(script[function_end:])
    )
