"""initial schema: users, tracked_products, product_snapshots

Revision ID: 0001_initial
Revises:
Create Date: 2026-06-26

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "tracked_products",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("wb_article", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=512), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "wb_article", name="uq_user_article"),
    )
    op.create_index(
        "ix_tracked_products_user_id", "tracked_products", ["user_id"]
    )
    op.create_index(
        "ix_tracked_products_wb_article", "tracked_products", ["wb_article"]
    )

    op.create_table(
        "product_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("price", sa.Float(), nullable=True),
        sa.Column("sale_price", sa.Float(), nullable=True),
        sa.Column("rating", sa.Float(), nullable=True),
        sa.Column("reviews_count", sa.Integer(), nullable=False),
        sa.Column("total_stock", sa.Integer(), nullable=False),
        sa.Column("sales_by_reviews", sa.Float(), nullable=True),
        sa.Column("sales_by_stock", sa.Float(), nullable=True),
        sa.Column("raw_stock_json", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(
            ["product_id"], ["tracked_products.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_product_snapshots_product_id", "product_snapshots", ["product_id"]
    )
    op.create_index(
        "ix_product_snapshots_captured_at", "product_snapshots", ["captured_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_product_snapshots_captured_at", table_name="product_snapshots")
    op.drop_index("ix_product_snapshots_product_id", table_name="product_snapshots")
    op.drop_table("product_snapshots")
    op.drop_index("ix_tracked_products_wb_article", table_name="tracked_products")
    op.drop_index("ix_tracked_products_user_id", table_name="tracked_products")
    op.drop_table("tracked_products")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
