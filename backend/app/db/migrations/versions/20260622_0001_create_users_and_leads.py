"""Create users and leads tables with pgvector support.

Revision ID: 20260622_0001
Revises:
Create Date: 2026-06-22 00:00:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20260622_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    user_role_type = postgresql.ENUM("admin", "sales_agent", "reviewer", name="user_role")
    lead_status_type = postgresql.ENUM(
        "new",
        "qualified",
        "contacted",
        "follow_up",
        "meeting_booked",
        "converted",
        "lost",
        "do_not_contact",
        name="lead_status",
    )
    bind = op.get_bind()
    user_role_type.create(bind, checkfirst=True)
    lead_status_type.create(bind, checkfirst=True)
    user_role = postgresql.ENUM(
        "admin", "sales_agent", "reviewer", name="user_role", create_type=False
    )
    lead_status = postgresql.ENUM(
        "new",
        "qualified",
        "contacted",
        "follow_up",
        "meeting_booked",
        "converted",
        "lost",
        "do_not_contact",
        name="lead_status",
        create_type=False,
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False, server_default=sa.text("'sales_agent'")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "leads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("contact_name", sa.String(length=200), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("phone", sa.String(length=50), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column("industry", sa.String(length=120), nullable=True),
        sa.Column("location", sa.String(length=160), nullable=True),
        sa.Column("employee_count", sa.Integer(), nullable=True),
        sa.Column("annual_revenue_range", sa.String(length=100), nullable=True),
        sa.Column("lead_source", sa.String(length=120), nullable=True),
        sa.Column("status", lead_status, nullable=False, server_default=sa.text("'new'")),
        sa.Column("owner_id", sa.Uuid(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_do_not_contact", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    for column in (
        "company_name",
        "contact_name",
        "email",
        "industry",
        "location",
        "owner_id",
        "status",
    ):
        op.create_index(f"ix_leads_{column}", "leads", [column], unique=False)


def downgrade() -> None:
    op.drop_table("leads")
    op.drop_table("users")
    bind = op.get_bind()
    postgresql.ENUM(name="lead_status").drop(bind, checkfirst=True)
    postgresql.ENUM(name="user_role").drop(bind, checkfirst=True)
