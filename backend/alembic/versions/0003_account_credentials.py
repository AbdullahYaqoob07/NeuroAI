"""Split account names and add hashed passwords."""

import sqlalchemy as sa

from alembic import op

revision = "0003_account_credentials"
down_revision = "0002_neuroai_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("first_name", sa.Text()), schema="neuroai")
    op.add_column("users", sa.Column("last_name", sa.Text()), schema="neuroai")
    op.add_column("users", sa.Column("password_hash", sa.Text()), schema="neuroai")
    op.execute(r"""
        UPDATE neuroai.users
        SET first_name = split_part(btrim(full_name), ' ', 1),
            last_name = ltrim(substr(btrim(full_name),
                                     length(split_part(btrim(full_name), ' ', 1)) + 1))
    """)
    op.alter_column("users", "first_name", nullable=False, schema="neuroai")
    op.alter_column("users", "last_name", nullable=False, schema="neuroai")
    op.create_check_constraint(
        op.f("users_first_name_length_check"), "users",
        "char_length(btrim(first_name)) BETWEEN 1 AND 120", schema="neuroai",
    )
    op.create_check_constraint(
        op.f("users_last_name_length_check"), "users",
        "char_length(btrim(last_name)) <= 120", schema="neuroai",
    )
    op.drop_column("users", "full_name", schema="neuroai")


def downgrade() -> None:
    op.add_column("users", sa.Column("full_name", sa.Text()), schema="neuroai")
    op.execute("""
        UPDATE neuroai.users
        SET full_name = left(rtrim(first_name || ' ' || last_name), 120)
    """)
    op.alter_column("users", "full_name", nullable=False, schema="neuroai")
    op.create_check_constraint(
        op.f("users_full_name_length_check"), "users",
        "char_length(btrim(full_name)) BETWEEN 1 AND 120", schema="neuroai",
    )
    for column in ("password_hash", "last_name", "first_name"):
        op.drop_column("users", column, schema="neuroai")
