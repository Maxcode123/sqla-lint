"""N+1 query anti-patterns.

Each section is a self-contained example showing a different way an N+1 can
appear in SQLAlchemy code.  These files are intended as test fixtures for the
SQLA008 rule.

The canonical N+1 shape is:

    outer = session.execute(select(A)).scalars().all()   # 1 query
    for a in outer:
        session.execute(select(B).where(B.a_id == a.id)) # N queries

Every example below is a variation on that shape.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Address, Comment, Order, Post, Tag, User


# ---------------------------------------------------------------------------
# N+1-01  Basic for-loop
# ---------------------------------------------------------------------------
# The textbook case: one query to fetch a collection, then one query per row
# inside a loop to fetch a related object.


def get_users_with_orders_bad(session: Session) -> list[dict]:  # type: ignore[return]
    users = session.execute(select(User)).scalars().all()  # 1 query

    result = []
    for user in users:  # N+1 starts here
        orders = session.execute(  # ← 1 query per user
            select(Order).where(Order.user_id == user.id)
        ).scalars().all()
        result.append({"user": user, "orders": orders})


# ---------------------------------------------------------------------------
# N+1-02  List comprehension
# ---------------------------------------------------------------------------
# The same problem written as a comprehension — easy to miss.


def get_order_counts_bad(session: Session) -> list[int]:
    users = session.execute(select(User)).scalars().all()  # 1 query

    return [
        session.execute(  # ← 1 query per user
            select(Order).where(Order.user_id == user.id)
        ).scalars().all().__len__()
        for user in users
    ]


# ---------------------------------------------------------------------------
# N+1-03  Helper function called inside a loop
# ---------------------------------------------------------------------------
# The query is hidden inside a helper.  Static tools must follow the call.


def _fetch_address(session: Session, user_id: int) -> Address | None:
    return session.execute(  # ← the hidden query
        select(Address).where(Address.user_id == user_id)
    ).scalar_one_or_none()


def enrich_users_bad(session: Session) -> list[dict]:  # type: ignore[return]
    users = session.execute(select(User)).scalars().all()  # 1 query
    for user in users:
        address = _fetch_address(session, user.id)  # N calls → N queries
        _ = address


# ---------------------------------------------------------------------------
# N+1-04  ORM lazy-loading inside a loop
# ---------------------------------------------------------------------------
# Accessing an unloaded relationship attribute triggers a SELECT per access.


def print_posts_with_comments_bad(session: Session) -> None:
    posts = session.execute(select(Post)).scalars().all()  # 1 query

    for post in posts:
        # post.comments is a lazy relationship — each access fires a query.
        for comment in post.comments:  # ← N lazy-load queries
            print(comment.body)


# ---------------------------------------------------------------------------
# N+1-05  Nested loops
# ---------------------------------------------------------------------------
# Two levels of nesting produce O(N*M) queries.


def nested_n_plus_one_bad(session: Session) -> None:
    users = session.execute(select(User)).scalars().all()  # 1

    for user in users:
        orders = session.execute(  # N queries
            select(Order).where(Order.user_id == user.id)
        ).scalars().all()

        for order in orders:
            tags = session.execute(  # N*M queries
                select(Tag).where(Tag.order_id == order.id)
            ).scalars().all()
            _ = tags


# ---------------------------------------------------------------------------
# N+1-06  Generator / map
# ---------------------------------------------------------------------------
# map() and generator expressions hide the loop just as well.


def get_addresses_bad(session: Session) -> list[Address | None]:
    users = session.execute(select(User)).scalars().all()

    return list(
        map(
            lambda u: session.execute(  # ← 1 query per user inside map
                select(Address).where(Address.user_id == u.id)
            ).scalar_one_or_none(),
            users,
        )
    )


# ---------------------------------------------------------------------------
# N+1-07  Paginated outer query + per-row inner query
# ---------------------------------------------------------------------------
# Pagination reduces the *outer* batch size but the inner queries still add up.


def paginated_n_plus_one_bad(session: Session, page_size: int = 100) -> None:
    offset = 0
    while True:
        batch = session.execute(
            select(User).limit(page_size).offset(offset)
        ).scalars().all()

        if not batch:
            break

        for user in batch:
            session.execute(  # ← still N queries per page
                select(Order).where(Order.user_id == user.id)
            ).scalars().all()

        offset += page_size
