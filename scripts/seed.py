import json

from sqlalchemy import text

from app.db.database import SessionLocal


def get_or_create_tenant(db, name: str) -> int:
    result = db.execute(text("SELECT id FROM tenants WHERE name = :name"), {"name": name})
    row = result.fetchone()
    if row:
        return row.id

    result = db.execute(
        text("INSERT INTO tenants(name) VALUES(:name) RETURNING id"),
        {"name": name},
    )
    return result.fetchone().id


def get_or_create_named_resource(db, table: str, tenant_id: int, name: str) -> int:
    result = db.execute(
        text(f"SELECT id FROM {table} WHERE tenant_id = :tenant_id AND name = :name"),
        {"tenant_id": tenant_id, "name": name},
    )
    row = result.fetchone()
    if row:
        return row.id

    result = db.execute(
        text(f"""
        INSERT INTO {table}(tenant_id, name)
        VALUES(:tenant_id, :name)
        RETURNING id
        """),
        {"tenant_id": tenant_id, "name": name},
    )
    return result.fetchone().id


def get_or_create_rule(db, tenant_id: int, name: str, conditions: dict, enabled: bool = True) -> int:
    result = db.execute(
        text("SELECT id FROM rules WHERE tenant_id = :tenant_id AND name = :name"),
        {"tenant_id": tenant_id, "name": name},
    )
    row = result.fetchone()
    if row:
        return row.id

    result = db.execute(
        text("""
        INSERT INTO rules(tenant_id, name, conditions, enabled)
        VALUES(:tenant_id, :name, CAST(:conditions AS JSONB), :enabled)
        RETURNING id
        """),
        {
            "tenant_id": tenant_id,
            "name": name,
            "conditions": json.dumps(conditions),
            "enabled": enabled,
        },
    )
    return result.fetchone().id


def get_or_create_document(db, tenant_id: int, title: str, content: str, category_id: int) -> int:
    result = db.execute(
        text("""
        SELECT id
        FROM documents
        WHERE tenant_id = :tenant_id AND title = :title
        """),
        {"tenant_id": tenant_id, "title": title},
    )
    row = result.fetchone()
    if row:
        return row.id

    result = db.execute(
        text("""
        INSERT INTO documents(tenant_id, title, content, category_id, status)
        VALUES(:tenant_id, :title, :content, :category_id, 'pending')
        RETURNING id
        """),
        {
            "tenant_id": tenant_id,
            "title": title,
            "content": content,
            "category_id": category_id,
        },
    )
    document_id = result.fetchone().id
    db.execute(
        text("""
        INSERT INTO jobs(document_id, status, retry_count)
        VALUES(:document_id, 'pending', 0)
        """),
        {"document_id": document_id},
    )
    return document_id


def seed():
    db = SessionLocal()
    try:
        tenant_one = get_or_create_tenant(db, "Acme Finance")
        tenant_two = get_or_create_tenant(db, "Nimbus Legal")

        finance_category = get_or_create_named_resource(db, "categories", tenant_one, "Finance")
        legal_category = get_or_create_named_resource(db, "categories", tenant_two, "Legal")

        get_or_create_named_resource(db, "tags", tenant_one, "invoice")
        get_or_create_named_resource(db, "tags", tenant_one, "urgent")
        get_or_create_named_resource(db, "tags", tenant_two, "contract")

        get_or_create_rule(
            db,
            tenant_one,
            "Invoice title contains invoice",
            {"field": "title", "operator": "contains", "value": "invoice"},
        )
        get_or_create_rule(
            db,
            tenant_two,
            "Contract title contains contract",
            {"field": "title", "operator": "contains", "value": "contract"},
        )

        get_or_create_document(
            db,
            tenant_one,
            "April Invoice",
            "Invoice for April platform services.",
            finance_category,
        )
        get_or_create_document(
            db,
            tenant_two,
            "Vendor Contract",
            "Contract terms for the vendor knowledge base.",
            legal_category,
        )

        db.commit()
        print("Seed data created successfully.")
        print(f"Tenant IDs: {tenant_one}, {tenant_two}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
