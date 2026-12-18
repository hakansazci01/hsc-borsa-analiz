import sys
sys.path.insert(0, '.')

from app.core.database import init_db, get_engine, Base

async def test():
    engine = get_engine()
    print('Engine URL:', engine.url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print('create_all completed')
    
    # Check tables
    async with get_engine().begin() as conn:
        from sqlalchemy import text
        result = await conn.execute(text('SELECT name FROM sqlite_master WHERE type="table"'))
        tables = [row[0] for row in result.fetchall()]
        print('Tables:', tables)

import asyncio
asyncio.run(test())