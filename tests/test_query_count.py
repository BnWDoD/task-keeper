from contextlib import contextmanager

from sqlalchemy import event

from app.models import Tag, Task

TAG_NAMES = ["업무", "개인", "긴급"]


@contextmanager
def count_queries(engine):
    """블록 안에서 실행된 SQL 쿼리 수를 셉니다."""
    queries: list[str] = []

    def _record(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", _record)
    try:
        yield queries
    finally:
        event.remove(engine, "before_cursor_execute", _record)


def seed_tasks(db_session, count: int) -> None:
    tags = [Tag(name=name) for name in TAG_NAMES]
    db_session.add_all(tags)
    for i in range(count):
        db_session.add(Task(title=f"할 일 {i + 1}", tags=tags[: i % len(tags) + 1]))
    db_session.commit()
    # 세션에 이미 로딩된 태그가 남아 있으면 N+1이 가려지므로 비웁니다.
    db_session.expunge_all()


def test_list_tasks_query_count_does_not_grow_with_tasks(client, db_session):
    seed_tasks(db_session, count=20)

    with count_queries(db_session.get_bind()) as queries:
        res = client.get("/tasks")

    assert res.status_code == 200
    tasks = res.json()
    assert len(tasks) == 20
    assert all(task["tags"] for task in tasks)
    # 할 일 조회 1번 + 태그 일괄 조회(selectinload) 1번. N+1이면 21번이 됩니다.
    assert len(queries) <= 2, f"쿼리 {len(queries)}번 실행됨:\n" + "\n".join(queries)
