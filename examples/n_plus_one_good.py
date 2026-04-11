"""Correct rewrites for each N+1 anti-pattern in n_plus_one_bad.py.

Each section fixes the matching section in that file.  The key strategies are:

* **Eager loading** (``selectinload`` / ``joinedload``) — let SQLAlchemy batch
  the related rows automatically.
* **JOIN** — collapse two queries into one.
* **IN-clause bulk fetch** — fetch all related rows in one query, then group
  them in Python.
* **Subquery / CTE** — push grouping into the database entirely.
"""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from .models import Address, Comment, Order, Post, Tag, User


# ---------------------------------------------------------------------------
# Fix for N+1-01  Basic for-loop  →  selectinload
# ---------------------------------------------------------------------------


def get_users_with_orders_good(session: Session) -> list[dict]:
    # One query: SELECT users + one batched SELECT orders
    users = session.execute(
        select(User).options(selectinload(User.orders))
    ).scalars().all()

    return [{"user": u, "orders": u.orders} for u in users]


# ---------------------------------------------------------------------------
# Fix for N+1-02  List comprehension  →  IN-clause bulk fetch
# ---------------------------------------------------------------------------


def get_order_counts_good(session: Session) -> list[int]:
    users = session.execute(select(User)).scalars().all()
    user_ids = [u.id for u in users]

    # One query for all orders
    all_orders = session.execute(
        select(Order).where(Order.user_id.in_(user_ids))
    ).scalars().all()

    counts: dict[int, int] = defaultdict(int)
    for order in all_orders:
        counts[order.user_id] += 1

    return [counts[u.id] for u in users]


# ---------------------------------------------------------------------------
# Fix for N+1-03  Helper function  →  pass pre-fetched data in
# ---------------------------------------------------------------------------
# Move the query out of the helper; pass already-loaded data instead.


def enrich_users_good(session: Session) -> list[dict]:
    users = session.execute(select(User)).scalars().all()
    user_ids = [u.id for u in users]

    addresses = session.execute(
        select(Address).where(Address.user_id.in_(user_ids))
    ).scalars().all()
    address_by_user: dict[int, Address] = {a.user_id: a for a in addresses}

    return [
        {"user": u, "address": address_by_user.get(u.id)}
        for u in users
    ]


# ---------------------------------------------------------------------------
# Fix for N+1-04  ORM lazy-loading  →  joinedload / selectinload
# ---------------------------------------------------------------------------


def print_posts_with_comments_good(session: Session) -> None:
    # comments are loaded in a single extra SELECT (selectinload)
    posts = session.execute(
        select(Post).options(selectinload(Post.comments))
    ).scalars().all()

    for post in posts:
        for comment in post.comments:  # no extra query — already loaded
            print(comment.body)


# ---------------------------------------------------------------------------
# Fix for N+1-05  Nested loops  →  nested selectinload
# ---------------------------------------------------------------------------


def nested_no_n_plus_one_good(session: Session) -> None:
    users = session.execute(
        select(User).options(
            selectinload(User.orders).selectinload(Order.tags)
        )
    ).scalars().all()

    for user in users:
        for order in user.orders:          # already loaded
            for tag in order.tags:         # already loaded
                _ = tag


# ---------------------------------------------------------------------------
# Fix for N+1-06  Generator / map  →  bulk IN fetch + dict lookup
# ---------------------------------------------------------------------------


def get_addresses_good(session: Session) -> list[Address | None]:
    users = session.execute(select(User)).scalars().all()
    user_ids = [u.id for u in users]

    rows = session.execute(
        select(Address).where(Address.user_id.in_(user_ids))
    ).scalars().all()
    by_user: dict[int, Address] = {r.user_id: r for r in rows}

    return [by_user.get(u.id) for u in users]


# ---------------------------------------------------------------------------
# Fix for N+1-07  Paginated outer + per-row inner  →  JOIN inside the page
# ---------------------------------------------------------------------------


def paginated_no_n_plus_one_good(session: Session, page_size: int = 100) -> None:
    offset = 0
    while True:
        # Fetch the whole page with its orders in one query via joinedload.
        batch = session.execute(
            select(User)
            .options(selectinload(User.orders))
            .order_by(User.id)
            .limit(page_size)
            .offset(offset)
        ).scalars().all()

        if not batch:
            break

        for user in batch:
            _ = user.orders  # already loaded — no extra query

        offset += page_size
