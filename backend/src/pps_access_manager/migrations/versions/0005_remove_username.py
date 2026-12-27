"""remove usernames, users log in with their email"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_users_username", "users")
    op.drop_column("users", "username")


def downgrade() -> None:
    # The old names are gone. The ID is unique and fits, so it takes their place.
    op.add_column("users", sa.Column("username", sa.String(64)))
    op.execute("UPDATE users SET username = CAST(id AS VARCHAR(64))")
    with op.batch_alter_table("users") as users:
        users.alter_column("username", existing_type=sa.String(64), nullable=False)
    op.create_index("ix_users_username", "users", ["username"], unique=True)
