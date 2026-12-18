import sys
sys.path.insert(0, '.')

from app.core.database import get_session
from sqlalchemy import text

async def test():
    async with get_session() as session:
        result = await session.execute(text('SELECT name FROM sqlite_master WHERE type="table"'))
        tables = [row[0] for row in result.fetchall()]
        print('Tables:', tables)

import asyncio
asyncio.run(test())