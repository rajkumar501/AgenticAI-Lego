"""Data pipeline tools - database queries, ETL, transformations."""

from __future__ import annotations

import json

from agentforge.tools.base import ToolExecutionError
from agentforge.tools.registry import tool


@tool(name="query_postgres", category="enterprise", timeout=30)
async def query_postgres(
    query: str,
    host: str = "localhost",
    port: int = 5432,
    database: str = "",
    user: str = "",
    password: str = "",
    max_rows: int = 100,
) -> str:
    """Execute a SQL query against PostgreSQL.

    Args:
        query: SQL query to execute
        host: Database host
        port: Database port
        database: Database name
        user: Username
        password: Password
        max_rows: Maximum rows to return
    """
    try:
        import asyncpg
    except ImportError:
        raise ToolExecutionError("asyncpg not installed. Run: pip install agentforge[enterprise]")

    conn = await asyncpg.connect(
        host=host, port=port, database=database, user=user, password=password
    )
    try:
        rows = await conn.fetch(query)
        if not rows:
            return "(no results)"

        # Format as table
        columns = list(rows[0].keys())
        lines = ["\t".join(columns)]
        for row in rows[:max_rows]:
            lines.append("\t".join(str(row[col]) for col in columns))
        if len(rows) > max_rows:
            lines.append(f"... ({len(rows) - max_rows} more rows)")

        return "\n".join(lines)
    finally:
        await conn.close()


@tool(name="query_mysql", category="enterprise", timeout=30)
async def query_mysql(
    query: str,
    host: str = "localhost",
    port: int = 3306,
    database: str = "",
    user: str = "",
    password: str = "",
    max_rows: int = 100,
) -> str:
    """Execute a SQL query against MySQL/MariaDB.

    Args:
        query: SQL query to execute
        host: Database host
        port: Database port
        database: Database name
        user: Username
        password: Password
        max_rows: Maximum rows to return
    """
    try:
        import aiomysql
    except ImportError:
        raise ToolExecutionError("aiomysql not installed. Run: pip install agentforge[enterprise]")

    conn = await aiomysql.connect(
        host=host, port=port, db=database, user=user, password=password
    )
    try:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(query)
            rows = await cur.fetchmany(max_rows)
            if not rows:
                return "(no results)"

            columns = list(rows[0].keys())
            lines = ["\t".join(columns)]
            for row in rows:
                lines.append("\t".join(str(row[col]) for col in columns))

            total = cur.rowcount
            if total > max_rows:
                lines.append(f"... ({total - max_rows} more rows)")
            return "\n".join(lines)
    finally:
        conn.close()


@tool(name="transform_data", category="enterprise", timeout=60)
async def transform_data(
    input_path: str,
    output_path: str,
    operations: str,
) -> str:
    """Transform data using Polars (fast DataFrame operations).

    Args:
        input_path: Input file path (CSV, JSON, Parquet)
        output_path: Output file path
        operations: JSON array of operations (e.g. [{"filter": "col('age') > 30"}, {"select": ["name", "age"]}])
    """
    try:
        import polars as pl
    except ImportError:
        raise ToolExecutionError("polars not installed. Run: pip install agentforge[enterprise]")

    from pathlib import Path

    in_path = Path(input_path).expanduser().resolve()
    out_path = Path(output_path).expanduser().resolve()

    # Read input
    ext = in_path.suffix.lower()
    if ext == ".csv":
        df = pl.read_csv(in_path)
    elif ext == ".json":
        df = pl.read_json(in_path)
    elif ext == ".parquet":
        df = pl.read_parquet(in_path)
    else:
        raise ToolExecutionError(f"Unsupported input format: {ext}")

    ops = json.loads(operations)
    for op in ops:
        if "filter" in op:
            df = df.filter(eval(op["filter"], {"pl": pl, "col": pl.col}))  # noqa: S307
        elif "select" in op:
            df = df.select(op["select"])
        elif "sort" in op:
            df = df.sort(op["sort"].get("by"), descending=op["sort"].get("descending", False))
        elif "head" in op:
            df = df.head(op["head"])
        elif "rename" in op:
            df = df.rename(op["rename"])
        elif "drop" in op:
            df = df.drop(op["drop"])

    # Write output
    out_ext = out_path.suffix.lower()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_ext == ".csv":
        df.write_csv(out_path)
    elif out_ext == ".json":
        df.write_json(out_path)
    elif out_ext == ".parquet":
        df.write_parquet(out_path)
    else:
        df.write_csv(out_path)

    return f"Transformed {len(df)} rows, {len(df.columns)} columns -> {out_path}"
