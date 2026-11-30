"""Consented browser and future verified telephone profiles."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0002_profiles"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("profiles",
        sa.Column("user_id", sa.String(64), primary_key=True),
        sa.Column("phone_identifier", sa.String(64), unique=True),
        sa.Column("name", sa.String(80)),
        sa.Column("language", sa.String(12)),
        sa.Column("locality", sa.String(80)),
        sa.Column("keywords", ARRAY(sa.String(32)), nullable=False),
        sa.Column("consent", sa.Boolean(), nullable=False),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("cardinality(keywords) <= 20 AND consent", name="approved_profile"))


def downgrade():
    op.drop_table("profiles")
