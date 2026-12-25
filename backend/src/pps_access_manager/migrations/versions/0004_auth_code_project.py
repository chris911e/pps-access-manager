"""tie auth codes to projects"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _recreate_auth_codes(*extra_columns: sa.Column) -> None:
    # Codes live for a minute, so there is nothing worth keeping.
    op.drop_table("auth_codes")
    op.create_table(
        "auth_codes",
        sa.Column("code_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        *extra_columns,
        sa.Column("redirect_uri", sa.String(2048), nullable=False),
        sa.Column("code_challenge", sa.String(43), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_auth_codes_user_id", "auth_codes", ["user_id"])


def upgrade() -> None:
    _recreate_auth_codes(
        sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id"), nullable=False)
    )
    op.create_index("ix_auth_codes_project_id", "auth_codes", ["project_id"])


def downgrade() -> None:
    _recreate_auth_codes()
