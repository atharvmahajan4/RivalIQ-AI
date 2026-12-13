"""Persistent queue with atomic claims. Interrupted jobs are explicitly requeued by operator."""
from sqlalchemy import Table,Column,String,select,update,insert
from datetime import datetime,timezone

def table(metadata):return Table('agent_jobs',metadata,Column('id',String(36),primary_key=True),Column('state',String(16),nullable=False,index=True),Column('created',String(40),nullable=False))
def claim(engine,jobs,id):
    with engine.begin() as c:return bool(c.execute(update(jobs).where(jobs.c.id==id,jobs.c.state=='queued').values(state='running')).rowcount)
def finish(engine,jobs,id):
    with engine.begin() as c:c.execute(update(jobs).where(jobs.c.id==id).values(state='finished'))
def pending(engine,jobs):
    with engine.connect() as c:return list(c.execute(select(jobs.c.id).where(jobs.c.state=='queued').order_by(jobs.c.created)).scalars())
